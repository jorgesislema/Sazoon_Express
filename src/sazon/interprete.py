"""Interpreta el pedido del cliente y redacta la respuesta de compra.

Orden de atención de un mensaje:

1. Plantillas sin IA cuando la consulta es clara (saludo, categorías,
   precio de un producto, stock, alérgenos, producto que no existe).
2. Modelo de IA que responde solo JSON y se valida contra el
   catálogo: todo id que no exista se descarta, nunca se inventa.
3. Respaldo sin IA (``buscar_producto`` por palabras y números)
   si el modelo falla, tarda o responde algo inutilizable; en ese
   caso ``modo`` queda en ``"respaldo"``.

Nada de lo que escriba el modelo se muestra con números cambiados:
al redactar, el texto se acepta solo si contiene el TOTAL exacto del
programa y ningún monto desconocido. Si no, se muestra la plantilla
fija. El plazo duro por mensaje es de 15 segundos.
"""

from __future__ import annotations

import json
import re
import time
from decimal import Decimal
from pathlib import Path

from sazon.carrito import agregar, crear_carrito
from sazon.datos import ERR_PRODUCTO, Catalogo, buscar_producto, formato_dinero, normalizar
from sazon.flujo import TITULOS
from sazon.llm import (
    PLAZO_MAXIMO_SEGUNDOS,
    ConfigLLM,
    llamar_modelo,
)

# Tipos de qa_dataset.json elegidos como ejemplos (few-shot), en orden.
EJEMPLOS_FEW_SHOT = ("precio", "mayoreo_trampa", "no_existe", "confirmacion", "alergia")

# Números escritos como palabra, para el respaldo sin IA.
NUMEROS_PALABRA = {
    "un": 1,
    "una": 1,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
    "once": 11,
    "doce": 12,
}

# Palabras que acompañan a la cantidad y no buscan producto.
PALABRAS_CANTIDAD = {
    "lb",
    "lbs",
    "libra",
    "libras",
    "funda",
    "fundas",
    "unidad",
    "unidades",
    "paquete",
    "paquetes",
    "de",
    "del",
}

SALUDOS = {
    "hola",
    "buenas",
    "hola que tal",
    "buenos dias",
    "buenas tardes",
    "buenas noches",
}

MENSAJE_BIENVENIDA = {
    "es": "¡Hola! Soy Sazón Express. Dime qué necesitas y te armo la lista con el total. Al final te regalo una receta.",
    "en": "Hi! I'm Sazón Express. Tell me what you need and I'll build your list with the total. At the end you get a free recipe.",
}

_PATRON_MONTO = re.compile(r"\$\s*(\d+(?:\.\d+)?)")


class _ErrorFormatoModelo(ValueError):
    """El modelo respondió JSON, pero no con la forma pedida."""


# --- Ejemplos few-shot desde qa_dataset.json --------------------------------


def cargar_ejemplos_few_shot(ruta_qa: str | Path | None = None) -> list[dict]:
    """Lee 5 casos de ``qa_dataset.json`` (uno por tipo) para el prompt.

    Toma el primer caso de cada tipo de ``EJEMPLOS_FEW_SHOT``. Si el
    archivo no existe o no se puede leer, devuelve la lista vacía:
    los ejemplos ayudan, pero el sistema funciona sin ellos. Solo se
    conservan los campos necesarios para el prompt.
    """
    if ruta_qa is None:
        ruta = Path(__file__).resolve().parents[2] / "data" / "raw" / "qa_dataset.json"
    else:
        ruta = Path(ruta_qa)
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []

    ejemplos: list[dict] = []
    for tipo in EJEMPLOS_FEW_SHOT:
        for caso in datos.get("casos", []):
            if caso.get("tipo") == tipo:
                ejemplos.append(
                    {
                        "id": caso.get("id", ""),
                        "tipo": tipo,
                        "pregunta": caso.get("pregunta", ""),
                        "respuesta_esperada": caso.get("respuesta_esperada", ""),
                        "no_debe": caso.get("no_debe", []),
                    }
                )
                break
    return ejemplos


