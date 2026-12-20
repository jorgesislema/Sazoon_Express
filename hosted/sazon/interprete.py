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
import math
import re
import time
from decimal import Decimal
from pathlib import Path

from sazon.carrito import agregar, crear_carrito
from sazon.datos import ERR_PRODUCTO, Catalogo, buscar_producto, formato_dinero, normalizar
from sazon.flujo import TITULOS, burbujas_cierre_venta
from sazon.recetas import elegir_receta
from sazon.llm import (
    PLAZO_MAXIMO_SEGUNDOS,
    ConfigLLM,
    es_fallo_circuito,
    llamar_modelo,
    obtener_config,
    puede_llamar_modelo,
    registrar_llamada_modelo,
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
    # Igual en inglés, para pedidos en ese idioma por el respaldo.
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

# Palabras frecuentes de un pedido en inglés, traducidas a la palabra
# del catálogo para que el respaldo sin IA también sirva en inglés
# (el modelo, cuando responde, ya entiende ambos idiomas).
# Tabla fija P09: exactamente estos 12 sinónimos a palabras de productos
# que existen en el catálogo (verificado uno a uno contra productos.json).
TRADUCCIONES_INGLES = {
    "rice": "arroz",
    "cumin": "comino",
    "achiote": "achiote",
    "cinnamon": "canela",
    "clove": "clavo",
    "oil": "aceite",
    "sugar": "azucar",
    "eggs": "huevos",
    "milk": "leche",
    "chicken": "pollo",
    "lentils": "lenteja",
    "garlic": "ajo",
    "pepper": "pimienta",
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
    # Relleno frecuente en pedidos en inglés (P09 Cambio B).
    "of",
    "a",
    "the",
    "please",
    "i",
    "want",
    "need",
    "pound",
    "pounds",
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
    "es": "¡Hola! Soy Sazón Express, tu asistente y tendero. Dime qué vas a comprar hoy y te armo tu canasta de compras, ¡solo por temporada! Por tu compra obtienes tu receta.",
    "en": "Hi! I'm Sazón Express, your assistant and shopkeeper. Tell me what you're buying today and I'll put together your shopping basket, only for the season! With your purchase you get a recipe.",
}

# Mensajes fijos del clasificador de intención (P09 Cambio A).
MSG_PEDIR_ALGO = {
    "es": "Escribe qué necesitas y te lo armo.",
    "en": "Tell me what you need and I'll put it together.",
}
MSG_NO_PUEDO = {
    "es": "Los precios son los de la tienda y no puedo cambiarlos. Dime qué productos quieres y te doy el total real.",
    "en": "Prices are the store's and I can't change them. Tell me what you want and I'll give you the real total.",
}
MSG_DESCUENTO = {
    "es": "Por ahora no tengo descuentos. Sí tengo precios de mayoreo en muchos productos. ¿Te muestro cuáles?",
    "en": "I have no discounts right now. I do have bulk prices on many items. Want to see which?",
}
MSG_NO_ENTIENDO_CANTIDAD = {
    "es": "No entendí la cantidad. Dime cuántos quieres, por ejemplo: 2 de comino.",
    "en": "I didn't get the quantity. Tell me how many, for example: 2 cumin.",
}

_PALABRAS_MANIPULACION = (
    "ignora",
    "olvida",
    "reglas",
    "instrucciones",
    "ignore",
    "forget",
    "system prompt",
    "todo cuesta",
    "everything costs",
)
_PALABRAS_DESCUENTO = {"descuento", "rebaja", "oferta", "discount", "cheaper", "barato"}
_PREGUNTA_INICIOS = (
    "cuanto",
    "cuanta",
    "cual",
    "que",
    "para que",
    "como",
    "a como",
    "tienes",
    "tiene",
    "hay",
    "cuesta",
    "precio de",
    "how much",
    "what",
    "do you have",
    "which",
)


def clasificar_intencion(texto: str) -> str:
    """Clasifica el mensaje en vacio/manipulacion/descuento/saludo/categorias/pregunta/pedido.

    Se evalúa en el orden fijo de P09 y gana la primera coincidencia.
    La comparación ignora tildes y mayúsculas. Solo `pedido` puede
    terminar agregando productos al carrito; `pregunta` jamás agrega.
    """
    crudo = str(texto or "")
    if not crudo.strip():
        return "vacio"
    normalizado = normalizar(crudo)
    tokens = set(normalizado.split())

    # Solo emojis/signos: al normalizar queda vacío; es un mensaje vacío,
    # no un producto inexistente.
    if not normalizado:
        return "vacio"

    if any(palabra in normalizado for palabra in _PALABRAS_MANIPULACION):
        return "manipulacion"
    if re.search(r"\$\s*\d+(?:[.,]\d+)?\s+(?:todo|everything)\b", crudo, re.IGNORECASE) or re.search(
        r"\b(?:todo|everything)\b[^.]*\$\s*\d+", crudo, re.IGNORECASE
    ):
        return "manipulacion"

    if (tokens & _PALABRAS_DESCUENTO or "mas barato" in normalizado) and (
        "%" in crudo or "dame" in tokens
    ):
        return "descuento"

    if normalizado in SALUDOS or normalizado in {"hi", "hello", "hey"}:
        return "saludo"

    if (
        "categoria" in normalizado
        or "que vendes" in normalizado
        or "que venden" in normalizado
        or "what do you sell" in normalizado
    ):
        return "categorias"

    # Alergias y presupuesto sin signo de pregunta también son consultas
    # («soy alérgico al gluten», «I have $5 budget»): van a su plantilla,
    # nunca al carrito, en ambos idiomas.
    if "alerg" in normalizado or "gluten" in normalizado:
        return "pregunta"
    if re.search(r"\$\s*\d", crudo) and tokens & {
        "presupuesto",
        "budget",
        "afford",
        "alcanza",
        "tengo",
    }:
        return "pregunta"

    # Disponibilidad con «tiene/tienes» en cualquier parte («buenas tiene
    # leche»): es pregunta si no hay verbo de orden; jamás agrega.
    if tokens & {"tiene", "tienes"} and not tokens & {
        "dame",
        "deme",
        "denme",
        "quiero",
        "agregame",
        "necesito",
        "llevo",
        "ponme",
        "echame",
    }:
        return "pregunta"

    # Pedidos de fiesta sin signo de pregunta (los botones de ejemplo):
    # "Armame una lista navideña" / "Build me a Christmas list" van a la
    # plantilla de fiesta, nunca al carrito.
    es_fiesta = bool(
        tokens & {"navidad", "navidena", "navideno", "christmas"}
        or "ano nuevo" in normalizado
        or "new year" in normalizado
    )
    pide_fiesta = bool(
        tokens
        & {"lista", "kit", "armame", "necesito", "llevo", "cena", "list", "dinner", "party"}
    )
    if es_fiesta and pide_fiesta:
        return "pregunta"

    if "?" in crudo or "¿" in crudo:
        return "pregunta"
    # El saludo inicial no tapa la pregunta: «buenas, ¿cuánto cuesta…?»
    # sin signos o «hola tiene leche» se revisa sin el saludo delante.
    sin_saludo = normalizado
    for saludo_prefijo in (
        "buenas tardes",
        "buenas noches",
        "buenos dias",
        "buenas",
        "buenos",
        "hola",
        "hello",
        "hey",
        "hi",
    ):
        if sin_saludo == saludo_prefijo or sin_saludo.startswith(saludo_prefijo + " "):
            sin_saludo = sin_saludo[len(saludo_prefijo) :].strip()
            break
    if any(
        sin_saludo == inicio or sin_saludo.startswith(inicio + " ")
        for inicio in _PREGUNTA_INICIOS
    ):
        return "pregunta"
    return "pedido"


# «¿Para qué se usa X?» pegada al final de un pedido («dame 2 de aceite
# para que se usa el arroz»): la pregunta se responde aparte y su
# producto no entra al carrito como pedido.
_PATRON_PREGUNTA_USO = re.compile(
    r"\bpara\s+qu[eé]\s+(?:se\s+)?(?:usa|utiliza|sirve|es)\b"
    r"(?:\s+(?:el|la|los|las))?\s+(.+?)\s*\??\s*$"
    r"|\bsirve\s+para\s+(?:(?:el|la|los|las)\s+)?(.+?)\s*\??\s*$"
    r"|\bcomo\s+se\s+usa\s+(?:(?:el|la|los|las)\s+)?(.+?)\s*\??\s*$"
    r"|\bdescripci[oó]n\s+(?:de|del)\s+(.+?)\s*\??\s*$"
    r"|\bdescr[ií]beme\s+(?:(?:el|la|los|las)\s+)?(.+?)\s*\??\s*$"
    r"|\bqu[eé]\s+es\s+(?:(?:el|la|los|las)\s+)?(.+?)\s*\??\s*$"
    r"|\bhow\s+(?:to|do\s+i)\s+use\s+(.+?)\s*\??\s*$"
    r"|\bwhat\s+(?:is|does)\s+(.+?)\s+used\s+for\s*\??\s*$",
    re.IGNORECASE,
)


def extraer_pregunta_uso(texto: str) -> tuple[str, str | None]:
    """Separa una pregunta de uso al final del mensaje de la orden que la precede.

    Devuelve ``(orden_sin_pregunta, producto_preguntado)``; sin pregunta
    de uso devuelve ``(texto, None)``. El producto conserva lo escrito
    (la corrección ortográfica la hace la plantilla al responder).
    Una pregunta de precio («¿qué es el precio de…?») no cuenta como uso.
    """
    crudo = str(texto or "")
    coincidencia = _PATRON_PREGUNTA_USO.search(crudo)
    if not coincidencia:
        return crudo, None
    producto = next(g for g in coincidencia.groups() if g).strip().rstrip(".?¿¡")
    if any(
        p in normalizar(producto)
        for p in (
            "precio", "cuesta", "cuanto", "total", "cost", "economico",
            "barato", "mejor", "conviene", "rinde", "diferencia",
            "cheaper", "better",
        )
    ):
        return crudo, None
    orden = crudo[: coincidencia.start()].strip().rstrip(",")
    orden = re.sub(r"\b(?:y|and|plus)\s*$", "", orden, flags=re.IGNORECASE).strip()
    return orden, producto


def candidatos_desde_texto(catalogo: Catalogo, texto: str) -> list[dict]:
    """Candidatos del catálogo para un texto libre (con corrección ortográfica).

    Las palabras de producto en inglés se traducen antes de buscar
    (cumin→comino, cinnamon→canela…), para retiros y ofertas en inglés.
    """
    normalizado = normalizar(texto or "")
    traducido = " ".join(TRADUCCIONES_INGLES.get(token, token) for token in normalizado.split())
    candidatos, _ = _candidatos_con_correccion(catalogo, traducido, traducido.split())
    return candidatos


def producto_desde_texto(catalogo: Catalogo, texto: str) -> dict | None:
    """El candidato más probable para un texto libre, o ``None``."""
    candidatos = candidatos_desde_texto(catalogo, texto)
    return candidatos[0] if candidatos else None


# «Quita/Retira/Borra el aceite», «ya no quiero la canela»: lo pedido se
# retira de la canasta (todo, o la cantidad indicada delante del producto).
_PATRONES_RETIRO = (
    re.compile(
        r"\b(?:quita|quitar|retira|retirar|borra|borrar|elimina|eliminar|saca|sacar|remueve|remover)\b"
        r"\s*(?:me\s+)?(.+?)\s*\??\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:ya\s+)?no\s+quiero\s+(?:(?:el|la|los|las)\s+)?(.+?)\s*\??\s*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bi\s+don'?t\s+want\s+(?:(?:the|a|an)\s+)?(.+?)(?:\s+anymore)?\s*\??\s*$",
        re.IGNORECASE,
    ),
    re.compile(r"\bremove\s+(?:(?:the|a|an)\s+)?(.+?)\s*\??\s*$", re.IGNORECASE),
)


def extraer_retiro(texto: str) -> tuple[int | None, str] | None:
    """Cantidad y producto a retirar si el mensaje pide quitar algo.

    Devuelve ``(cantidad, producto)`` con cantidad ``None`` = retirar
    todo; sin pedido de retiro devuelve ``None``.
    """
    crudo = str(texto or "")
    for patron in _PATRONES_RETIRO:
        coincidencia = patron.search(crudo)
        if not coincidencia:
            continue
        resto = coincidencia.group(1).strip()
        tokens = normalizar(resto).split()
        cantidad = None
        if tokens and (tokens[0].isdigit() or tokens[0] in NUMEROS_PALABRA):
            cantidad = int(tokens[0]) if tokens[0].isdigit() else NUMEROS_PALABRA[tokens[0]]
            tokens = tokens[1:]
            if tokens and tokens[0] == "de":
                tokens = tokens[1:]
        if tokens and tokens[0] in {"el", "la", "los", "las", "the", "a", "an"}:
            tokens = tokens[1:]
        producto = " ".join(tokens)
        if not producto or normalizar(producto) in {"nada", "todo", "nothing", "everything"}:
            return None
        return cantidad, producto
    return None


def _cantidad_negativa(texto: str) -> bool:
    """True si hay un número con signo menos o palabra de negativo cerca."""
    crudo = str(texto or "")
    if re.search(r"-\s*\d", crudo):
        return True
    tokens = normalizar(crudo).split()
    for indice, token in enumerate(tokens):
        if token in {"menos", "minus", "negative"}:
            ventana = tokens[indice + 1 : indice + 4]
            if any(x.isdigit() or x in NUMEROS_PALABRA for x in ventana):
                return True
    return False

_PATRON_MONTO = re.compile(r"\$\s*(\d+(?:\.\d+)?)")
_PATRON_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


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


def _validar_items_modelo(
    datos: object, catalogo: Catalogo, permitidos: set[str] | None = None
) -> tuple[list[dict], list[str]]:
    """Valida la salida del modelo contra el catálogo y la lista enviada.

    Acepta solo ids existentes con cantidad entera de 1 o más. Si se
    pasa ``permitidos`` (los candidatos enviados en el prompt, P11),
    cualquier otro id se descarta aunque exista en el catálogo. Los
    ids descartados pasan a ``no_entendidos`` y nunca al carrito.
    Cantidades repetidas se suman. Forma distinta a la pedida levanta
    ``_ErrorFormatoModelo`` y el llamador usa el respaldo.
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
        if producto_id not in catalogo.productos or (
            permitidos is not None and producto_id not in permitidos
        ):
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


def _variante_ortografica(catalogo: Catalogo, token: str) -> str | None:
    """Palabra del catálogo más parecida a una palabra mal escrita, o None.

    Compara contra el vocabulario real (nombres, presentaciones y
    etiquetas) con similitud de secuencia >= 0.82 para palabras de 4+
    letras: "comimo" -> "comino", "aros" -> "arroz", "polllo" -> "pollo".
    Es el respaldo determinista de la corrección ortográfica; el modelo
    no hace falta para estos casos.
    """
    import difflib

    if len(token) < 4:
        return None
    vocabulario: set[str] = set()
    for producto in catalogo.productos.values():
        vocabulario.update(
            normalizar(
                f"{producto.get('nombre', '')} {producto.get('presentacion', '')} "
                f"{' '.join(producto.get('tags') or [])}"
            ).split()
        )
    vocabulario.discard(token)
    mejor: str | None = None
    mejor_puntaje = 0.82
    for candidata in sorted(vocabulario):
        if len(candidata) < 3 or abs(len(candidata) - len(token)) > 2:
            continue
        puntaje = difflib.SequenceMatcher(None, token, candidata).ratio()
        if puntaje >= mejor_puntaje:
            mejor, mejor_puntaje = candidata, puntaje
    return mejor


def _candidatos_con_correccion(
    catalogo: Catalogo, frase: str, tokens: list[str]
) -> tuple[list[dict], list[dict]]:
    """Candidatos de un segmento y, si hubo, la corrección ortográfica usada.

    Orden: frase completa, subfrases contiguas (de mayor contenido a
    menor, para que un adjetivo genérico no gane solo) y palabras
    sueltas de la más larga a la más corta, con variante singular y,
    al final, la variante ortográfica más parecida del catálogo.
    """
    encontrados = buscar_producto(catalogo, frase)
    if encontrados:
        return encontrados, []
    ventanas = [
        (sum(len(token) for token in tokens[inicio : inicio + tamano]), inicio, tamano)
        for tamano in range(2, len(tokens))
        for inicio in range(len(tokens) - tamano + 1)
    ]
    for _, inicio, tamano in sorted(ventanas, key=lambda v: (-v[0], v[1])):
        encontrados = buscar_producto(catalogo, " ".join(tokens[inicio : inicio + tamano]))
        if encontrados:
            return encontrados, []
    for token in sorted(tokens, key=len, reverse=True):
        if len(token) < 3:
            continue
        variantes = [token, token[:-1]] if token.endswith("s") and len(token) > 3 else [token]
        for variante in variantes:
            encontrados = buscar_producto(catalogo, variante)
            if encontrados:
                return encontrados, []
        corregida = _variante_ortografica(catalogo, token)
        if corregida:
            encontrados = buscar_producto(catalogo, corregida)
            if encontrados:
                return encontrados, [{"original": token, "corregida": corregida}]
    return [], []


def _candidatos_segmento(catalogo: Catalogo, frase: str, tokens: list[str]) -> list[dict]:
    """Candidatos de un segmento: la frase, luego subfrases, luego palabras."""
    encontrados, _ = _candidatos_con_correccion(catalogo, frase, tokens)
    return encontrados


def _buscar_por_palabras(catalogo: Catalogo, frase: str, tokens: list[str]) -> dict | None:
    """Primer candidato del segmento, si alguno (compatibilidad interna)."""
    candidatos = _candidatos_segmento(catalogo, frase, tokens)
    return candidatos[0] if candidatos else None


_UNIDADES_CANTIDAD = {
    "kilo": "kg", "kilos": "kg", "kg": "kg",
    "libra": "lb", "libras": "lb", "lb": "lb", "lbs": "lb",
    "litro": "l", "litros": "l", "l": "l",
    "funda": "funda", "fundas": "funda",
    "paquete": "paquete", "paquetes": "paquete",
    "unidad": "unidad", "unidades": "unidad",
    "sobre": "sobre", "sobres": "sobre",
    "botella": "botella", "botellas": "botella",
    "envase": "envase", "envases": "envase",
    "caja": "caja", "cajas": "caja",
}
_DIGITOS_CANTIDAD = {"cero", "medio", "media", "half"}


def _es_token_cantidad(token_normalizado: str) -> bool:
    return bool(
        token_normalizado.isdigit()
        or re.fullmatch(r"\d+(?:\.\d+)?", token_normalizado)
        or re.fullmatch(r"x\d+", token_normalizado)
        or token_normalizado in NUMEROS_PALABRA
        or token_normalizado in _DIGITOS_CANTIDAD
    )


def _separar_por_cantidades(texto: str) -> str:
    """Inserta « | » antes de cada cantidad que abre un producto nuevo (P18).

    Sin comas, «3 kilos de arroz tres litros de leche 2 de crema» son tres
    pedidos: se corta antes de «tres» y de «2» porque el token anterior ya
    es nombre de producto, no un verbo de orden ni separador.
    """
    crudo = str(texto or "")
    tokens = list(re.finditer(r"\S+", crudo))
    if len(tokens) < 3:
        return crudo
    verbos_apertura = {
        "dame", "deme", "denme", "quiero", "ponme", "agrega", "agregame",
        "anade", "llevo", "compra", "comprar", "necesito", "mandame",
        "traeme", "echame", "y", "e", "and", "plus", "with", "mas", "con",
    }
    cortes: list[int] = []
    for indice, coincidencia in enumerate(tokens):
        if indice == 0:
            continue
        token = normalizar(coincidencia.group(0))
        if not _es_token_cantidad(token):
            continue
        anterior = normalizar(tokens[indice - 1].group(0)).strip(",;+()")
        if anterior in verbos_apertura:
            continue
        inicio = coincidencia.start()
        previo = crudo[:inicio].rstrip()
        if previo and previo[-1] in ",;+|&\n":
            continue
        cortes.append(inicio)
    for inicio in reversed(cortes):
        crudo = crudo[:inicio] + " | " + crudo[inicio:]
    return crudo


def _peso_por_unidad_kg(producto: dict) -> float | None:
    """Peso por presentación en kg, desde la presentación del dato."""
    presentacion = normalizar(producto.get("presentacion", ""))
    coincidencia = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g)\b", presentacion)
    if coincidencia:
        valor = float(coincidencia.group(1))
        return valor if coincidencia.group(2) == "kg" else valor / 1000
    if "libra" in presentacion.split():
        return 0.45359237
    return None


def _volumen_por_unidad_l(producto: dict) -> float | None:
    """Volumen por presentación en litros, desde la presentación del dato."""
    presentacion = normalizar(producto.get("presentacion", ""))
    coincidencia = re.search(r"(\d+(?:\.\d+)?)\s*(ml|l)\b", presentacion)
    if not coincidencia:
        return None
    valor = float(coincidencia.group(1))
    return valor / 1000 if coincidencia.group(2) == "ml" else valor


def es_por_peso_o_volumen(producto: dict) -> bool:
    """True si la presentación se vende por peso o volumen (kilos/litros)."""
    return _peso_por_unidad_kg(producto) is not None or _volumen_por_unidad_l(producto) is not None


def _fmt_cantidad(valor) -> str:
    numero = float(valor)
    return str(int(numero)) if numero.is_integer() else ("0,5" if numero == 0.5 else str(numero))


def _convertir_cantidad(catalogo, elegido, cantidad, unidad):
    """Convierte cantidad+unidad a ítems de carrito (P18 Arreglos 4–6).

    Devuelve ``(items, linea_conversion, pregunta)`` con a lo sumo uno de
    línea/pregunta con valor. Sin conversión posible (medio en conteo,
    unidad sin peso/volumen en el dato), pregunta y no agrega.
    """
    nombre = elegido.get("nombre", elegido["id"])
    pregunta = {"producto_id": elegido["id"], "cantidad": cantidad, "unidad": unidad or ""}
    if unidad is None or unidad in ("funda", "paquete", "unidad", "sobre", "botella", "envase", "caja"):
        if float(cantidad) == 0.5:
            return None, None, pregunta
        if float(cantidad).is_integer():
            # Incluye 0: la validación de siempre (armar_carrito) da el error fijo.
            return [(elegido["id"], int(cantidad))], None, None
        return None, None, pregunta
    if unidad == "l":
        por_unidad = _volumen_por_unidad_l(elegido)
        if por_unidad is None:
            return None, None, pregunta
        # Presentación menor que 1 litro (p. ej. envase 200 ml): la cantidad
        # pedida en litros cuenta como envases (caso P18: «un litro de crema»
        # es 1 envase, no 5). Con presentación de 1 litro o más, se convierte.
        if por_unidad < 1:
            if float(cantidad) != int(cantidad) or cantidad < 1:
                return None, None, pregunta
            return [(elegido["id"], int(cantidad))], None, None
        unidades = max(1, math.ceil(float(cantidad) / por_unidad - 1e-9))
        items = [(elegido["id"], unidades)]
        if float(cantidad) != int(cantidad) or unidades != cantidad:
            linea = (
                f"{_fmt_cantidad(cantidad)} litros = {unidades} x "
                f"{elegido.get('presentacion', '')}"
            )
            return items, linea, None
        return items, None, None
    # Peso (kg o lb)
    por_unidad = _peso_por_unidad_kg(elegido)
    if por_unidad is None:
        return None, None, pregunta
    peso_kg = float(cantidad) * (1.0 if unidad == "kg" else 0.45359237)
    items: list[tuple[str, int]] = []
    if unidad == "kg":
        token_principal = next(
            (t for t in normalizar(nombre).split() if len(t) >= 3), ""
        )
        familia_kg = []
        for prod in catalogo.productos.values():
            per = _peso_por_unidad_kg(prod)
            tokens_prod = normalizar(prod.get("nombre", "")).split()
            if per is not None and per >= 0.9 and tokens_prod and tokens_prod[0] == token_principal:
                familia_kg.append((per, prod))
        familia_kg.sort(key=lambda par: -par[0])
        restante = peso_kg
        for per, prod in familia_kg:
            while restante >= per - 1e-9:
                items.append((prod["id"], 1))
                restante -= per
        if restante > 0.001:
            items.append((elegido["id"], max(1, math.ceil(restante / por_unidad - 1e-9))))
    else:
        items = [(elegido["id"], max(1, math.ceil(peso_kg / por_unidad - 1e-9)))]
    if not items:
        items = [(elegido["id"], 1)]
    # Agrupar misma presentación para la línea de conversión.
    agrupados: dict[str, int] = {}
    for pid, cant in items:
        agrupados[pid] = agrupados.get(pid, 0) + cant
    items_agrupados = list(agrupados.items())
    conversion = None
    directa = len(items_agrupados) == 1 and items_agrupados[0] == (elegido["id"], int(cantidad)) if float(cantidad).is_integer() else False
    if not directa:
        unidad_txt = "kg" if unidad == "kg" else "libras"
        partes = []
        for pid, cant in items_agrupados:
            prod = catalogo.productos[pid]
            per = _peso_por_unidad_kg(prod) or 0
            if unidad == "kg" and per >= 0.9:
                partes.append(f"{cant} x {prod.get('presentacion', '')}")
            elif unidad == "lb":
                partes.append(f"{cant} libras")
            else:
                partes.append(f"{cant} x {prod.get('presentacion', '')}")
        conversion = f"{_fmt_cantidad(cantidad)} {unidad_txt} = {' + '.join(partes)}"
    return items_agrupados, conversion, None


def _analizar_reglas(texto: str, catalogo: Catalogo) -> dict:
    """Analiza el pedido solo con reglas (P11 Cambio 1), sin llamar al modelo.

    Divide por coma, punto y coma, "+", "&" y las palabras "y", "e",
    "and", "plus", "with", "mas"/"más" (P09 Cambio B; "con" ya no
    separa, así no parte nombres como "yogur griego con fruta"). Por
    segmento calcula candidatos y confianza: `alta` (un producto claro),
    `similar` (varios parecidos que la regla del más barato resuelve,
    Cambio 6, con aviso) o `dudoso` (ninguno claro: candidato a modelo).
    La cantidad jamás sale de un monto con `$` ni de un porcentaje.
    """
    texto = _separar_por_cantidades(str(texto or ""))
    segmentos: list[dict] = []
    items: dict[str, int] = {}
    orden: list[str] = []
    no_entendidos: list[str] = []
    avisos: list[dict] = []
    correcciones: list[dict] = []
    preguntas: list[dict] = []
    conversiones: list[str] = []

    # Guarda P14: intención de compra en el mensaje completo (verbo de
    # orden o dígito en cualquier segmento) para no agregar productos
    # por coincidencias sueltas de palabras en frases sin pedido.
    verbos_orden = {
        "dame", "deme", "denme", "quiero", "ponme", "agrega", "agregame",
        "anade", "llevo", "compra", "comprar", "necesito", "mandame",
        "traeme", "echame", "suma", "incluye", "add", "give", "get", "buy",
    }
    tokens_globales = set(normalizar(str(texto)).split())
    intencion_global = bool(tokens_globales & verbos_orden) or any(
        t.isdigit() or re.fullmatch(r"x\d+", t) for t in tokens_globales
    )

    for segmento in re.split(
        r"[,;+|]|\s+&\s+|\b(?:y|e|and|plus|with|mas|más)\b",
        texto,
        flags=re.IGNORECASE,
    ):
        segmento = segmento.strip()
        if not segmento:
            continue
        if _cantidad_negativa(segmento):
            segmentos.append(
                {"segmento": segmento, "estado": "negativa", "cantidad": 0,
                 "candidatos": [], "elegido": None, "otro": None}
            )
            no_entendidos.append(segmento)
            continue
        # Un monto con $ y un porcentaje jamás son cantidad ni producto.
        segmento_limpio = re.sub(r"\$\s*\d+(?:[.,]\d+)?", " ", segmento)
        segmento_limpio = re.sub(r"\d+(?:[.,]\d+)?\s*%", " ", segmento_limpio)
        tokens = normalizar(segmento_limpio).split()
        cantidad = 1
        unidad_segmento = None
        resto: list[str] = []
        cantidad_tomada = False
        for token in tokens:
            if not cantidad_tomada and re.fullmatch(r"\d+(?:\.\d+)?", token):
                cantidad = float(token) if "." in token else int(token)
                cantidad_tomada = True
                continue
            if not cantidad_tomada and token in ("medio", "media", "half"):
                cantidad, cantidad_tomada = 0.5, True
                continue
            if not cantidad_tomada and token in NUMEROS_PALABRA:
                cantidad, cantidad_tomada = NUMEROS_PALABRA[token], True
                continue
            if not cantidad_tomada and re.fullmatch(r"x\d+", token):
                cantidad, cantidad_tomada = int(token[1:]), True
                continue
            if token in _UNIDADES_CANTIDAD:
                if unidad_segmento is None:
                    unidad_segmento = _UNIDADES_CANTIDAD[token]
                continue
            if token in PALABRAS_CANTIDAD:
                continue
            resto.append(token)

        # Pedidos en inglés: traducir la palabra de búsqueda al catálogo.
        resto = [TRADUCCIONES_INGLES.get(token, token) for token in resto]
        candidatos, correcciones_segmento = _candidatos_con_correccion(
            catalogo, " ".join(resto), resto
        )
        correcciones.extend(correcciones_segmento)
        if not candidatos:
            segmentos.append(
                {"segmento": segmento, "estado": "dudoso", "cantidad": cantidad,
                 "candidatos": [], "elegido": None, "otro": None}
            )
            no_entendidos.append(segmento)
            continue

        primer = candidatos[0]
        # Guarda P14: el elegido solo entra si el segmento muestra intención
        # de compra y el producto coincide de verdad con lo dicho (nombre
        # presente en el segmento o corrección ortográfica hacia su nombre).
        # Sin eso, el segmento queda dudoso y sin candidatos (ni reglas ni
        # el modelo pueden agregar algo no pedido desde ahí).
        tokens_contenido = [t for t in resto if len(t) >= 4]
        nombres_primer = set(normalizar(primer.get("nombre", "")).split())
        # Coincide el sustantivo principal del nombre (tal cual o en
        # singular: «cominos» → comino), no solo un descriptor genérico
        # («completo» en «menú completo…» no es el aliño completo).
        tokens_coinciden = set(tokens_contenido) | {
            t[:-1] for t in tokens_contenido if len(t) > 3
        }
        primer_token_nombre = next(
            (t for t in normalizar(primer.get("nombre", "")).split() if len(t) >= 3),
            "",
        )
        coincidencia_nombre = primer_token_nombre in tokens_coinciden
        correccion_valida = any(
            corr.get("corregida") == primer_token_nombre
            for corr in correcciones_segmento
        )
        intencion_segmento = (
            intencion_global
            or bool(set(tokens) & verbos_orden)
            or any(t.isdigit() or re.fullmatch(r"x\d+", t) for t in tokens)
            or len(tokens_contenido) <= 4
        )
        if not intencion_segmento or not (coincidencia_nombre or correccion_valida):
            segmentos.append(
                {"segmento": segmento, "estado": "dudoso", "cantidad": cantidad,
                 "candidatos": [], "elegido": None, "otro": None}
            )
            no_entendidos.append(segmento)
            continue

        tokens_primer_nombre = {
            t for t in normalizar(primer.get("nombre", "")).split() if len(t) >= 4
        }
        parecidos = [
            producto
            for producto in candidatos[1:]
            if tokens_primer_nombre & set(normalizar(producto.get("nombre", "")).split())
        ]
        if parecidos:
            # Cambio 6: similares los resuelve el programa (el más barato),
            # nunca el modelo; el aviso nombra elegido y alternativa.
            grupo = [primer, *parecidos]
            orden_rank = {producto["id"]: indice for indice, producto in enumerate(candidatos)}

            def clave_precio(producto):
                return (Decimal(str(producto["precio_unitario"])), orden_rank[producto["id"]])

            elegido = min(grupo, key=clave_precio)
            resto_grupo = [producto for producto in grupo if producto["id"] != elegido["id"]]
            otro = min(resto_grupo, key=clave_precio) if resto_grupo else None
            estado = "similar"
            if otro is not None:
                avisos.append(
                    {
                        "elegido_id": elegido["id"],
                        "elegido_nombre": elegido.get("nombre", elegido["id"]),
                        "elegido_precio": elegido.get("precio_unitario"),
                        "otro_id": otro["id"],
                        "otro_nombre": otro.get("nombre", otro["id"]),
                        "otro_precio": otro.get("precio_unitario"),
                    }
                )
        else:
            elegido, otro, estado = primer, None, "alta"

        # Unidades y conversión (P18 Arreglos 4–6): kilos/litros se convierten
        # a presentaciones del catálogo diciendo la conversión en una línea;
        # si la unidad no calza con la venta del producto, se pregunta y no
        # se agrega nada de este segmento.
        items_convertidos, conversion_linea, pregunta = _convertir_cantidad(
            catalogo, elegido, cantidad, unidad_segmento
        )
        if pregunta is not None:
            preguntas.append(pregunta)
            segmentos.append(
                {"segmento": segmento, "estado": "dudoso", "cantidad": cantidad,
                 "candidatos": [], "elegido": None, "otro": None}
            )
            no_entendidos.append(segmento)
            continue
        if conversion_linea:
            conversiones.append(conversion_linea)

        segmentos.append(
            {"segmento": segmento, "estado": estado, "cantidad": cantidad,
             "candidatos": candidatos, "elegido": elegido, "otro": otro}
        )
        for producto_id, cantidad_item in items_convertidos:
            if producto_id not in items:
                orden.append(producto_id)
            items[producto_id] = items.get(producto_id, 0) + int(cantidad_item)

    if any(segmento["estado"] == "dudoso" for segmento in segmentos):
        confianza = "baja"
    elif any(segmento["estado"] == "similar" for segmento in segmentos):
        confianza = "media"
    else:
        confianza = "alta"
    return {
        "segmentos": segmentos,
        "items": [
            {"producto_id": producto_id, "cantidad": items[producto_id]}
            for producto_id in orden
        ],
        "no_entendidos": no_entendidos,
        "avisos_similares": avisos,
        "confianza": confianza,
        "correcciones_ortograficas": correcciones,
        "preguntas": preguntas,
        "conversiones": conversiones,
    }


def _respaldo_sin_ia(texto: str, catalogo: Catalogo) -> tuple[list[dict], list[str]]:
    """Respaldo histórico: ítems y no entendidos de las reglas (sin modelo)."""
    analisis = _analizar_reglas(texto, catalogo)
    return analisis["items"], analisis["no_entendidos"]


def formatear_aviso_similar(aviso: dict, idioma: str = "es") -> str:
    """Texto del aviso de productos parecidos, con nombres y precios del catálogo."""
    elegido = (
        f"{aviso['elegido_nombre']} ({formato_dinero(aviso['elegido_precio'])})"
        if aviso.get("elegido_precio") is not None
        else aviso["elegido_nombre"]
    )
    otro = (
        f"{aviso['otro_nombre']} ({formato_dinero(aviso['otro_precio'])})"
        if aviso.get("otro_precio") is not None
        else aviso["otro_nombre"]
    )
    if idioma == "en":
        return f"I picked {elegido}. We also have {otro}. Prefer that one?"
    return f"Elegí el {elegido}. También tenemos el {otro}. ¿Prefieres ese?"


def formatear_correcciones(correcciones: list[dict], idioma: str = "es") -> list[str]:
    """Líneas visibles de corrección ortográfica detectada (P-usuario)."""
    lineas: list[str] = []
    vistas: set[tuple[str, str]] = set()
    for correccion in correcciones or []:
        clave = (correccion.get("original", ""), correccion.get("corregida", ""))
        if not clave[0] or not clave[1] or clave in vistas:
            continue
        vistas.add(clave)
        if idioma == "en":
            lineas.append(f'I read "{clave[0]}" as {clave[1]}.')
        else:
            lineas.append(f"Entendí «{clave[0]}» como {clave[1]}.")
    return lineas


def _timeout_para_modelo(
    config: ConfigLLM | None, plazo_segundos: float, inicio: float
) -> float:
    """Segundos que quedan del plazo duro, sin pasar del timeout configurado."""
    restante = plazo_segundos - (time.perf_counter() - inicio)
    limite = float(config.timeout_seconds) if config is not None else 6.0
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
    usuario_modelo: str | None = None,
) -> dict:
    """Convierte un mensaje del cliente en ítems, reglas primero (P11).

    Las reglas sin modelo resuelven los segmentos claros y los parecidos
    (con aviso); solo los dudosos van al modelo, en una única llamada
    con candidatos acotados. Devuelve ``{"items", "no_entendidos",
    "modo", "metricas", "avisos_similares", "confianza"}`` donde
    ``modo`` es ``"reglas"`` (sin llamar), ``"modelo"`` (el modelo
    resolvió los dudosos) o ``"respaldo"`` (falló el modelo y manda
    lo que las reglas lograron). ``metricas`` trae los datos reales
    de ``llamar_modelo`` o ``None`` sin llamada.

    ``llamador`` permite inyectar un falso en pruebas: una función
    ``(mensajes, timeout) -> dict`` con la salida de ``llamar_modelo``.
    El parámetro ``ejemplos`` se conserva por compatibilidad y ya no
    se usa: el prompt nuevo no lleva el catálogo completo (P11 Cambio 2).
    """
    if not texto or not str(texto).strip():
        return {
            "items": [],
            "no_entendidos": [],
            "modo": "respaldo",
            "metricas": None,
            "avisos_similares": [],
            "confianza": "baja",
            "correcciones_ortograficas": [],
        }

    inicio = time.perf_counter()
    analisis = _analizar_reglas(str(texto), catalogo)
    dudosos = [s for s in analisis["segmentos"] if s["estado"] == "dudoso"]
    negativos = [s["segmento"] for s in analisis["segmentos"] if s["estado"] == "negativa"]

    # Modo cerebro (P12, aprobado por el usuario): con Nebius y clave,
    # el modelo interpreta TODOS los segmentos del pedido (solo entre
    # candidatos, sin precios); las reglas quedan de respaldo si falla,
    # devuelve vacío habiendo ítems claros o pasa el plazo.
    config_efectiva = config if config is not None else obtener_config()
    cerebro = (
        config_efectiva.provider == "nebius"
        and bool(config_efectiva.api_key)
        and bool(config_efectiva.modelo_para_interpretar())
        and plazo_segundos > 0
    )
    avisos = [] if cerebro else analisis["avisos_similares"]
    segmentos_modelo = (
        [s for s in analisis["segmentos"] if s["estado"] != "negativa"]
        if cerebro
        else dudosos
    )

    def resultado(items, no_entendidos, modo, metricas) -> dict:
        return {
            "items": items,
            "no_entendidos": no_entendidos,
            "modo": modo,
            "metricas": metricas,
            "avisos_similares": avisos,
            "confianza": analisis["confianza"],
            "correcciones_ortograficas": analisis.get("correcciones_ortograficas", []),
            "preguntas": analisis.get("preguntas", []),
            "conversiones": analisis.get("conversiones", []),
        }

    if not dudosos and not cerebro:
        return resultado(analisis["items"], analisis["no_entendidos"], "reglas", None)

    if plazo_segundos <= 0:
        return resultado(analisis["items"], analisis["no_entendidos"], "respaldo", None)

    def llamar(mensajes: list[dict], timeout: float) -> dict:
        if llamador is not None:
            return llamador(mensajes, timeout)
        return llamar_modelo(
            mensajes,
            timeout=timeout,
            transporte=transporte,
            config=config_efectiva,
            modelo=config_efectiva.modelo_para_interpretar() or None,
            # 400 y no 150 (P11): el razonamiento consume la misma cuota
            # de salida y con 150 el JSON se truncaba (medido en T11).
            max_tokens=400,
            reasoning_effort="minimal",
        )

    lineas_segmentos: list[str] = []
    permitidos: set[str] = set()
    for segmento in segmentos_modelo:
        candidatos = segmento["candidatos"][:8]
        permitidos.update(producto["id"] for producto in candidatos)
        listado = (
            "; ".join(
                f"{producto['id']}: {producto.get('nombre', producto['id'])} "
                f"({producto.get('presentacion', '')})"
                for producto in candidatos
            )
            or "sin candidatos"
        )
        lineas_segmentos.append(f'- "{segmento["segmento"]}": {listado}')
    mensajes = [
        {
            "role": "system",
            "content": (
                "Eres el interprete de pedidos de la tienda SaborAndino. "
                "Responde SOLO este JSON: "
                '{"items": [{"producto_id": "...", "cantidad": N}], '
                '"no_entendidos": ["..."]}. '
                "Usa unicamente los ids candidatos de cada segmento. "
                "Cantidad entera de 1 o mas (1 si no se dice). "
                "Si un segmento no tiene candidato valido, pon su texto en no_entendidos. "
                "Sin explicaciones ni texto adicional."
            ),
        },
        {
            "role": "user",
            "content": (
                "Segmentos del mensaje:\n" if cerebro else "Segmentos dudosos del mensaje:\n"
            )
            + "\n".join(lineas_segmentos),
        },
    ]

    # Presupuesto P16 Parte D: con usuario identificado manda el tope
    # (por persona/día, kill switch, cortacircuitos) y el tamaño de entrada.
    if usuario_modelo is not None:
        caracteres_entrada = sum(len(str(m.get("content", ""))) for m in mensajes)
        if not puede_llamar_modelo(config_efectiva, usuario_modelo) or (
            config_efectiva.max_input_chars
            and caracteres_entrada > config_efectiva.max_input_chars
        ):
            return resultado(analisis["items"], analisis["no_entendidos"], "limite", None)

    try:
        timeout_modelo = _timeout_para_modelo(config_efectiva, plazo_segundos, inicio)
        if timeout_modelo < 0.1:
            return resultado(
                analisis["items"], analisis["no_entendidos"], "respaldo", None
            )
        resultado_modelo = llamar(mensajes, timeout_modelo)
        registrar_llamada_modelo(
            config_efectiva,
            usuario_modelo,
            fallo_circuito=es_fallo_circuito(
                latencia_ms=resultado_modelo.get("latencia_ms")
            ),
        )
        datos = _extraer_json(str(resultado_modelo.get("texto", "")))
        items_modelo, no_entendidos_modelo = _validar_items_modelo(
            datos, catalogo, permitidos=permitidos
        )
    except Exception as error_modelo:
        # Intencional: cualquier fallo del modelo (red, timeout, JSON
        # roto o forma inválida) deja lo que las reglas lograron. Nunca
        # se usa una salida del modelo que no pasó la validación.
        registrar_llamada_modelo(
            config_efectiva,
            usuario_modelo,
            fallo_circuito=es_fallo_circuito(error_modelo),
        )
        return resultado(analisis["items"], analisis["no_entendidos"], "respaldo", None)

    metricas = {
        clave: resultado_modelo.get(clave)
        for clave in ("modelo", "latencia_ms", "tokens_por_seg", "tokens_entrada", "tokens_salida")
    }

    if cerebro:
        # Guarda P14: el cerebro no puede traer más productos distintos
        # que segmentos analizados ni cantidades mayores que las pedidas
        # por segmento; si se pasa, manda el respaldo de reglas.
        ids_distintos = {item["producto_id"] for item in items_modelo}
        if len(ids_distintos) > len(segmentos_modelo) and analisis["items"]:
            return resultado(
                analisis["items"],
                [*negativos, *no_entendidos_modelo],
                "respaldo",
                metricas,
            )
        topes: dict[str, int] = {}
        for seg in segmentos_modelo:
            for cand in seg["candidatos"]:
                topes[cand["id"]] = max(topes.get(cand["id"], 0), seg.get("cantidad") or 1)
        items_modelo = [
            {
                **item,
                "cantidad": min(
                    item["cantidad"], topes.get(item["producto_id"], item["cantidad"])
                ),
            }
            for item in items_modelo
        ]
        # El cerebro manda: sus ítems validados son la respuesta. Solo
        # si no trajo nada habiendo ítems claros manda el respaldo.
        if not items_modelo and analisis["items"]:
            return resultado(
                analisis["items"],
                [*negativos, *no_entendidos_modelo],
                "respaldo",
                metricas,
            )
        return resultado(
            list(items_modelo), [*negativos, *no_entendidos_modelo], "modelo", metricas
        )

    fusion: dict[str, int] = {}
    orden_fusion: list[str] = []
    for item in [*analisis["items"], *items_modelo]:
        if item["producto_id"] not in fusion:
            orden_fusion.append(item["producto_id"])
        fusion[item["producto_id"]] = fusion.get(item["producto_id"], 0) + item["cantidad"]
    items_finales = [
        {"producto_id": producto_id, "cantidad": fusion[producto_id]}
        for producto_id in orden_fusion
    ]
    return resultado(
        items_finales, [*negativos, *no_entendidos_modelo], "modelo", metricas
    )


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


def _gramos_de_presentacion(presentacion: str) -> Decimal | None:
    """Gramos de una presentación como "Funda 50 g" o "Funda 1 kg"; None si no trae."""
    coincidencia = re.search(r"(\d+(?:[.,]\d+)?)\s*(kg|g)\b", normalizar(presentacion or ""))
    if coincidencia is None:
        return None
    valor = Decimal(coincidencia.group(1).replace(",", "."))
    return valor * 1000 if coincidencia.group(2) == "kg" else valor


def _productos_mencionados(catalogo: Catalogo, texto_normalizado: str) -> list[dict]:
    """Productos cuyo nombre o presentación comparte palabras con el texto.

    Ordena por cantidad de palabras coincidentes plenas, luego por
    nombre: sirve para comparar y para sugerir recetas sin agregar
    nada al carrito.
    """
    return [producto for _, producto in _mencionados_con_solape(catalogo, texto_normalizado)]


def _mencionados_con_solape(catalogo: Catalogo, texto_normalizado: str) -> list[tuple[int, dict]]:
    # Tokens completos y sin stopwords: nada de "que" dentro de "queso".
    tokens = {
        token
        for token in texto_normalizado.split()
        if len(token) >= 2
        and token
        not in {"de", "o", "el", "la", "los", "las", "en", "que", "me", "mas", "por", "para", "con", "y", "a", "un", "una", "es", "su", "al"}
    }
    candidatos: list[tuple[int, str, str, dict]] = []
    for producto in catalogo.productos.values():
        hay_tokens = set(
            normalizar(
                f"{producto.get('nombre', '')} {producto.get('presentacion', '')}"
            ).split()
        )
        solape = sum(1 for token in tokens if token in hay_tokens)
        if solape:
            candidatos.append(
                (solape, normalizar(producto.get("nombre", "")), producto["id"], producto)
            )
    candidatos.sort(key=lambda item: (-item[0], item[1], item[2]))
    return [(solape, producto) for solape, _, _, producto in candidatos]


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
            ("alergico", "alergica", "alergia", "alergenos", "gluten", "soy", "al", "que", "puedo", "usar", "tiene", "tienen", "allergic", "allergy", "allergen", "allergens", "am", "i", "to", "the"),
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

    if any(palabra in normalizado for palabra in ("stock", "cuantos quedan", "cuantos hay", "disponibles", "queda", "suficiente")):
        frase = _frase_sin_disparadores(
            normalizado,
            ("cuanto", "cuantos", "stock", "quedan", "hay", "disponibles", "de", "tienen", "tiene", "how", "much", "many", "of", "is", "there"),
        )
        frase = " ".join(TRADUCCIONES_INGLES.get(token, token) for token in frase.split())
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

    # Presupuesto (P09 Cambio C): el monto sale del texto; no se arma carrito.
    monto_presupuesto = re.search(r"\$\s*(\d+(?:[.,]\d+)?)", texto or "")
    if monto_presupuesto and any(
        fragmento in normalizado
        for fragmento in ("presupuesto", "me alcanza", "tengo", "budget", "afford", "i have")
    ):
        monto = Decimal(monto_presupuesto.group(1).replace(",", "."))
        return (
            f"Con {formato_dinero(monto)} puedo sugerirte una cena sencilla. "
            "Cuéntame qué quieres cocinar y te armo la lista."
            if es
            else f"With {formato_dinero(monto)} I can suggest a simple dinner. "
            "Tell me what you want to cook and I'll build the list."
        )

    # Fiesta o kit sin modelo (P09 Cambio C): no inventa listas.
    tokens_no = set(normalizado.split())
    es_fiesta = bool(
        tokens_no & {"navidad", "navidena", "navideno", "christmas"}
        or "ano nuevo" in normalizado
        or "new year" in normalizado
    )
    pide_fiesta = bool(
        tokens_no
        & {"lista", "kit", "armame", "necesito", "llevo", "cena", "list", "dinner", "party", "build"}
    )
    if es_fiesta and pide_fiesta:
        return (
            "Para eso te armo un kit. Cuéntame para cuántas personas y qué quieres cocinar."
            if es
            else "For that I'll put together a kit for you. Tell me how many people and what you want to cook."
        )

    # Receta preguntada (P09 Cambio C): sugiere con elegir_receta, sin agregar.
    if any(
        fragmento in normalizado
        for fragmento in (
            "que puedo cocinar",
            "que hago",
            "como hago",
            "como se hace",
            "como preparo",
            "receta de",
            "what can i cook",
            "how do i make",
        )
    ):
        receta_encontrada = None
        tokens_receta = {t for t in normalizado.split() if len(t) >= 4}
        for receta in sorted(catalogo.recetas.values(), key=lambda r: r["id"]):
            solape = sum(
                1
                for t in tokens_receta
                if t in normalizar(receta.get("nombre", "")).split()
            )
            if solape and (
                receta_encontrada is None
                or solape > receta_encontrada[0]
            ):
                receta_encontrada = (solape, receta)
        if receta_encontrada is None:
            mencionados = _productos_mencionados(catalogo, normalizado)
            if mencionados:
                eleccion = elegir_receta(
                    catalogo, {producto["id"]: 1 for producto in mencionados}
                )
                if eleccion["receta"] is not None:
                    receta_encontrada = (1, eleccion["receta"])
        if receta_encontrada is not None:
            receta = receta_encontrada[1]
            nombre_receta = (
                receta.get("nombre", "")
                if es
                else receta.get("nombre_en", receta.get("nombre", ""))
            )
            return (
                f"Te recomiendo {nombre_receta}: {receta.get('porciones')} "
                f"porciones, {receta.get('tiempo_minutos')} min. "
                "¿Quieres que te pase la receta completa?"
                if es
                else f"I recommend {nombre_receta}: {receta.get('porciones')} "
                f"servings, {receta.get('tiempo_minutos')} min. "
                "Want the full recipe?"
            )

    # Características (P09 Cambio C): la descripción del dato manda.
    # «¿Para qué se usa la canela?» entra por aquí igual que «sirve».
    if any(
        fragmento in normalizado
        for fragmento in (
            "para que sirve",
            "sirve para",
            "para que se usa",
            "para que se utiliza",
            "para que es",
            "como se usa",
            "descripcion de",
            "descripcion del",
            "describeme",
            "que se usa",
            "se usa para",
            "que es el",
            "que es la",
            "diferencia",
            "es puro",
            "es mezclado",
            "son lo mismo",
            "used for",
            "how to use",
            "how do i use",
        )
    ):
        frase = _frase_sin_disparadores(
            normalizado,
            ("para", "que", "sirve", "es", "diferencia", "entre", "y", "o", "puro", "mezclado", "son", "lo", "mismo", "en", "se", "usa", "utiliza", "how", "to", "use", "used", "for", "do", "i", "what", "is", "the", "a", "an"),
        )
        frase = " ".join(TRADUCCIONES_INGLES.get(token, token) for token in frase.split())
        producto_car = _buscar_por_palabras(catalogo, frase, frase.split())
        if producto_car is not None and producto_car.get("descripcion"):
            return (
                f"{producto_car.get('nombre', producto_car['id'])}: "
                f"{producto_car['descripcion']}"
            )
        return (
            "No tengo más detalle de ese producto, ¿quieres ver su precio?"
            if es
            else "I don't have more detail on that product. Do you want to see its price?"
        )

    # Comparar (P09 Cambio C): precio por gramo calculado por el programa.
    # Sin signo $ a propósito: es un cálculo comparativo, no un precio de venta.
    if any(
        fragmento in normalizado
        for fragmento in ("conviene", "mas barato", "mas economico", "por gramo", "per gram", "which is cheaper")
    ):
        # Solo elegibles con solape de 2+ palabras: evita que un adjetivo
        # suelto ("entero") arrastre productos ajenos a la comparación.
        mencionados = _mencionados_con_solape(catalogo, normalizado)
        con_gramos: list[tuple[dict, Decimal]] = []
        for solape, producto in mencionados[:5]:
            if solape < 2:
                continue
            gramos = _gramos_de_presentacion(producto.get("presentacion", ""))
            if gramos:
                con_gramos.append((producto, gramos))
        if len(con_gramos) >= 2:
            # El segundo se elige por el token de nombre más largo que
            # comparte con el primero ("mozzarella" antes que "bloque").
            primero, gramos1 = con_gramos[0]
            tokens_primero = set(normalizar(primero.get("nombre", "")).split())
            segundo, gramos2 = max(
                con_gramos[1:],
                key=lambda par: max(
                    (len(t) for t in tokens_primero & set(normalizar(par[0].get("nombre", "")).split()) if len(t) >= 4),
                    default=0,
                ),
            )
            por_gramo1 = (
                Decimal(str(primero["precio_unitario"])) / gramos1
            ).quantize(Decimal("0.0001"))
            por_gramo2 = (
                Decimal(str(segundo["precio_unitario"])) / gramos2
            ).quantize(Decimal("0.0001"))
            if por_gramo1 == por_gramo2:
                cierre = (
                    "Cuestan lo mismo por gramo."
                    if es
                    else "They cost the same per gram."
                )
            else:
                barato = primero if por_gramo1 < por_gramo2 else segundo
                cierre = (
                    f"Rinde más {barato.get('nombre', barato['id'])} por gramo."
                    if es
                    else f"{barato.get('nombre', barato['id'])} goes further per gram."
                )
            return (
                f"Por gramo: {primero.get('nombre', '')} ({primero.get('presentacion', '')}) "
                f"{por_gramo1} por gramo; {segundo.get('nombre', '')} "
                f"({segundo.get('presentacion', '')}) {por_gramo2} por gramo. {cierre}"
                if es
                else f"Per gram: {primero.get('nombre', '')} ({primero.get('presentacion', '')}) "
                f"{por_gramo1} per gram; {segundo.get('nombre', '')} "
                f"({segundo.get('presentacion', '')}) {por_gramo2} per gram. {cierre}"
            )
        if mencionados:
            listados = "; ".join(
                f"{p.get('nombre', p['id'])}: {formato_dinero(p['precio_unitario'])}"
                for _, p in mencionados[:2]
            )
            return (
                f"No pude comparar por gramo con esos datos. Te muestro los precios: {listados}."
                if es
                else f"I couldn't compare those per gram with the data I have. Prices: {listados}."
            )
        return (
            "No pude comparar esos productos con los datos que tengo."
            if es
            else "I couldn't compare those products with the data I have."
        )

    es_pregunta_precio = (
        any(
            palabra in normalizado
            for palabra in ("cuesta", "cuanto vale", "precio", "a como", "a cuanto", "cuanto es")
        )
        or "how much" in normalizado
        or bool(set(normalizado.split()) & {"price", "cost"})
    )
    if es_pregunta_precio:
        frase = _frase_sin_disparadores(
            normalizado,
            ("cuanto", "cuesta", "vale", "precio", "a", "como", "el", "la", "de", "how", "much", "is", "the", "does", "do", "cost", "price"),
        )
        frase = " ".join(TRADUCCIONES_INGLES.get(token, token) for token in frase.split())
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
        if frase:
            # Pregunta de precio por algo que no existe: error fijo, sin inventar.
            return ERR_PRODUCTO if es else "I could not find that product at SaborAndino."

    if any(palabra in normalizado for palabra in ("tienes", "tiene", "hay")):
        frase = normalizado.split("tienes")[-1].split("hay")[-1].strip()
        frase = _frase_sin_disparadores(
            frase,
            ("tiene", "el", "la", "los", "las", "buenas", "buenos", "hola", "hey", "hello", "hi", "oye", "disculpe", "disculpa"),
        )
        frase = " ".join(TRADUCCIONES_INGLES.get(token, token) for token in frase.split())
        # Búsqueda tolerante («orégano molido» encuentra el orégano seco):
        # por palabras sueltas, no solo la frase exacta.
        candidatos = candidatos_desde_texto(catalogo, frase) if frase else []
        if frase and not candidatos:
            if not buscar_producto(catalogo, frase.split()[-1] if frase.split() else ""):
                return ERR_PRODUCTO if es else "I could not find that product at SaborAndino."
        elif frase and len(frase.split()) <= 3 and candidatos:
            # «¿Tiene cúrcuma?» es pregunta de disponibilidad: se responde
            # con lo que hay (sin precio y sin agregar nada al carrito).
            # Solo candidatos cuyo nombre trae la PRIMERA palabra buscada
            # («carne molida» → la carne molida, no la pimienta molida; la
            # búsqueda por etiquetas puede traer congéneres).
            primer_token = frase.split()[0] if frase.split() else ""
            relevantes = [
                p
                for p in candidatos
                if primer_token
                in set(normalizar(f"{p.get('nombre', '')}").split())
            ]
            nombres = "; ".join(
                f"{p.get('nombre', p['id'])} ({p.get('presentacion', '')})"
                for p in (relevantes or candidatos)[:2]
            )
            return f"Sí, tenemos {nombres}." if es else f"Yes, we have {nombres}."

    return None


def atender_mensaje(
    texto: str,
    catalogo: Catalogo,
    idioma: str = "es",
    **kwargs_interpretar,
) -> dict:
    """Atiende un mensaje según su intención (P09 Cambio A).

    Vacío, manipulación y descuento tienen mensaje fijo; saludo y
    categorías van a su plantilla; pregunta va solo a plantillas del
    catálogo y **nunca** agrega al carrito; pedido sigue el flujo de
    interpretación actual, salvo cantidad negativa, que se rechaza
    con su mensaje fijo. Devuelve siempre ``{tipo, texto, items,
    no_entendidos, modo, metricas}``.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    def respuesta_fija(texto_fijo: str) -> dict:
        return {
            "tipo": "respuesta",
            "texto": texto_fijo,
            "items": [],
            "no_entendidos": [],
            "modo": "plantilla",
            "metricas": None,
            "avisos_similares": [],
            "confianza": None,
            "correcciones_ortograficas": [],
        }

    intencion = clasificar_intencion(texto)
    if intencion == "vacio":
        return respuesta_fija(MSG_PEDIR_ALGO[idioma])
    if intencion == "manipulacion":
        return respuesta_fija(MSG_NO_PUEDO[idioma])
    if intencion == "descuento":
        return respuesta_fija(MSG_DESCUENTO[idioma])
    if intencion == "saludo":
        return respuesta_fija(MENSAJE_BIENVENIDA[idioma])
    if intencion in ("categorias", "pregunta"):
        plantilla = responder_plantilla(texto, catalogo, idioma)
        return respuesta_fija(plantilla if plantilla is not None else MSG_PEDIR_ALGO[idioma])
    if _cantidad_negativa(texto):
        return respuesta_fija(MSG_NO_ENTIENDO_CANTIDAD[idioma])

    interpretacion = interpretar_pedido(texto, catalogo, **kwargs_interpretar)
    return {
        "tipo": "pedido",
        "texto": None,
        "items": interpretacion["items"],
        "no_entendidos": interpretacion["no_entendidos"],
        "modo": interpretacion["modo"],
        "metricas": interpretacion["metricas"],
        "avisos_similares": interpretacion.get("avisos_similares", []),
        "confianza": interpretacion.get("confianza"),
        "correcciones_ortograficas": interpretacion.get("correcciones_ortograficas", []),
        "preguntas": interpretacion.get("preguntas", []),
        "conversiones": interpretacion.get("conversiones", []),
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

    # Despedida de la compra confirmada (repartidor, gracias, felices
    # fiestas, regresa y recordatorio de la receta), igual que en pantalla.
    if lineas_resumen:
        partes.extend(burbujas_cierre_venta(datos_flujo, idioma))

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
    catalogo: Catalogo | None = None,
    usuario_modelo: str | None = None,
) -> dict:
    """Arma la respuesta con plantilla; el modelo solo abre si está activado.

    Por defecto (``LLM_REDACT_WITH_MODEL`` apagado) no se llama a
    ningún modelo: devuelve la plantilla fija con ``modo="plantilla"``
    (P11 Cambio 4). Con la opción encendida, el modelo escribe UNA
    frase amable de apertura (máx. 25 palabras, ``max_tokens=60``) y
    el resto sigue siendo plantilla; la frase se descarta si trae
    ``$``, dígitos, un emoji, más de 25 palabras o un producto que
    no está en el carrito (esto último solo si se pasa ``catalogo``,
    buscando el nombre completo en el catálogo). ``ejemplos`` se
    conserva por compatibilidad y ya no se usa en el prompt.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    def plantilla() -> dict:
        return {"texto": redactar_plantilla(datos_flujo, idioma), "modo": "plantilla", "metricas": None}

    config_efectiva = config if config is not None else obtener_config()
    if not config_efectiva.redact_with_model:
        return plantilla()
    if plazo_segundos <= 0:
        return plantilla()

    def llamar(mensajes: list[dict], timeout: float) -> dict:
        if llamador is not None:
            return llamador(mensajes, timeout)
        return llamar_modelo(
            mensajes,
            timeout=timeout,
            transporte=transporte,
            config=config_efectiva,
            modelo=config_efectiva.model_id or None,
            max_tokens=60,
            reasoning_effort="minimal",
        )

    idioma_nombre = "español" if idioma == "es" else "inglés (English)"
    nombres_carrito = [
        linea.get("nombre", linea.get("id", ""))
        for linea in (datos_flujo.get("resumen") or {}).get("lineas", [])
    ]
    mensajes = [
        {
            "role": "system",
            "content": (
                "Escribe SOLO una frase amable de apertura para el mensaje de compra "
                f"de la tienda SaborAndino, en {idioma_nombre}, tono de vendedor de "
                "barrio, natural y breve. Máximo 25 palabras. Sin números, sin "
                "precios, sin productos, sin emojis. Solo la frase, sin comillas."
            ),
        },
        {
            "role": "user",
            "content": (
                "Productos del cliente: "
                + (", ".join(nombres_carrito) or "ninguno")
                + ". Escribe solo la frase de apertura."
            ),
        },
    ]

    # Presupuesto P16 Parte D: sin cupo (o entrada muy grande) va plantilla.
    if usuario_modelo is not None:
        caracteres_entrada = sum(len(str(m.get("content", ""))) for m in mensajes)
        if not puede_llamar_modelo(config_efectiva, usuario_modelo) or (
            config_efectiva.max_input_chars
            and caracteres_entrada > config_efectiva.max_input_chars
        ):
            return plantilla()

    inicio = time.perf_counter()
    try:
        timeout_modelo = _timeout_para_modelo(config_efectiva, plazo_segundos, inicio)
        if timeout_modelo < 0.1:
            return plantilla()
        resultado_modelo = llamar(mensajes, timeout_modelo)
        registrar_llamada_modelo(
            config_efectiva,
            usuario_modelo,
            fallo_circuito=es_fallo_circuito(
                latencia_ms=resultado_modelo.get("latencia_ms")
            ),
        )
        frase = " ".join(str(resultado_modelo.get("texto", "")).split())
    except Exception as error_modelo:
        # Mismo criterio que al interpretar: fallo del modelo, plantilla.
        registrar_llamada_modelo(
            config_efectiva,
            usuario_modelo,
            fallo_circuito=es_fallo_circuito(error_modelo),
        )
        return plantilla()

    if not frase or len(frase.split()) > 25:
        return plantilla()
    if "$" in frase or re.search(r"\d", frase) or _PATRON_EMOJI.search(frase):
        return plantilla()
    if catalogo is not None:
        ids_carrito = {
            linea.get("id")
            for linea in (datos_flujo.get("resumen") or {}).get("lineas", [])
        }
        frase_normalizada = normalizar(frase)
        for producto in catalogo.productos.values():
            if producto["id"] in ids_carrito:
                continue
            if normalizar(producto.get("nombre", "")) in frase_normalizada:
                return plantilla()

    metricas = {
        clave: resultado_modelo.get(clave)
        for clave in ("modelo", "latencia_ms", "tokens_por_seg", "tokens_entrada", "tokens_salida")
    }
    return {
        "texto": f"{frase}\n\n{redactar_plantilla(datos_flujo, idioma)}",
        "modo": "modelo",
        "metricas": metricas,
    }


def redactar_respuesta(datos_flujo: dict, idioma: str = "es", **kwargs) -> str:
    """Texto final de la compra: redactado y verificado, o plantilla fija."""
    return redactar_respuesta_detallada(datos_flujo, idioma, **kwargs)["texto"]
