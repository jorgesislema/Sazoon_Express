"""Lógica pura de la pantalla (P04), sin Streamlit.

Convierte mensajes del cliente en respuestas de la tienda usando el
núcleo (P01 a P03), arma las burbujas de la confirmación de compra y
prepara los datos de la pizarra de precios y del panel de
rendimiento. Todo texto visible y todo monto salen de aquí o del
catálogo: la pantalla solo pinta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote

from sazon.carrito import Carrito, agregar, resumen
from sazon.datos import ERR_PRODUCTO, Catalogo, formato_dinero, normalizar
from sazon.flujo import TITULOS, confirmar_compra
from sazon.interprete import armar_carrito, atender_mensaje, redactar_plantilla

# Textos fijos de la interfaz por idioma. Las claves son las mismas
# en ambos idiomas (hay una prueba que lo verifica).
TEXTOS = {
    "es": {
        "modo_oscuro": "Modo oscuro",
        "english": "English",
        "escribe": "Escribe tu pedido",
        "ejemplo_ph": "Ej.: 1 lb de arroz, comino y achiote",
        "ejemplo": "1 lb de arroz, comino y achiote",
        "enviar": "Enviar",
        "confirmar": "Confirmar compra",
        "buscar": "Buscar en la pizarra",
        "agregar": "+ Agregar",
        "agregar_ayuda": "Agrega este producto al carrito",
        "vaciar_ayuda": "Vaciar el carrito por completo",
        "ofertas_titulo": "OFERTAS DEL DÍA",
        "ofertas_subtitulo": "SaborAndino · Ecuador",
        "en_linea": "En línea · Ecuador",
        "whatsapp_enviar": "Enviar pedido por WhatsApp",
        "agregado_sugerencia": "Agregado:",
        "rendimiento": "Rendimiento",
        "sin_datos_rendimiento": "Aún no hay datos de rendimiento.",
        "agregado": "Claro, te lo agrego:",
        "no_encontrado": "Y no encontré:",
        "escribe_algo": "Escribe qué necesitas y te lo armo.",
        "productos_en_carrito": "productos en el carrito",
        "vaciar": "Vaciar carrito",
        "idea_cruzada": "Una idea para acompañar, sin apuro.",
        "porciones_minutos": "porciones",
        "minutos": "min",
        "pizarra_titulo": "Pizarra de precios",
        "aviso": "Precios de referencia de demostración.",
    },
    "en": {
        "modo_oscuro": "Dark mode",
        "english": "English",
        "escribe": "Type your order",
        "ejemplo_ph": "E.g.: 1 lb of rice, cumin and achiote",
        "ejemplo": "1 lb of rice, cumin and achiote",
        "enviar": "Send",
        "confirmar": "Confirm purchase",
        "buscar": "Search the price board",
        "agregar": "+ Add",
        "agregar_ayuda": "Add this product to the cart",
        "vaciar_ayuda": "Clear the whole cart",
        "ofertas_titulo": "DEALS OF THE DAY",
        "ofertas_subtitulo": "SaborAndino · Ecuador",
        "en_linea": "Online · Ecuador",
        "whatsapp_enviar": "Send order via WhatsApp",
        "agregado_sugerencia": "Added:",
        "rendimiento": "Performance",
        "sin_datos_rendimiento": "No performance data yet.",
        "agregado": "Sure, adding it:",
        "no_encontrado": "And I couldn't find:",
        "escribe_algo": "Tell me what you need and I'll put it together.",
        "productos_en_carrito": "items in the cart",
        "vaciar": "Clear cart",
        "idea_cruzada": "An idea to go with it, no rush.",
        "porciones_minutos": "servings",
        "minutos": "min",
        "pizarra_titulo": "Price board",
        "aviso": "Reference demo prices.",
    },
}

ETIQUETAS_RENDIMIENTO = {
    "es": {
        "modelo": "Modelo",
        "latencia": "Latencia",
        "tokens_seg": "Tokens por segundo",
        "modo": "Modo",
        "pasos": "Pasos del flujo",
        "no_disponible": "no disponible",
    },
    "en": {
        "modelo": "Model",
        "latencia": "Latency",
        "tokens_seg": "Tokens per second",
        "modo": "Mode",
        "pasos": "Flow steps",
        "no_disponible": "not available",
    },
}


def texto(clave: str, idioma: str) -> str:
    """Texto fijo de la interfaz para el idioma dado."""
    return TEXTOS[idioma][clave]


def idioma_desde_interruptor(ingles: bool) -> str:
    """Idioma según el interruptor ES/EN de la pantalla."""
    return "en" if ingles else "es"


def tema_desde_interruptor(oscuro: bool) -> str:
    """Tema según el interruptor claro/oscuro de la pantalla."""
    return "dark" if oscuro else "light"


def tema_oscuro_por_defecto(valor_entorno: str | None) -> bool:
    """¿Arranca en oscuro? Sí por defecto (escenario y pantalla grande).

    Solo ``APP_THEME_DEFAULT=light`` (sin importar mayúsculas ni
    espacios) arranca en claro; cualquier otro valor o la ausencia
    de la variable arranca en oscuro.
    """
    return str(valor_entorno or "").strip().casefold() != "light"


def _validar_idioma(idioma: str) -> None:
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")


@dataclass
class ResultadoMensaje:
    """Salida pura de procesar un mensaje del cliente."""

    tipo: str  # "respuesta" (plantilla) o "pedido" (interpretado)
    respuesta_tienda: str
    carrito: object = None
    items_agregados: list[dict] = field(default_factory=list)
    no_entendidos: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    modo: str = "plantilla"
    metricas: dict | None = None


def procesar_texto(
    mensaje: str,
    catalogo: Catalogo,
    carrito,
    idioma: str = "es",
    **kwargs_interpretar,
) -> ResultadoMensaje:
    """Procesa un mensaje y devuelve la respuesta de la tienda y el carrito nuevo.

    Con plantilla, el carrito no cambia. Con pedido, los ítems se
    agregan con las reglas de P01 (``armar_carrito``): lo que no se
    pudo agregar se reporta con el mensaje claro de P01 y no entra
    en silencio. La respuesta muestra solo montos de ``resumen``.
    """
    _validar_idioma(idioma)
    atendido = atender_mensaje(mensaje, catalogo, idioma, **kwargs_interpretar)

    if atendido["tipo"] == "respuesta":
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=atendido["texto"],
            carrito=carrito,
            modo="plantilla",
            metricas=None,
        )

    armado = armar_carrito(catalogo, atendido["items"], carrito)
    carrito_nuevo = armado["carrito"]
    errores = [error["error"] for error in armado["errores"]]
    ids_con_error = {error["producto_id"] for error in armado["errores"]}
    items_agregados = [
        item for item in atendido["items"] if item["producto_id"] not in ids_con_error
    ]

    partes: list[str] = []
    if items_agregados:
        detalle = resumen(catalogo, carrito_nuevo)
        partes.append(texto("agregado", idioma))
        for linea in detalle["lineas"]:
            if linea["id"] in {item["producto_id"] for item in items_agregados}:
                partes.append(
                    f"- {linea['cantidad']} x {linea['nombre']}: {formato_dinero(linea['subtotal'])}"
                )
        partes.append(f"Total: {formato_dinero(detalle['total'])}")

    if errores:
        partes.extend(errores)

    if atendido["no_entendidos"]:
        desconocidos = ", ".join(str(x) for x in atendido["no_entendidos"])
        partes.append(f"{texto('no_encontrado', idioma)} {desconocidos}.")

    if not items_agregados and not errores and atendido["no_entendidos"]:
        respuesta = ERR_PRODUCTO
    elif not partes:
        respuesta = texto("escribe_algo", idioma)
    else:
        respuesta = "\n".join(partes)

    return ResultadoMensaje(
        tipo="pedido",
        respuesta_tienda=respuesta,
        carrito=carrito_nuevo,
        items_agregados=items_agregados,
        no_entendidos=list(atendido["no_entendidos"]),
        errores=errores,
        modo=atendido["modo"],
        metricas=atendido["metricas"],
    )


# --- Burbujas de la confirmación de compra ------------------------------------


def burbujas_confirmacion(datos_flujo: dict, idioma: str = "es") -> list[str]:
    """Textos de las burbujas de la tienda al confirmar, en orden.

    Resumen con total del programa; mensaje fijo si el carrito está
    vacío o no hay receta; receta con tiempo, porciones y pasos;
    "De tu cocina" sin precio; venta sugerida con precio; y la
    cruzada sin presionar. Nunca inventa montos.
    """
    _validar_idioma(idioma)
    titulos = TITULOS[idioma]
    burbujas: list[str] = []

    lineas = (datos_flujo.get("resumen") or {}).get("lineas", [])
    if lineas:
        partes = [f"{titulos['resumen']}:"]
        for linea in lineas:
            partes.append(
                f"- {linea['cantidad']} x {linea['nombre']} ({linea.get('presentacion', '')})"
                f": {formato_dinero(linea['subtotal'])}"
            )
        partes.append(f"Total: {formato_dinero(datos_flujo['total'])}")
        burbujas.append("\n".join(partes))

    if datos_flujo.get("mensaje"):
        burbujas.append(str(datos_flujo["mensaje"]))
        sugerencias = datos_flujo.get("sugerencias_populares") or []
        if sugerencias:
            partes = [f"{titulos['venta_sugerida']}:"]
            for item in sugerencias:
                partes.append(
                    f"- {item.get('nombre', item.get('id'))} ({item.get('presentacion', '')})"
                    f": {formato_dinero(item['precio_unitario'])}"
                )
            burbujas.append("\n".join(partes))
        return burbujas

    receta = datos_flujo.get("receta")
    if receta:
        partes = [
            f"{titulos['receta']}: {receta.get('nombre', '')}",
            f"{receta.get('porciones')} {texto('porciones_minutos', idioma)}"
            f" · {receta.get('tiempo_minutos')} {texto('minutos', idioma)}",
        ]
        for numero, paso in enumerate(datos_flujo.get("pasos") or [], start=1):
            partes.append(f"{numero}. {paso}")
        burbujas.append("\n".join(partes))

        cocina = datos_flujo.get("de_tu_cocina") or []
        if cocina:
            partes = [f"{titulos['de_tu_cocina']}:"]
            partes.extend(f"- {item}" for item in cocina)  # jamás con precio
            burbujas.append("\n".join(partes))

    sugeridas = datos_flujo.get("venta_sugerida") or []
    if sugeridas:
        partes = [f"{titulos['venta_sugerida']}:"]
        for item in sugeridas:
            partes.append(
                f"- {item.get('nombre', item.get('id'))} ({item.get('presentacion', '')})"
                f": {formato_dinero(item['precio_unitario'])}"
            )
        burbujas.append("\n".join(partes))

    cruzada = datos_flujo.get("cruzada")
    if cruzada:
        burbujas.append(
            f"{titulos['cruzada']}: {cruzada.get('nombre', '')}\n"
            f"{texto('idea_cruzada', idioma)}"
        )

    return burbujas


# --- Conversión: WhatsApp y venta sugerida accionable ----------------------------


def sugerencias_accionables(datos_flujo: dict) -> list[dict]:
    """Sugerencias con botón "+ Agregar" tras confirmar la compra.

    Son los faltantes de la receta (``venta_sugerida``) o, si no hay
    receta, las especias populares ya calculadas por el flujo. Cada
    una trae id, nombre, presentación y precio unitario del catálogo.
    """
    crudas = datos_flujo.get("venta_sugerida") or datos_flujo.get("sugerencias_populares") or []
    return [
        {
            "id": item["id"],
            "nombre": item.get("nombre", item["id"]),
            "presentacion": item.get("presentacion", ""),
            "precio_unitario": item.get("precio_unitario"),
        }
        for item in crudas
    ]


def mensaje_agregado(nombre: str, total, idioma: str = "es") -> str:
    """Burbuja de la tienda al aceptar una venta sugerida con un clic."""
    _validar_idioma(idioma)
    return f"{texto('agregado_sugerencia', idioma)} {nombre}. Total: {formato_dinero(total)}"


def url_whatsapp_pedido(
    catalogo: Catalogo, carrito, idioma: str = "es", telefono: str = ""
) -> str:
    """Enlace ``wa.me`` con el resumen ya redactado del pedido.

    El texto (líneas, receta y total) lo arma la plantilla verificada
    de P03 desde ``confirmar_compra``: el enlace nunca lleva montos
    escritos a mano. Con ``telefono`` se abre directo a ese número
    (se conservan solo sus dígitos); sin teléfono, WhatsApp deja
    elegir el contacto. La pantalla solo lo muestra con el carrito
    con productos.
    """
    _validar_idioma(idioma)
    datos = confirmar_compra(catalogo, carrito, idioma)
    texto_envio = redactar_plantilla(datos, idioma)
    digitos = "".join(c for c in str(telefono or "") if c.isdigit())
    return f"https://wa.me/{digitos}?text={quote(texto_envio, safe='')}"


# --- Pizarra de precios ----------------------------------------------------------


def texto_mayoreo(producto: dict) -> str | None:
    """Formato "{cantidad_mayor} por $X.XX" del paquete, o None si no hay."""
    if producto.get("precio_mayor") is None or not producto.get("cantidad_mayor"):
        return None
    return f"{producto['cantidad_mayor']} por {formato_dinero(producto['precio_mayor'])}"


def fila_pizarra(producto: dict, emoji_categoria: str = "") -> dict:
    """Datos de una fila de la pizarra, listos para pintar.

    El emoji es el de la categoría del producto y viene del dato
    (frontend): en el código no hay iconos por producto inventados.
    """
    return {
        "id": producto["id"],
        "emoji": emoji_categoria or "",
        "nombre": producto.get("nombre", producto["id"]),
        "presentacion": producto.get("presentacion", ""),
        "precio_texto": formato_dinero(producto["precio_unitario"]),
        "mayoreo_texto": texto_mayoreo(producto),
    }


def productos_por_categoria(catalogo: Catalogo, busqueda: str = "") -> list[dict]:
    """Categorías en orden con sus productos, filtrados por la búsqueda.

    Sin búsqueda devuelve todo el catálogo agrupado (46 productos).
    Con búsqueda, exige que cada palabra esté en el nombre, la
    presentación o la categoría, sin tildes ni mayúsculas. Las
    categorías sin coincidencias se omiten.
    """
    tokens = normalizar(busqueda or "").split()
    grupos: list[dict] = []
    for categoria in catalogo.categorias:
        incluidos: list[dict] = []
        for producto_id in categoria.get("productos_ids", []):
            producto = catalogo.productos[producto_id]
            if tokens:
                texto_busqueda = normalizar(
                    f"{producto.get('nombre', '')} {producto.get('presentacion', '')}"
                    f" {categoria.get('nombre', '')}"
                )
                if not all(token in texto_busqueda for token in tokens):
                    continue
            incluidos.append(producto)
        if incluidos:
            grupos.append({"categoria": categoria, "productos": incluidos})
    return grupos


# --- Panel de rendimiento --------------------------------------------------------


def rendimiento_filas(rendimiento: dict | None, idioma: str = "es") -> list[tuple[str, str]]:
    """Filas (campo, valor) del panel de rendimiento, solo con valores reales.

    Lo que no existe se muestra como "no disponible", nunca con un
    número inventado. Sin rendimiento previo, todas las filas lo
    dicen así.
    """
    _validar_idioma(idioma)
    etiquetas_es = idioma == "es"
    etq = ETIQUETAS_RENDIMIENTO["es" if etiquetas_es else "en"]
    nd = etq["no_disponible"]
    datos = rendimiento or {}

    def valor(clave):
        crudo = datos.get(clave)
        return nd if crudo is None else str(crudo)

    latencia = datos.get("latencia_ms")
    latencia_texto = nd if latencia is None else f"{latencia} ms"
    pasos = datos.get("pasos") or []
    pasos_texto = (
        "\n".join(f"{paso['nombre']}: {paso['milisegundos']} ms" for paso in pasos)
        if pasos
        else nd
    )

    return [
        (etq["modelo"], valor("modelo")),
        (etq["latencia"], latencia_texto),
        (etq["tokens_seg"], valor("tokens_por_seg")),
        (etq["modo"], valor("modo")),
        (etq["pasos"], pasos_texto),
    ]


def contar_items(carrito) -> int:
    """Cantidad total de unidades en el carrito (para mostrar y para el botón)."""
    if isinstance(carrito, Carrito):
        return sum(carrito.items.values())
    if isinstance(carrito, dict):
        return sum(carrito.values())
    return 0