def _catalogo_para_prompt(catalogo: Catalogo) -> str:
    """Lista id y nombre de cada producto, sin precios.

    Los precios no hacen falta para extraer el pedido y fuera del
    prompt no puede nacer ningún monto inventado.
    """
    lineas = [
        f"- {producto['id']}: {producto.get('nombre', producto['id'])}"
        f" ({producto.get('presentacion', '')})"
        for producto in catalogo.productos.values()
    ]
    return "\n".join(lineas)


def _extraer_json(texto_modelo: str) -> object:
    """Parsea el JSON del modelo, tolerando cercos de código `` ``` ``."""
    texto = texto_modelo.strip()
    if texto.startswith("```"):
        texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto)
    return json.loads(texto)


def _validar_items_modelo(datos: object, catalogo: Catalogo) -> tuple[list[dict], list[str]]:
    """Valida la salida del modelo contra el catálogo.

    Acepta solo ids existentes con cantidad entera de 1 o más. Los
    ids desconocidos pasan a ``no_entendidos`` (como texto) y nunca
    al carrito. Cantidades repetidas se suman. Forma distinta a la
    pedida levanta ``_ErrorFormatoModelo`` y el llamador usa el
    respaldo sin IA.
    """
    if not isinstance(datos, dict) or not isinstance(datos.get("items"), list):
        raise _ErrorFormatoModelo("El modelo no respondió la forma {items, no_entendidos}.")
    no_entendidos = [
        str(item) for item in (datos.get("no_entendidos") or []) if str(item).strip()
    ]

    items: dict[str, int] = {}
    orden: list[str] = []
    for crudo in datos["items"]:
        if not isinstance(crudo, dict) or "producto_id" not in crudo or "cantidad" not in crudo:
            raise _ErrorFormatoModelo("Cada item del modelo debe traer producto_id y cantidad.")
        producto_id = str(crudo["producto_id"])
        cantidad_cruda = crudo["cantidad"]
        if isinstance(cantidad_cruda, bool):
            raise _ErrorFormatoModelo("La cantidad del modelo no es válida.")
        if isinstance(cantidad_cruda, float) and cantidad_cruda.is_integer():
            cantidad_cruda = int(cantidad_cruda)
        if not isinstance(cantidad_cruda, int) or cantidad_cruda < 1:
            raise _ErrorFormatoModelo("La cantidad del modelo debe ser un entero de 1 o más.")
        if producto_id not in catalogo.productos:
            no_entendidos.append(producto_id)
            continue
        if producto_id not in items:
            orden.append(producto_id)
        items[producto_id] = items.get(producto_id, 0) + cantidad_cruda

    return (
        [{"producto_id": producto_id, "cantidad": items[producto_id]} for producto_id in orden],
        no_entendidos,
    )


# --- Respaldo sin IA ----------------------------------------------------------


def _buscar_por_palabras(catalogo: Catalogo, frase: str, tokens: list[str]) -> dict | None:
    """Busca la frase completa y, si no alcanza, palabra por palabra."""
    encontrados = buscar_producto(catalogo, frase)
    if encontrados:
        return encontrados[0]
    for token in tokens:
        if len(token) < 3:
            continue
        encontrados = buscar_producto(catalogo, token)
        if encontrados:
            return encontrados[0]
    return None


def _respaldo_sin_ia(texto: str, catalogo: Catalogo) -> tuple[list[dict], list[str]]:
    """Extrae el pedido sin modelo: segmentos, cantidades y búsqueda.

    Divide el texto por comas, "y", "con" y "+". En cada segmento
    toma el primer número (dígito o palabra: un, dos, tres...) como
    cantidad, descarta las palabras de unidad ("lb", "funda") y busca
    el resto con ``buscar_producto``. Lo que no encuentra queda en
    ``no_entendidos`` con el texto del segmento.
    """
    items: dict[str, int] = {}
    orden: list[str] = []
    no_entendidos: list[str] = []

    for segmento in re.split(r"[,;+]|\bcon\b|\by\b", texto):
        segmento = segmento.strip()
        if not segmento:
            continue
        tokens = normalizar(segmento).split()
        cantidad = 1
        resto: list[str] = []
        cantidad_tomada = False
        for token in tokens:
            if not cantidad_tomada and token.isdigit():
                cantidad, cantidad_tomada = int(token), True
                continue
            if not cantidad_tomada and token in NUMEROS_PALABRA:
                cantidad, cantidad_tomada = NUMEROS_PALABRA[token], True
                continue
            if not cantidad_tomada and re.fullmatch(r"x\d+", token):
                cantidad, cantidad_tomada = int(token[1:]), True
                continue
            if token in PALABRAS_CANTIDAD:
                continue
            resto.append(token)

        encontrado = _buscar_por_palabras(catalogo, " ".join(resto), resto)
        if encontrado is None:
            no_entendidos.append(segmento)
            continue
        producto_id = encontrado["id"]
        if producto_id not in items:
            orden.append(producto_id)
        items[producto_id] = items.get(producto_id, 0) + cantidad

    return (
        [{"producto_id": producto_id, "cantidad": items[producto_id]} for producto_id in orden],
        no_entendidos,
    )


def _timeout_para_modelo(
    config: ConfigLLM | None, plazo_segundos: float, inicio: float
) -> float:
    """Segundos que quedan del plazo duro, sin pasar del timeout configurado."""
    restante = plazo_segundos - (time.perf_counter() - inicio)
    limite = float(config.timeout_seconds) if config is not None else 12.0
    return min(limite, restante)


def interpretar_pedido(
    texto: str,
    catalogo: Catalogo,
    *,
    config: ConfigLLM | None = None,
    transporte=None,
    llamador=None,
    plazo_segundos: float = PLAZO_MAXIMO_SEGUNDOS,
    ejemplos: list[dict] | None = None,
) -> dict:
    """Convierte un mensaje del cliente en ítems del carrito.

    Devuelve ``{"items", "no_entendidos", "modo", "metricas"}``.
    ``modo`` es ``"modelo"`` si el modelo respondió JSON válido y
    pasó la validación contra el catálogo, o ``"respaldo"`` si se
    usó la extracción sin IA (fallo, timeout, JSON roto, sin
    configuración o plazo agotado). ``metricas`` trae los datos
    reales de ``llamar_modelo`` o ``None`` en respaldo.

    ``llamador`` permite inyectar un falso en pruebas: una función
    ``(mensajes, timeout) -> dict`` con la salida de ``llamar_modelo``.
    """
    if not texto or not str(texto).strip():
        return {"items": [], "no_entendidos": [], "modo": "respaldo", "metricas": None}

    def respaldo() -> dict:
        items, no_entendidos = _respaldo_sin_ia(str(texto), catalogo)
        return {"items": items, "no_entendidos": no_entendidos, "modo": "respaldo", "metricas": None}

    inicio = time.perf_counter()
    if plazo_segundos <= 0:
        return respaldo()

    def llamar(mensajes: list[dict], timeout: float) -> dict:
        if llamador is not None:
            return llamador(mensajes, timeout)
        return llamar_modelo(mensajes, timeout=timeout, transporte=transporte, config=config)

    if ejemplos is None:
        ejemplos = cargar_ejemplos_few_shot()

    ejemplo_no_existe = next((e for e in ejemplos if e["tipo"] == "no_existe"), None)
    ejemplo_texto = (
        f'\nEjemplo de producto que no existe: si el cliente pregunta '
        f'"{ejemplo_no_existe["pregunta"]}", la salida es '
        f'{{"items": [], "no_entendidos": ["{ejemplo_no_existe["pregunta"].strip("¿?")}"]}}.'
        if ejemplo_no_existe
        else ""
    )
    mensajes = [
        {
            "role": "system",
            "content": (
                "Eres el intérprete de pedidos de la tienda SaborAndino. "
                "Lee el mensaje del cliente y responde SOLO un objeto JSON con esta forma: "
                '{"items": [{"producto_id": "id", "cantidad": entero}], '
                '"no_entendidos": ["texto"]}. '
                "Usa únicamente los ids de la lista de productos. La cantidad es un entero "
                "de 1 o más; si el cliente no dice cantidad, usa 1. "
                "Si algo no existe en la lista, ponlo en no_entendidos y nunca inventes ids. "
                "No calcules precios ni totales. Sin texto adicional.\n"
                f"Productos válidos:\n{_catalogo_para_prompt(catalogo)}"
                f"{ejemplo_texto}"
            ),
        },
        {"role": "user", "content": str(texto)},
    ]

    try:
        timeout_modelo = _timeout_para_modelo(config, plazo_segundos, inicio)
        if timeout_modelo < 0.1:
            return respaldo()
        resultado_modelo = llamar(mensajes, timeout_modelo)
        datos = _extraer_json(str(resultado_modelo.get("texto", "")))
        items, no_entendidos = _validar_items_modelo(datos, catalogo)
    except Exception:
        # Intencional: cualquier fallo del modelo (red, timeout, JSON
        # roto o forma inválida) cae al respaldo sin IA. Nunca se
        # usa una salida del modelo que no pasó la validación.
        return respaldo()

    metricas = {
        clave: resultado_modelo.get(clave)
        for clave in ("modelo", "latencia_ms", "tokens_por_seg", "tokens_entrada", "tokens_salida")
    }
    return {"items": items, "no_entendidos": no_entendidos, "modo": "modelo", "metricas": metricas}


def armar_carrito(catalogo: Catalogo, items: list[dict], carrito=None) -> dict:
    """Aplica ítems validados a un carrito usando las reglas de P01.

    Devuelve ``{"carrito": ..., "errores": [...]}``. Cada ítem que no
    se puede agregar (producto inexistente, cantidad inválida o
    sobre stock) se omite y se anota en ``errores`` con el mensaje
    claro de P01; los demás sí entran. Los montos se calculan después
    con ``resumen``, nunca desde el texto del modelo.
    """
    nuevo = carrito if carrito is not None else crear_carrito(catalogo)
    errores: list[dict] = []
    for item in items or []:
        producto_id = str(item.get("producto_id", "")) if isinstance(item, dict) else ""
        cantidad = item.get("cantidad", 0) if isinstance(item, dict) else 0
        try:
            nuevo = agregar(nuevo, producto_id, cantidad, catalogo=catalogo)
        except ValueError as error:
            errores.append({"producto_id": producto_id, "error": str(error)})
    return {"carrito": nuevo, "errores": errores}


# --- Plantillas sin IA para consultas claras ----------------------------------


def _frase_sin_disparadores(texto_normalizado: str, disparadores: tuple[str, ...]) -> str:
    """Texto normalizado sin las palabras disparadoras, para buscar el producto."""
    tokens = [
        token
        for token in texto_normalizado.split()
        if token not in disparadores and token not in ("el", "la", "los", "las", "de", "del", "un", "una")
    ]
    return " ".join(tokens)


def responder_plantilla(texto: str, catalogo: Catalogo, idioma: str = "es") -> str | None:
    """Responde sin modelo cuando la consulta es clara; si no, ``None``.

    Cubre saludo, categorías, precio o costo de un producto, stock,
    alérgenos (solo según el campo ``alergenos`` del producto, sin
    afirmar "sin gluten" de lo que el dato no dice) y el caso "¿tienes
    X?" cuando X no existe en el catálogo. Los montos siempre salen
    del catálogo con ``formato_dinero``.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")
    normalizado = normalizar(texto or "")
    if not normalizado:
        return None
    es = idioma == "es"

    if normalizado in SALUDOS:
        return MENSAJE_BIENVENIDA[idioma]

    if "alerg" in normalizado or "gluten" in normalizado:
        frase = _frase_sin_disparadores(
            normalizado,
            ("alergico", "alergica", "alergia", "alergenos", "gluten", "soy", "al", "que", "puedo", "usar", "tiene", "tienen"),
        )
        candidatos = buscar_producto(catalogo, frase) if frase else []
        encontrado = None
        if candidatos:
            # Específico solo si la frase comparte una palabra larga con
            # el nombre (p. ej. "caldo"); si no, es consulta genérica.
            palabras_frase = set(frase.split())
            for candidato in candidatos:
                palabras_nombre = set(normalizar(candidato.get("nombre", "")).split())
                if any(len(p) >= 4 and p in palabras_frase for p in palabras_nombre):
                    encontrado = candidato
                    break
        if encontrado is not None:
            alergenos = encontrado.get("alergenos") or []
            nombre = encontrado.get("nombre", encontrado["id"])
            if alergenos:
                lista = ", ".join(alergenos)
                return (
                    f"Ojo con {nombre}: en nuestros datos registra {lista} como alérgenos."
                    if es
                    else f"Careful with {nombre}: our records list {lista} as allergens."
                )
            return (
                f"En nuestros datos, {nombre} no registra alérgenos."
                if es
                else f"In our records, {nombre} does not list any allergens."
            )
        if "gluten" in normalizado:
            filtro_categoria = "especias" if "especias" in normalizado else None
            libres = [
                p.get("nombre", p["id"])
                for p in catalogo.productos.values()
                if (filtro_categoria is None or p.get("categoria") == filtro_categoria)
                and not (p.get("alergenos") and "gluten" in p["alergenos"])
            ]
            nombres = ", ".join(libres[:8])
            return (
                f"En nuestros datos no registran gluten, entre otros: {nombres}. "
                "Si tu alergia es seria, confirma siempre la etiqueta del producto."
                if es
                else f"Our records show no gluten for, among others: {nombres}. "
                "If your allergy is severe, always check the product label."
            )
        return None

    if "categoria" in normalizado:
        lineas = [
            f"- {categoria.get('nombre', categoria['id'])} ({len(categoria.get('productos_ids', []))})"
            for categoria in catalogo.categorias
        ]
        encabezado = "Categorías que manejamos:" if es else "Categories we carry:"
        return encabezado + "\n" + "\n".join(lineas)

    if any(palabra in normalizado for palabra in ("stock", "cuantos quedan", "cuantos hay", "disponibles")):
        frase = _frase_sin_disparadores(
            normalizado,
            ("cuanto", "cuantos", "stock", "quedan", "hay", "disponibles", "de", "tienen", "tiene"),
        )
        producto_encontrado = _buscar_por_palabras(catalogo, frase, frase.split())
        if producto_encontrado is not None:
            encontrados = [producto_encontrado]
            producto = encontrados[0]
            nombre = producto.get("nombre", producto["id"])
            stock = producto.get("stock")
            return (
                f"Tenemos {stock} disponibles de {nombre} ({producto.get('presentacion', '')})."
                if es
                else f"We have {stock} available of {nombre} ({producto.get('presentacion', '')})."
            )

    if any(palabra in normalizado for palabra in ("cuesta", "cuanto vale", "precio", "a como")):
        frase = _frase_sin_disparadores(
            normalizado, ("cuanto", "cuesta", "vale", "precio", "a", "como", "el", "la", "de")
        )
        producto_precio = _buscar_por_palabras(catalogo, frase, frase.split())
        if producto_precio is not None:
            encontrados = [producto_precio]
            producto = encontrados[0]
            nombre = producto.get("nombre", producto["id"])
            presentacion = producto.get("presentacion", "")
            precio = formato_dinero(producto["precio_unitario"])
            texto_precio = (
                f"{nombre} ({presentacion}): {precio} por unidad."
                if es
                else f"{nombre} ({presentacion}): {precio} each."
            )
            if producto.get("precio_mayor") is not None and producto.get("cantidad_mayor"):
                cantidad_mayor = producto["cantidad_mayor"]
                paquete = formato_dinero(producto["precio_mayor"])
                texto_precio += (
                    f" Al por mayor: {cantidad_mayor} por {paquete}."
                    f" El mayoreo aplica desde {cantidad_mayor} unidades."
                    if es
                    else f" Wholesale: {cantidad_mayor} for {paquete}."
                    f" Wholesale applies from {cantidad_mayor} units."
                )
            return texto_precio

    if any(palabra in normalizado for palabra in ("tienes", "tiene", "hay")):
        frase = normalizado.split("tienes")[-1].split("hay")[-1].strip()
        frase = _frase_sin_disparadores(frase, ("tiene", "el", "la", "los", "las"))
        if frase and not buscar_producto(catalogo, frase):
            if not buscar_producto(catalogo, frase.split()[-1] if frase.split() else ""):
                return ERR_PRODUCTO if es else "I could not find that product at SaborAndino."

    return None


def atender_mensaje(
    texto: str,
    catalogo: Catalogo,
    idioma: str = "es",
    **kwargs_interpretar,
) -> dict:
    """Atiende un mensaje: plantilla si es claro, si no interpretación.

    Devuelve siempre ``{tipo, texto, items, no_entendidos, modo,
    metricas}``. Con plantilla, ``tipo`` es ``"respuesta"`` y
    ``texto`` trae la respuesta; con pedido, ``tipo`` es ``"pedido"``
    y manda el resultado de ``interpretar_pedido``.
    """
    plantilla = responder_plantilla(texto, catalogo, idioma)
    if plantilla is not None:
        return {
            "tipo": "respuesta",
            "texto": plantilla,
            "items": [],
            "no_entendidos": [],
            "modo": "plantilla",
            "metricas": None,
        }
    interpretacion = interpretar_pedido(texto, catalogo, **kwargs_interpretar)
    return {
        "tipo": "pedido",
        "texto": None,
        "items": interpretacion["items"],
        "no_entendidos": interpretacion["no_entendidos"],
        "modo": interpretacion["modo"],
        "metricas": interpretacion["metricas"],
    }


# --- Redacción de la respuesta de compra --------------------------------------


def _montos_conocidos(datos_flujo: dict) -> set[Decimal]:
    """Montos que el programa ya calculó: total, subtotales y sugerencias."""
    montos: set[Decimal] = set()
    total = datos_flujo.get("total")
    if total is not None:
        montos.add(Decimal(str(total)).quantize(Decimal("0.01")))
    for linea in (datos_flujo.get("resumen") or {}).get("lineas", []):
        if linea.get("subtotal") is not None:
            montos.add(Decimal(str(linea["subtotal"])).quantize(Decimal("0.01")))
    for item in datos_flujo.get("venta_sugerida") or []:
        if item.get("precio_unitario") is not None:
            montos.add(Decimal(str(item["precio_unitario"])).quantize(Decimal("0.01")))
    for item in datos_flujo.get("sugerencias_populares") or []:
        if item.get("precio_unitario") is not None:
            montos.add(Decimal(str(item["precio_unitario"])).quantize(Decimal("0.01")))
    return montos


def _verificar_texto(texto: str, datos_flujo: dict) -> bool:
    """Exige el TOTAL exacto del sistema y ningún monto desconocido.

    Es la barrera de P03: si el texto redactado no contiene tal cual
    ``formato_dinero(total)`` o si aparece un monto que el programa
    no calculó, el texto se rechaza y se muestra la plantilla fija.
    """
    if not texto or not str(texto).strip():
        return False
    total = datos_flujo.get("total")
    if total is None or formato_dinero(total) not in texto:
        return False
    conocidos = _montos_conocidos(datos_flujo)
    for monto in _PATRON_MONTO.findall(texto):
        if Decimal(monto).quantize(Decimal("0.01")) not in conocidos:
            return False
    return True


def redactar_plantilla(datos_flujo: dict, idioma: str = "es") -> str:
    """Plantilla fija sin IA: arma el texto solo con datos del programa."""
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")
    titulos = TITULOS[idioma]
    lineas_resumen = (datos_flujo.get("resumen") or {}).get("lineas", [])
    total = datos_flujo.get("total")

    if not lineas_resumen and datos_flujo.get("mensaje"):
        return str(datos_flujo["mensaje"])

    partes: list[str] = [f"{titulos['resumen']}:"]
    for linea in lineas_resumen:
        partes.append(
            f"- {linea.get('cantidad')} x {linea.get('nombre', linea.get('id'))}"
            f" ({linea.get('presentacion', '')}): {formato_dinero(linea['subtotal'])}"
        )
    if total is not None:
        partes.append(f"Total: {formato_dinero(total)}")

    if datos_flujo.get("mensaje"):
        partes.append(str(datos_flujo["mensaje"]))

    receta = datos_flujo.get("receta")
    if receta:
        partes.append(f"\n{titulos['receta']}: {receta.get('nombre', '')}")
        for numero, paso in enumerate(datos_flujo.get("pasos") or [], start=1):
            partes.append(f"{numero}. {paso}")
        de_tu_cocina = datos_flujo.get("de_tu_cocina") or []
        if de_tu_cocina:
            partes.append(f"\n{titulos['de_tu_cocina']}:")
            partes.extend(f"- {item}" for item in de_tu_cocina)  # jamás con precio

    sugerencias = datos_flujo.get("venta_sugerida") or datos_flujo.get("sugerencias_populares") or []
    if sugerencias:
        partes.append(f"\n{titulos['venta_sugerida']}:")
        for item in sugerencias:
            partes.append(
                f"- {item.get('nombre', item.get('id'))} ({item.get('presentacion', '')}):"
                f" {formato_dinero(item['precio_unitario'])}"
            )

    cruzada = datos_flujo.get("cruzada")
    if cruzada:
        cierre = (
            f"\n{titulos['cruzada']}: {cruzada.get('nombre', '')}. Cuando quieras, te la sumo."
            if idioma == "es"
            else f"\n{titulos['cruzada']}: {cruzada.get('nombre', '')}. Just say the word."
        )
        partes.append(cierre)

    return "\n".join(partes)


def _datos_para_prompt(datos_flujo: dict) -> str:
    """Datos ya calculados, en texto, para que el modelo solo redacte."""
    lineas = ["Datos calculados por el programa (no los cambies):"]
    for linea in (datos_flujo.get("resumen") or {}).get("lineas", []):
        lineas.append(
            f"- {linea.get('cantidad')} x {linea.get('nombre', linea.get('id'))}"
            f" ({linea.get('presentacion', '')}): {formato_dinero(linea['subtotal'])}"
        )
    if datos_flujo.get("total") is not None:
        lineas.append(f"TOTAL exacto: {formato_dinero(datos_flujo['total'])}")
    if datos_flujo.get("mensaje"):
        lineas.append(f"Mensaje fijo a incluir si aplica: {datos_flujo['mensaje']}")
    receta = datos_flujo.get("receta")
    if receta:
        lineas.append(f"Receta: {receta.get('nombre', '')}")
        lineas.append(f"Porciones: {receta.get('porciones')} | Tiempo: {receta.get('tiempo_minutos')} min")
        for numero, paso in enumerate(datos_flujo.get("pasos") or [], start=1):
            lineas.append(f"Paso {numero}: {paso}")
        cocina = datos_flujo.get("de_tu_cocina") or []
        if cocina:
            lineas.append("De tu cocina (sin precio, nunca): " + "; ".join(str(x) for x in cocina))
    for item in datos_flujo.get("venta_sugerida") or []:
        lineas.append(
            f"Venta sugerida: {item.get('nombre', item.get('id'))}"
            f" ({item.get('presentacion', '')}): {formato_dinero(item['precio_unitario'])}"
        )
    cruzada = datos_flujo.get("cruzada")
    if cruzada:
        lineas.append(f"Combina con (sugerencia amable, sin presionar): {cruzada.get('nombre', '')}")
    return "\n".join(lineas)


def redactar_respuesta_detallada(
    datos_flujo: dict,
    idioma: str = "es",
    *,
    config: ConfigLLM | None = None,
    transporte=None,
    llamador=None,
    plazo_segundos: float = PLAZO_MAXIMO_SEGUNDOS,
    ejemplos: list[dict] | None = None,
) -> dict:
    """Redacta con el modelo y verifica el texto contra los datos.

    Devuelve ``{texto, modo, metricas}`` con ``modo`` en ``"modelo"``
    solo si el texto pasó ``_verificar_texto``; en cualquier otro
    caso (fallo, timeout, sin el total exacto o con un monto
    desconocido) devuelve la plantilla fija con ``modo="plantilla"``.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    def plantilla() -> dict:
        return {"texto": redactar_plantilla(datos_flujo, idioma), "modo": "plantilla", "metricas": None}

    if plazo_segundos <= 0:
        return plantilla()

    def llamar(mensajes: list[dict], timeout: float) -> dict:
        if llamador is not None:
            return llamador(mensajes, timeout)
        return llamar_modelo(mensajes, timeout=timeout, transporte=transporte, config=config)

    if ejemplos is None:
        ejemplos = cargar_ejemplos_few_shot()
    bloque_ejemplos = ""
    for ejemplo in ejemplos:
        bloque_ejemplos += (
            f"\nEjemplo ({ejemplo['tipo']}): Cliente: {ejemplo['pregunta']} "
            f"Respuesta ideal: {ejemplo['respuesta_esperada']}"
        )

    idioma_nombre = "español" if idioma == "es" else "inglés (English)"
    mensajes = [
        {
            "role": "system",
            "content": (
                "Redacta la respuesta de compra de la tienda SaborAndino en "
                f"{idioma_nombre}, con tono natural de vendedor de barrio, amable y breve. "
                "Usa SOLO los datos y montos dados: no cambies ningún número, no inventes "
                "productos ni precios, y copia el TOTAL exacto tal como se indica. "
                "Los ingredientes de tu cocina van sin precio, nunca. "
                "La sugerencia de venta cruzada se ofrece sin presionar."
                f"{bloque_ejemplos}"
            ),
        },
        {"role": "user", "content": _datos_para_prompt(datos_flujo)},
    ]

    inicio = time.perf_counter()
    try:
        timeout_modelo = _timeout_para_modelo(config, plazo_segundos, inicio)
        if timeout_modelo < 0.1:
            return plantilla()
        resultado_modelo = llamar(mensajes, timeout_modelo)
        texto_modelo = str(resultado_modelo.get("texto", ""))
    except Exception:
        # Mismo criterio que al interpretar: fallo del modelo, plantilla.
        return plantilla()

    if not _verificar_texto(texto_modelo, datos_flujo):
        return plantilla()

    metricas = {
        clave: resultado_modelo.get(clave)
        for clave in ("modelo", "latencia_ms", "tokens_por_seg", "tokens_entrada", "tokens_salida")
    }
    return {"texto": texto_modelo, "modo": "modelo", "metricas": metricas}


def redactar_respuesta(datos_flujo: dict, idioma: str = "es", **kwargs) -> str:
    """Texto final de la compra: redactado y verificado, o plantilla fija."""
    return redactar_respuesta_detallada(datos_flujo, idioma, **kwargs)["texto"]
