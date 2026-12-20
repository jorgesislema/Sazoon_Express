"""Lógica pura de la pantalla (P04), sin Streamlit.

Convierte mensajes del cliente en respuestas de la tienda usando el
núcleo (P01 a P03), arma las burbujas de la confirmación de compra y
prepara los datos de la pizarra de precios y del panel de
rendimiento. Todo texto visible y todo monto salen de aquí o del
catálogo: la pantalla solo pinta.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.parse import quote

from sazon.carrito import Carrito, agregar, crear_carrito, items_de_carrito, precio_linea, quitar, resumen
from sazon.datos import (
    ERR_PRODUCTO,
    Catalogo,
    formato_dinero,
    mensaje_error_localizado,
    normalizar,
)
from sazon.flujo import TITULOS, burbujas_cierre_venta, confirmar_compra
from sazon.interprete import (
    MENSAJE_BIENVENIDA,
    MSG_NO_ENTIENDO_CANTIDAD,
    MSG_NO_PUEDO,
    NUMEROS_PALABRA,
    TRADUCCIONES_INGLES,
    armar_carrito,
    atender_mensaje,
    candidatos_desde_texto,
    clasificar_intencion,
    es_por_peso_o_volumen,
    extraer_pregunta_uso,
    extraer_retiro,
    formatear_aviso_similar,
    formatear_correcciones,
    interpretar_pedido,
    producto_desde_texto,
    redactar_plantilla,
    responder_plantilla,
)

# Textos fijos de la interfaz por idioma. Las claves son las mismas
# en ambos idiomas (hay una prueba que lo verifica).
TEXTOS = {
    "es": {
        "modo_oscuro": "Modo oscuro",
        "english": "English",
        "a_vender": "A VENDER",
        "a_vender_activo": "VENDIENDO…",
        "presiona_a_vender": "Pulsa A VENDER para empezar a comprar.",
        "canasta_titulo": "Tu canasta",
        "canasta_vacia": "Tu canasta está vacía.",
        "felices_fiestas": "¡Te deseo felices fiestas!",
        "confirmas_pedido": "¿Confirmas tu pedido? Di «sí» para confirmar o sigue agregando productos.",
        "sigue_agregando": "Perfecto, sigue agregando lo que necesites.",
        "pregunta_cantidad": "¿Cuánto vas a querer de {nombre}?",
        "algo_mas": "¿Algo más?",
        "retirado": "Listo, retiré {nombre} de tu canasta.",
        "no_en_canasta": "No tienes {nombre} en tu canasta.",
        "no_agrego": "Perfecto, no lo agrego. ¿Algo más necesitas?",
        "ya_confirmada": "Tu compra ya está confirmada por {total}. Nuestro repartidor va en camino.",
        "quedan": "Listo, quedan {n} de {nombre}. Total: {total}",
        "confirma_lista": "¿Confirmo la compra?",
        "escribe": "Escribe tu pedido",
        "ejemplo_ph": "Ej.: 1 lb de arroz, comino y achiote",
        "enviar": "Enviar",
        "confirmar": "Confirmar compra",
        "buscar": "Buscar en la pizarra",
        "agregar": "+ Agregar",
        "agregado_boton": "✓ Agregado",
        "agregar_ayuda": "Agrega este producto a la canasta",
        "vaciar_ayuda": "Limpiar la canasta por completo",
        "ofertas_titulo": "OFERTAS DEL DÍA",
        "ofertas_subtitulo": "SaborAndino · Ecuador",
        "en_linea": "En línea · Ecuador",
        "agregado_sugerencia": "Agregado:",
        "rendimiento": "Rendimiento",
        "sin_datos_rendimiento": "Aún no hay datos de rendimiento.",
        "agregado": "Claro, te lo agrego:",
        "no_encontrado": "Y no encontré:",
        "escribe_algo": "Escribe qué necesitas y te lo armo.",
        "productos_en_carrito": "productos en la canasta",
        "vaciar": "Limpiar carro",
        "idea_cruzada": "Una idea para acompañar, sin apuro.",
        "porciones_minutos": "porciones",
        "minutos": "min",
        "pizarra_titulo": "Pizarra de precios",
        "aviso": "Precios de referencia de demostración.",
    },
    "en": {
        "modo_oscuro": "Dark mode",
        "english": "English",
        "a_vender": "START SELLING",
        "a_vender_activo": "SELLING…",
        "presiona_a_vender": "Press START SELLING to begin your order.",
        "canasta_titulo": "Your basket",
        "canasta_vacia": "Your basket is empty.",
        "felices_fiestas": "I wish you happy holidays!",
        "confirmas_pedido": "Do you confirm your order? Say \"yes\" to confirm or keep adding items.",
        "sigue_agregando": "Great, keep adding whatever you need.",
        "pregunta_cantidad": "How many {nombre} would you like?",
        "algo_mas": "Anything else?",
        "retirado": "Done, I removed {nombre} from your basket.",
        "no_en_canasta": "You don't have {nombre} in your basket.",
        "no_agrego": "No problem, I won't add it. Anything else you need?",
        "ya_confirmada": "Your purchase is already confirmed for {total}. Our delivery rider is on the way.",
        "quedan": "Done, {n} x {nombre}. Total: {total}",
        "confirma_lista": "Shall I confirm the purchase?",
        "escribe": "Type your order",
        "ejemplo_ph": "E.g.: 1 lb of rice, cumin and achiote",
        "enviar": "Send",
        "confirmar": "Confirm purchase",
        "buscar": "Search the price board",
        "agregar": "+ Add",
        "agregado_boton": "✓ Added",
        "agregar_ayuda": "Add this product to the basket",
        "vaciar_ayuda": "Clear the whole basket",
        "ofertas_titulo": "DEALS OF THE DAY",
        "ofertas_subtitulo": "SaborAndino · Ecuador",
        "en_linea": "Online · Ecuador",
        "agregado_sugerencia": "Added:",
        "rendimiento": "Performance",
        "sin_datos_rendimiento": "No performance data yet.",
        "agregado": "Sure, adding it:",
        "no_encontrado": "And I couldn't find:",
        "escribe_algo": "Tell me what you need and I'll put it together.",
        "productos_en_carrito": "items in the basket",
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


def estado_inicial_conversacion(
    catalogo: Catalogo, idioma: str = "es", vendedor_activo: bool = False
) -> dict:
    """Estado limpio: canasta vacía, sin sugerencias y, si ``vendedor_activo``, bienvenida.

    El bot no trabaja hasta pulsar **A VENDER**: con ``vendedor_activo``
    False la conversación nace vacía (solo el aviso de empezar) y al
    pulsarlo aparece la bienvenida. Lo usan el arranque, el botón
    A VENDER y "Limpiar carro" (que vuelve al estado sin empezar).
    """
    _validar_idioma(idioma)
    mensajes = (
        [{"rol": "tienda", "texto": MENSAJE_BIENVENIDA[idioma], "clave": "bienvenida"}]
        if vendedor_activo
        else []
    )
    return {
        "carrito": crear_carrito(catalogo),
        "mensajes": mensajes,
        "sugerencias": [],
        "rendimiento": None,
        "vendedor_activo": bool(vendedor_activo),
        "esperando_confirmacion": False,
        "producto_pendiente": None,
    }


def empezar_venta(catalogo: Catalogo, idioma: str = "es") -> dict:
    """Estado al pulsar A VENDER: bot despierto, bienvenida visible, canasta vacía."""
    return estado_inicial_conversacion(catalogo, idioma, vendedor_activo=True)


def mensajes_para_pintar(mensajes: list[dict], idioma: str) -> list[dict]:
    """Mensajes listos para pintar: la bienvenida siempre en el idioma actual.

    La burbuja inicial se guarda con clave ``bienvenida``; al cambiar
    el interruptor ES/EN se vuelve a pintar en el idioma nuevo en vez
    de quedarse en el del arranque (el resto del historial no cambia).
    """
    _validar_idioma(idioma)
    return [
        {
            "rol": mensaje["rol"],
            "texto": (
                MENSAJE_BIENVENIDA[idioma]
                if mensaje.get("clave") == "bienvenida"
                else mensaje["texto"]
            ),
        }
        for mensaje in mensajes
    ]


# --- Pedir la cuenta y confirmar (flujo «eso es todo» → receta) ----------------
#
# Cuando el cliente pide la cuenta, el bot repite la canasta con el
# precio total y pide confirmación; solo un «sí» posterior (con
# ``esperando_confirmacion``) dispara la receta de regalo. Las frases
# se comparan normalizadas (sin tildes ni mayúsculas).

_FRASES_CUENTA = (
    "eso es todo",
    "es todo",
    "cuanto es el total",
    "cuanto seria el total",
    "cual es el total",
    "la cuenta",
    "quiero pagar",
    "voy a pagar",
    "pagar la cuenta",
    "thats all",
    "that s all",
    "that is all",
    "how much is it",
    "how much is everything",
    "how much is that",
    "the bill",
    "bill please",
    "check please",
)

_CUENTA_EXACTAS = {
    "cuanto es",
    "cuanto es todo",
    "cuanto seria",
    "cuanto seria todo",
    "how much",
    "how much is it",
    "how much is everything",
    "how much is that",
    "ya",
    "listo",
    "done",
}

_FRASES_CONFIRMACION = (
    "si confirmo",
    "confirmo",
    "confirmar",
    "si acepto",
    "acepto",
    "es correcto",
    "de acuerdo",
    "yes confirm",
    "i confirm",
    "confirmed",
)

_CONFIRMACIONES_EXACTAS = {
    "si",
    "confirmo",
    "confirmar",
    "acepto",
    "aceptar",
    "correcto",
    "dale",
    "ok",
    "okay",
    "yes",
    "confirm",
    "confirmed",
}

_NEGACIONES_EXACTAS = {
    "no",
    "no gracias",
    "todavia no",
    "no todavia",
    "seguir agregando",
    "sigue agregando",
    "keep adding",
}


def es_solicitud_cuenta(texto_mensaje: str) -> bool:
    """True si el cliente pide la cuenta («eso es todo», «cuánto es», «la cuenta»…).

    «¿Cuánto cuesta el comino?» no cuenta: «cuanto es» solo vale como
    frase completa o con «el total», para no robar las preguntas de
    precio de un producto.
    """
    normalizado = normalizar(texto_mensaje or "")
    if not normalizado:
        return False
    if normalizado in _CUENTA_EXACTAS:
        return True
    return any(frase in normalizado for frase in _FRASES_CUENTA)


def es_confirmacion(texto_mensaje: str) -> bool:
    """True si el texto es un «sí» claro de confirmación de la compra."""
    normalizado = normalizar(texto_mensaje or "")
    if not normalizado:
        return False
    if normalizado in _CONFIRMACIONES_EXACTAS:
        return True
    return any(frase in normalizado for frase in _FRASES_CONFIRMACION)


def es_negacion(texto_mensaje: str) -> bool:
    """True si el texto rechaza la confirmación y quiere seguir agregando."""
    return normalizar(texto_mensaje or "") in _NEGACIONES_EXACTAS


def lineas_canasta(catalogo: Catalogo, carrito) -> tuple[list[str], object]:
    """Líneas visibles de la canasta y su total, siempre desde ``resumen``."""
    detalle = resumen(catalogo, carrito)
    lineas = [
        f"- {linea['cantidad']} x {linea['nombre']} ({linea.get('presentacion', '')})"
        f": {formato_dinero(linea['subtotal'])}"
        for linea in detalle["lineas"]
    ]
    return lineas, detalle["total"]


def texto_canasta(catalogo: Catalogo, carrito, idioma: str = "es") -> str:
    """Texto de la canasta: título, líneas con subtotal y total (o vacía)."""
    _validar_idioma(idioma)
    lineas, total = lineas_canasta(catalogo, carrito)
    if not lineas:
        return texto("canasta_vacia", idioma)
    return "\n".join(
        [f"{texto('canasta_titulo', idioma)}:", *lineas, f"Total: {formato_dinero(total)}"]
    )


def mensaje_cuenta(catalogo: Catalogo, carrito, idioma: str = "es") -> str:
    """Lista repetida con el precio total y la pregunta de confirmación."""
    _validar_idioma(idioma)
    detalle = resumen(catalogo, carrito)
    partes = [f"{TITULOS[idioma]['resumen']}:"]
    for linea in detalle["lineas"]:
        partes.append(
            f"- {linea['cantidad']} x {linea['nombre']} ({linea.get('presentacion', '')})"
            f": {formato_dinero(linea['subtotal'])}"
        )
    partes.append(f"Total: {formato_dinero(detalle['total'])}")
    partes.append(texto("confirmas_pedido", idioma))
    return "\n".join(partes)


@dataclass
class ResultadoMensaje:
    """Salida pura de procesar un mensaje del cliente."""

    tipo: str  # "respuesta", "pedido", "cuenta" o "confirmada"
    respuesta_tienda: str
    carrito: object = None
    items_agregados: list[dict] = field(default_factory=list)
    no_entendidos: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    modo: str = "plantilla"
    metricas: dict | None = None
    avisos_similares: list[dict] = field(default_factory=list)
    correcciones_ortograficas: list[dict] = field(default_factory=list)
    burbujas: list[str] = field(default_factory=list)
    esperando_confirmacion: bool = False
    datos_confirmacion: dict | None = None
    # Producto que el bot ofreció tras responder una pregunta de uso:
    # el siguiente mensaje del cliente puede aceptar con su cantidad.
    sugerencia_pendiente_id: str | None = None
    # Aviso de similar pendiente («Elegí la fresca… ¿prefieres la otra?»):
    # si el cliente la rechaza se retira la elegida y se ofrece la otra.
    aviso_pendiente: dict | None = None


# Variantes cortas por turno (sin azar): saludos, gracias y acuses de pedido.
_SALUDOS_VAR = {
    "es": [
        "¡Hola! Soy Sazón Express. ¿Qué vas a querer hoy?",
        "¡Hola! ¿Qué te llevo hoy?",
        "¡Buenas! Dime qué necesitas.",
    ],
    "en": [
        "Hi! I'm Sazón Express. What would you like today?",
        "Hi! What can I get you today?",
        "Hello! Tell me what you need.",
    ],
}
_GRACIAS_VAR = {
    "es": ["De nada.", "Con gusto.", "Para servirle."],
    "en": ["You're welcome.", "My pleasure.", "Glad to help."],
}
_ACUSES_VAR = {
    "es": ["Claro, te lo agrego:", "Listo, agrego:", "Perfecto, sumo:"],
    "en": ["Sure, adding it:", "Done, adding:", "Perfect, adding:"],
}
_GRACIAS_EXACTAS = {
    "gracias",
    "muchas gracias",
    "gracias por todo",
    "thank you",
    "thanks",
    "thank you so much",
    "thanks so much",
    "thx",
}
_CONSULTA_CANASTA = {
    "cuanto llevo",
    "que llevo",
    "cuanto va",
    "cuanto he llevado",
    "cuanto tengo",
    "how much so far",
    "what did i order",
    "how much have i got",
}
_CANTIDAD_PALABRAS = (
    "cero|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
    "zero|one|two|three|four|five|six|seven|eight|nine|ten"
)


def _es_consulta_canasta(mensaje: str) -> bool:
    """«Cuánto llevo» y equivalentes: mostrar la canasta sin agregar nada."""
    normalizado = normalizar(mensaje or "")
    return normalizado in _CONSULTA_CANASTA or any(
        normalizado.startswith(frase + " ") for frase in _CONSULTA_CANASTA
    )


def _extraer_cambio_cantidad(mensaje, catalogo, carrito, pendiente_id, ultimo_id):
    """«Cambia a 3», «no, eran 2», «change to 3»: (cantidad, producto objetivo)."""
    normalizado = normalizar(mensaje or "")
    coincidencia = re.search(
        rf"\b(?:cambia(?:lo|la|le)?|change(?:\s+it)?|ponlo|hazlo|dejalo|set)\s+"
        rf"(?:a|en|to)?\s*(\d+|{_CANTIDAD_PALABRAS})\b",
        normalizado,
    )
    if not coincidencia and ("no" in normalizado.split() or normalizado.startswith("eran")):
        coincidencia = re.search(rf"\beran\s+(\d+|{_CANTIDAD_PALABRAS})\b", normalizado)
    if not coincidencia:
        return None, None
    token = coincidencia.group(1)
    cantidad = int(token) if token.isdigit() else NUMEROS_PALABRA[token]
    try:
        actuales = items_de_carrito(carrito)
    except TypeError:
        actuales = {}
    mencionado = producto_desde_texto(catalogo, mensaje)
    objetivo = None
    if mencionado and (mencionado["id"] in actuales or mencionado["id"] == pendiente_id):
        objetivo = mencionado["id"]
    elif pendiente_id:
        objetivo = pendiente_id
    elif ultimo_id:
        objetivo = ultimo_id
    elif actuales:
        objetivo = next(reversed(actuales))
    return (cantidad, objetivo) if objetivo else (None, None)


def _respuesta_cambia_cantidad(catalogo, carrito, idioma, cantidad_nueva, objetivo_id):
    """Fija la cantidad del producto objetivo (o lo suma si era la oferta)."""
    producto = catalogo.productos[objetivo_id]
    try:
        actuales = items_de_carrito(carrito)
    except TypeError:
        actuales = {}
    if objetivo_id not in actuales:
        return _respuesta_acepta_pendiente(catalogo, carrito, idioma, objetivo_id, cantidad_nueva)
    restantes = dict(actuales)
    if cantidad_nueva <= 0:
        del restantes[objetivo_id]
    else:
        restantes[objetivo_id] = cantidad_nueva
    nuevo = (
        restantes
        if isinstance(carrito, dict) and not set(carrito) <= {"items", "catalogo"}
        else Carrito(catalogo=catalogo, items=restantes)
    )
    respuesta = texto("quedan", idioma).format(
        n=cantidad_nueva,
        nombre=producto.get("nombre", objetivo_id),
        total=formato_dinero(resumen(catalogo, nuevo)["total"]),
    )
    return ResultadoMensaje(
        tipo="respuesta", respuesta_tienda=respuesta, carrito=nuevo, modo="plantilla"
    )


def _producto_elided(catalogo, mensaje):
    """Producto de una frase elíptica («y el comino?», «and the cumin?»)."""
    tokens = [
        TRADUCCIONES_INGLES.get(t, t)
        for t in normalizar(mensaje or "").split()
        if t not in {"y", "el", "la", "los", "las", "and", "the", "a", "an"}
    ]
    if not tokens or len(tokens) > 4:
        return None
    producto = producto_desde_texto(catalogo, " ".join(tokens))
    if producto is None:
        return None
    if set(tokens) <= set(normalizar(producto.get("nombre", "")).split()):
        return producto
    return None


def es_rechazo_oferta(mensaje: str) -> bool:
    """True si el cliente rechaza lo ofrecido («no, no me des eso», «ese no»).

    Nunca debe terminar agregando un producto cualquiera: sin oferta
    pendiente se responde que no se agrega nada; con aviso de similar
    pendiente se retira el rechazado y se ofrece el otro.
    """
    normalizado = normalizar(mensaje or "")
    return bool(
        re.search(r"\bno\s+(?:no\s+)?me\s+(?:des|de|d)\s+(?:eso|ese|esta|este|esto)\b", normalizado)
        or re.search(r"\bno\s+quiero\s+(?:eso|ese|esta|este|esto)\b", normalizado)
        or re.search(r"\b(?:ese|eso)\s+no\b", normalizado)
        or re.search(r"\bmejor\s+no\b", normalizado)
    )


def _cantidad_en_mensaje(mensaje: str):
    """Primera cantidad (dígito, palabra o medio) del mensaje, o ``None``."""
    for token in normalizar(mensaje or "").split():
        if token.isdigit():
            return int(token)
        if re.fullmatch(r"\d+(?:\.\d+)?", token):
            return float(token)
        if token in ("medio", "media", "half"):
            return 0.5
        if token in NUMEROS_PALABRA:
            return NUMEROS_PALABRA[token]
    return None


def formatear_pregunta_cantidad(pregunta: dict, catalogo: Catalogo, idioma: str = "es") -> str:
    """Pregunta única por una unidad dudosa (P18 Arreglo 6), localizada."""
    producto = catalogo.productos.get(pregunta.get("producto_id") or "", {})
    nombre = producto.get("nombre", pregunta.get("producto_id", ""))
    if idioma == "en":
        return f"How much {nombre} in total did you want?"
    return f"¿Cuánto de {nombre} pedías en total?"


def _respuesta_retiro(catalogo, carrito, idioma, cantidad_quitar, texto_producto, ultimo_producto_id=None):
    """Retira lo pedido («quita el aceite») y repite la canasta resultante.

    «Quita eso» (pronombre) retira el último producto agregado o el
    último nombrado; sin nada en la canasta, muestra la canasta vacía.
    """
    try:
        actuales = items_de_carrito(carrito)
    except TypeError:
        actuales = {}
    if normalizar(texto_producto) in {"eso", "ese", "esta", "este", "esto", "that", "this", "it"}:
        objetivo = (
            ultimo_producto_id
            if ultimo_producto_id in actuales
            else (next(reversed(actuales)) if actuales else None)
        )
        if objetivo is None:
            return ResultadoMensaje(
                tipo="respuesta",
                respuesta_tienda=texto_canasta(catalogo, carrito, idioma),
                carrito=carrito,
                modo="plantilla",
            )
        candidatos = [catalogo.productos[objetivo]]
    else:
        candidatos = candidatos_desde_texto(catalogo, texto_producto)
    elegido = next((c for c in candidatos if c["id"] in actuales), None)
    if elegido is None:
        if candidatos:
            respuesta = texto("no_en_canasta", idioma).format(
                nombre=candidatos[0].get("nombre", candidatos[0]["id"])
            )
        else:
            respuesta = mensaje_error_localizado(ERR_PRODUCTO, idioma)
        return ResultadoMensaje(
            tipo="respuesta", respuesta_tienda=respuesta, carrito=carrito, modo="plantilla"
        )
    restantes = dict(actuales)
    if cantidad_quitar is None or actuales[elegido["id"]] - cantidad_quitar <= 0:
        del restantes[elegido["id"]]
    else:
        restantes[elegido["id"]] = actuales[elegido["id"]] - cantidad_quitar
    if isinstance(carrito, dict) and not set(carrito) <= {"items", "catalogo"}:
        nuevo = restantes
    else:
        nuevo = Carrito(catalogo=catalogo, items=restantes)
    respuesta = "\n".join(
        [
            texto("retirado", idioma).format(nombre=elegido.get("nombre", elegido["id"])),
            texto_canasta(catalogo, nuevo, idioma),
        ]
    )
    return ResultadoMensaje(
        tipo="retira", respuesta_tienda=respuesta, carrito=nuevo, modo="plantilla"
    )


def _respuesta_acepta_pendiente(catalogo, carrito, idioma, producto_id, cantidad):
    """Suma lo ofrecido tras la descripción, ya aceptado por el cliente."""
    producto = catalogo.productos[producto_id]
    try:
        nuevo = agregar(carrito, producto_id, cantidad, catalogo=catalogo)
    except ValueError as error_contrato:
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=mensaje_error_localizado(str(error_contrato), idioma),
            carrito=carrito,
            errores=[str(error_contrato)],
        )
    respuesta = (
        mensaje_agregado_al_carrito(
            catalogo, nuevo, producto.get("nombre", producto_id), idioma, producto_id
        )
        + f"\n{texto('algo_mas', idioma)}"
    )
    return ResultadoMensaje(
        tipo="pedido",
        respuesta_tienda=respuesta,
        carrito=nuevo,
        items_agregados=[{"producto_id": producto_id, "cantidad": cantidad}],
        modo="reglas",
    )


def es_lista(mensaje: str) -> bool:
    """¿El mensaje trae una lista de compras pegada (P16 Parte C)?

    Tres o más líneas, o tres o más partes por comas sin «y»/«and»
    (así «1 lb de arroz, comino y achiote» sigue siendo pedido normal).
    """
    lineas = [l for l in str(mensaje or "").splitlines() if l.strip()]
    if len(lineas) >= 2:
        return True
    partes = [p for p in str(mensaje or "").split(",") if p.strip()]
    return len(partes) >= 3 and not re.search(
        r"\b(?:y|and)\b", normalizar(mensaje or "")
    )


_es_lista = es_lista


def procesar_lista(
    mensaje: str,
    catalogo: Catalogo,
    carrito,
    idioma: str = "es",
    plazo_modelo_segundos: float = 12.0,
    usuario_modelo: str | None = None,
    **kwargs_modelo,
) -> ResultadoMensaje:
    """Lista pegada de una vez, con respuesta en orden fijo (P16 Parte C).

    Línea por línea con reglas primero (plazo 0); solo lo no resuelto va
    junto a **una** llamada al modelo (si hay presupuesto y plazo), y aun
    así el programa valida ids, suma cantidades y calcula el total.
    Límite: 25 líneas y aviso si el mensaje pasa de 800 caracteres.
    """
    _validar_idioma(idioma)
    es_en = idioma == "en"
    crudas = str(mensaje or "").splitlines()
    aviso_largo = None
    if len(crudas) > 25 or len(str(mensaje or "")) > 800:
        aviso_largo = (
            "Your list was long: I processed the first 25 lines."
            if es_en
            else "Tu lista era larga: procesé las primeras 25 líneas."
        )
    lineas: list[str] = []
    for cruda in crudas[:25]:
        limpia = re.sub(r"^\s*(?:[-*•]\s*|\d+\s*[.)]\s*)", "", cruda).strip()
        if limpia:
            lineas.append(limpia)

    registros: list[dict] = []
    for linea in lineas:
        if clasificar_intencion(linea) == "manipulacion":
            registros.append({"texto": linea, "manipulacion": True, "items": [], "avisos": []})
            continue
        orden_uso, prod_uso = extraer_pregunta_uso(linea)
        orden_limpia = orden_uso.strip().strip("¿?¡!,. ")
        if prod_uso is None and clasificar_intencion(linea) == "pregunta":
            # Pregunta dentro de la lista: se responde en dudas, no agrega.
            respuesta_pregunta = responder_plantilla(linea, catalogo, idioma) or texto(
                "escribe_algo", idioma
            )
            registros.append(
                {"texto": linea, "pregunta_uso": respuesta_pregunta, "items": [], "avisos": []}
            )
            continue
        if prod_uso and not normalizar(orden_limpia):
            respuesta_uso = responder_plantilla(
                f"¿Para qué sirve {prod_uso}?", catalogo, idioma
            ) or texto("escribe_algo", idioma)
            registros.append(
                {"texto": linea, "pregunta_uso": respuesta_uso, "items": [], "avisos": []}
            )
            continue
        texto_linea = orden_limpia if prod_uso else linea
        analisis = interpretar_pedido(texto_linea, catalogo, plazo_segundos=0)
        tokens_linea = normalizar(texto_linea).split()
        cantidad_explicita = any(
            t.isdigit() or t in NUMEROS_PALABRA for t in tokens_linea
        )
        registros.append(
            {
                "texto": linea,
                "items": list(analisis["items"]),
                "no_entendidos": list(analisis["no_entendidos"]),
                "avisos": list(analisis.get("avisos_similares", [])),
                "cantidad_explicita": cantidad_explicita,
                "pregunta_uso": None,
                "preguntas": list(analisis.get("preguntas", [])),
                "conversiones": list(analisis.get("conversiones", [])),
            }
        )

    # Una sola llamada para todo lo no resuelto por reglas, si hay plazo.
    fragmentos = []
    for reg in registros:
        fragmentos.extend(reg.get("no_entendidos") or [])
        if not reg.get("items") and not reg.get("manipulacion") and reg.get("pregunta_uso") is None:
            if reg["texto"] not in fragmentos:
                fragmentos.append(reg["texto"])
    llamada_realizada = False
    metricas_modelo = None
    modo_lista = "reglas"
    if fragmentos and plazo_modelo_segundos and plazo_modelo_segundos > 0:
        res_modelo = interpretar_pedido(
            ", ".join(fragmentos),
            catalogo,
            plazo_segundos=plazo_modelo_segundos,
            usuario_modelo=usuario_modelo,
            **kwargs_modelo,
        )
        llamada_realizada = bool(res_modelo.get("metricas")) or res_modelo.get("modo") == "modelo"
        metricas_modelo = res_modelo.get("metricas")
        if res_modelo.get("modo") == "modelo":
            modo_lista = "modelo"
            for item in res_modelo["items"]:
                # Asignar al primer registro cuyo texto lo nombre como candidato
                # o cuyo fragmento no entendido sea el del modelo.
                destino = None
                for reg in registros:
                    if reg.get("manipulacion") or reg.get("pregunta_uso") is not None:
                        continue
                    if item["producto_id"] in {
                        c["id"] for c in candidatos_desde_texto(catalogo, reg["texto"])
                    }:
                        destino = reg
                        break
                if destino is None:
                    for reg in registros:
                        if reg.get("no_entendidos") and not reg.get("manipulacion"):
                            destino = reg
                            break
                if destino is not None:
                    destino["items"].append(item)
                    destino["no_entendidos"] = []
        elif res_modelo.get("modo") == "limite":
            modo_lista = "limite"

    # Aplicar al carrito y armar las secciones en el orden fijo.
    carrito_nuevo = carrito
    seccion_tenemos: list[str] = []
    seccion_no: list[str] = []
    seccion_dudas: list[str] = []
    total_lista = None
    items_agregados: list[dict] = []
    if aviso_largo:
        seccion_dudas.append(aviso_largo)
    for reg in registros:
        if reg.get("manipulacion"):
            seccion_dudas.append(f"- {MSG_NO_PUEDO[idioma]}")
            continue
        if reg.get("pregunta_uso") is not None:
            seccion_dudas.append(
                f"- «{reg['texto']}»: {reg['pregunta_uso']}".replace("\n", " ")
            )
            continue
        for aviso in reg.get("avisos") or []:
            # Una sola pregunta en la lista (la de confirmación): el aviso
            # similar queda como afirmación, sin su «¿Prefieres ese?».
            linea_aviso = (
                formatear_aviso_similar(aviso, idioma)
                .replace(" ¿Prefieres ese?", "")
                .replace(" Prefer that one?", "")
            )
            seccion_dudas.append(f"- {linea_aviso}")
        for conversion in reg.get("conversiones") or []:
            seccion_dudas.append(f"- {conversion}")
        for pregunta in reg.get("preguntas") or []:
            seccion_dudas.append(
                f"- {formatear_pregunta_cantidad(pregunta, catalogo, idioma)}"
            )
        if reg["items"] and reg["no_entendidos"]:
            # Línea parcial: lo resuelto va a «tenemos»; el fragmento sigue abajo.
            pass
        agregados_linea = []
        for item in reg["items"]:
            producto = catalogo.productos[item["producto_id"]]
            cantidad = int(item["cantidad"])
            try:
                carrito_nuevo = agregar(carrito_nuevo, item["producto_id"], cantidad, catalogo=catalogo)
            except ValueError as error_contrato:
                seccion_dudas.append(
                    f"{reg['texto']}: {mensaje_error_localizado(str(error_contrato), idioma)}"
                )
                continue
            detalle = precio_linea(producto, cantidad)
            nota_mayoreo = ""
            if detalle["paquetes"] > 0:
                nota_mayoreo = (
                    f" (mayoreo: {detalle['paquetes']} x {producto.get('cantidad_mayor')}"
                    f" por {formato_dinero(producto['precio_mayor'])})"
                    if es_en
                    else f" (mayoreo: {detalle['paquetes']} x {producto.get('cantidad_mayor')}"
                    f" por {formato_dinero(producto['precio_mayor'])})"
                )
            seccion_tenemos.append(
                f"- {producto.get('nombre', item['producto_id'])}"
                f" ({producto.get('presentacion', '')}) x{cantidad}:"
                f" {formato_dinero(producto['precio_unitario'])} ="
                f" {formato_dinero(detalle['subtotal'])}{nota_mayoreo}"
            )
            agregados_linea.append(item)
            items_agregados.append(item)
            total_lista = (total_lista or 0)  # se suma abajo con Decimal vía resumen parcial
        if reg["items"] and not reg.get("cantidad_explicita"):
            seccion_dudas.append(
                f"- «{reg['texto']}»: "
                + ("I assumed quantity 1." if es_en else "asumí cantidad 1.")
            )
        sin_resolver = reg.get("no_entendidos") or []
        if not reg["items"] and not reg.get("preguntas"):
            sin_resolver = [reg["texto"]]
        for frag in sin_resolver:
            if not llamada_realizada and plazo_modelo_segundos and plazo_modelo_segundos > 0:
                linea_no = (
                    f"- {frag}: no entendí (escríbelo de otro modo)"
                    if es_en
                    else f"- {frag}: no entendí (escríbelo de otro modo)"
                )
            else:
                linea_no = f"- {frag}: " + (
                    "not available" if es_en else "no lo tenemos"
                )
            candidatos_sugeridos = candidatos_desde_texto(catalogo, frag)
            if candidatos_sugeridos:
                sug = candidatos_sugeridos[0]
                tokens_frag = {
                    TRADUCCIONES_INGLES.get(t, t) for t in normalizar(frag).split()
                }
                principal = next(
                    (t for t in normalizar(sug.get("nombre", "")).split() if len(t) >= 3),
                    "",
                )
                if principal in tokens_frag:
                    linea_no += (
                        f" ({'maybe' if es_en else 'tal vez'}:"
                        f" {sug.get('nombre', sug['id'])}"
                        f" ({sug.get('presentacion', '')}):"
                        f" {formato_dinero(sug['precio_unitario'])})"
                    )
            seccion_no.append(linea_no)

    # Total de la lista: suma de subtotales por línea (mayoreo por línea).
    total_lista = sum(
        (
            precio_linea(
                catalogo.productos[item["producto_id"]], int(item["cantidad"])
            )["subtotal"]
            for item in items_agregados
        ),
        start=Decimal("0.00"),
    )

    nada = "- none" if es_en else "- nada"
    partes = [
        "What we have:" if es_en else "Lo que tenemos:",
        *(seccion_tenemos or [nada]),
        "What we don't have:" if es_en else "Lo que NO tenemos:",
        *(seccion_no or [nada]),
        "Resolved doubts:" if es_en else "Dudas resueltas:",
        *(seccion_dudas or [nada]),
        f"TOTAL: {formato_dinero(total_lista)}",
        texto("confirma_lista", idioma),
    ]
    return ResultadoMensaje(
        tipo="lista",
        respuesta_tienda="\n".join(partes),
        carrito=carrito_nuevo,
        items_agregados=items_agregados,
        modo=modo_lista,
        metricas=metricas_modelo,
    )


def procesar_texto(
    mensaje: str,
    catalogo: Catalogo,
    carrito,
    idioma: str = "es",
    esperando_confirmacion: bool = False,
    producto_pendiente_id: str | None = None,
    aviso_pendiente: dict | None = None,
    n_turno: int = 0,
    ultimo_producto_id: str | None = None,
    usuario_modelo: str | None = None,
    **kwargs_interpretar,
) -> ResultadoMensaje:
    """Procesa un mensaje y devuelve la respuesta de la tienda y el carrito nuevo.

    Con plantilla, el carrito no cambia. Con pedido, los ítems se
    agregan con las reglas de P01 (``armar_carrito``): lo que no se
    pudo agregar se reporta con el mensaje claro de P01 y no entra
    en silencio. La respuesta muestra solo montos de ``resumen``.

    Pedir la cuenta («eso es todo», «cuánto es», «la cuenta») repite
    la lista con el total y deja ``esperando_confirmacion`` en True;
    el «sí» siguiente (solo con ese estado) entrega resumen, receta
    y el deseo de felices fiestas en ``burbujas``.

    Como un vendedor: si el cliente pide retirar algo («quita el
    aceite») se retira de la canasta; si preguntó para qué sirve un
    producto, la descripción se acompaña de «¿cuánto vas a querer?»
    y el mensaje siguiente (cantidad o «sí») lo suma, con
    ``sugerencia_pendiente_id`` llevando el ofrecido entre mensajes.
    """
    _validar_idioma(idioma)

    if es_solicitud_cuenta(mensaje):
        if contar_items(carrito) > 0:
            return ResultadoMensaje(
                tipo="cuenta",
                respuesta_tienda=mensaje_cuenta(catalogo, carrito, idioma),
                carrito=carrito,
                modo="plantilla",
                esperando_confirmacion=True,
            )
        return ResultadoMensaje(
            tipo="cuenta",
            respuesta_tienda=(
                f"{texto_canasta(catalogo, carrito, idioma)}\n"
                f"{texto('escribe_algo', idioma)}"
            ),
            carrito=carrito,
            modo="plantilla",
        )

    if esperando_confirmacion and contar_items(carrito) > 0 and es_confirmacion(mensaje):
        datos = confirmar_compra(catalogo, carrito, idioma)
        burbujas = burbujas_confirmacion(datos, idioma)
        return ResultadoMensaje(
            tipo="confirmada",
            respuesta_tienda="\n\n".join(burbujas),
            carrito=carrito,
            modo="plantilla",
            burbujas=burbujas,
            datos_confirmacion=datos,
        )

    if esperando_confirmacion and es_negacion(mensaje):
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=texto("sigue_agregando", idioma),
            carrito=carrito,
            modo="plantilla",
        )

    # Lista pegada de una vez (P16 Parte C): formato fijo en un mensaje.
    if _es_lista(mensaje):
        kwargs_lista = {
            k: kwargs_interpretar[k]
            for k in ("llamador", "config", "transporte")
            if k in kwargs_interpretar
        }
        return procesar_lista(
            mensaje,
            catalogo,
            carrito,
            idioma,
            plazo_modelo_segundos=kwargs_interpretar.get("plazo_segundos", 12.0),
            usuario_modelo=usuario_modelo,
            **kwargs_lista,
        )

    # Aviso de similar pendiente: «¿Prefieres ese?» — si lo rechaza se
    # retira el elegido y se ofrece el otro; si acepta el otro, se cambia.
    if aviso_pendiente and aviso_pendiente.get("elegido_id") in catalogo.productos:
        elegido_id = aviso_pendiente["elegido_id"]
        otro_id = aviso_pendiente.get("otro_id")
        elegida = catalogo.productos[elegido_id]
        otro = catalogo.productos.get(otro_id) if otro_id else None
        nom_elegido = elegida.get("nombre", elegido_id)
        if es_rechazo_oferta(mensaje) or es_negacion(mensaje):
            actuales = items_de_carrito(carrito) if contar_items(carrito) else {}
            restantes = dict(actuales)
            restantes.pop(elegido_id, None)
            nuevo = (
                restantes
                if isinstance(carrito, dict) and not set(carrito) <= {"items", "catalogo"}
                else Carrito(catalogo=catalogo, items=restantes)
            )
            respuesta = texto("retirado", idioma).format(nombre=nom_elegido)
            pendiente_nuevo = None
            if otro is not None:
                respuesta += "\n" + texto("pregunta_cantidad", idioma).format(
                    nombre=otro.get("nombre", otro_id)
                )
                pendiente_nuevo = otro_id
            return ResultadoMensaje(
                tipo="respuesta",
                respuesta_tienda=respuesta,
                carrito=nuevo,
                modo="plantilla",
                sugerencia_pendiente_id=pendiente_nuevo,
            )
        otro_mencionado = producto_desde_texto(catalogo, mensaje)
        acepta_otro = (
            es_confirmacion(mensaje)
            or "el otro" in normalizar(mensaje)
            or "prefiero" in normalizar(mensaje)
            or (otro is not None and otro_mencionado is not None and otro_mencionado["id"] == otro_id)
        )
        if acepta_otro and otro is not None:
            actuales = items_de_carrito(carrito) if contar_items(carrito) else {}
            restantes = dict(actuales)
            restantes.pop(elegido_id, None)
            base = (
                restantes
                if isinstance(carrito, dict) and not set(carrito) <= {"items", "catalogo"}
                else Carrito(catalogo=catalogo, items=restantes)
            )
            cantidad_otro = _cantidad_en_mensaje(mensaje) or 1
            try:
                nuevo = agregar(base, otro_id, cantidad_otro, catalogo=catalogo)
            except ValueError as error_contrato:
                return ResultadoMensaje(
                    tipo="respuesta",
                    respuesta_tienda=mensaje_error_localizado(str(error_contrato), idioma),
                    carrito=carrito,
                    errores=[str(error_contrato)],
                )
            respuesta = "\n".join(
                [
                    texto("retirado", idioma).format(nombre=nom_elegido),
                    mensaje_agregado_al_carrito(
                        catalogo, nuevo, otro.get("nombre", otro_id), idioma, otro_id
                    ),
                    texto("algo_mas", idioma),
                ]
            )
            return ResultadoMensaje(
                tipo="pedido",
                respuesta_tienda=respuesta,
                carrito=nuevo,
                items_agregados=[{"producto_id": otro_id, "cantidad": cantidad_otro}],
                modo="reglas",
            )

    # Rechazo suelto («no, no me des eso», «no»): jamás agrega nada.
    if es_rechazo_oferta(mensaje) or es_negacion(mensaje):
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=texto("no_agrego", idioma),
            carrito=carrito,
            modo="plantilla",
        )

    # Consulta de canasta («cuánto llevo»): mostrarla, sin agregar nada.
    if _es_consulta_canasta(mensaje):
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=texto_canasta(catalogo, carrito, idioma),
            carrito=carrito,
            modo="plantilla",
        )

    # Gracias sueltas: variante corta por turno (sin agregar nada).
    if normalizar(mensaje) in _GRACIAS_EXACTAS:
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=(
                f"{_GRACIAS_VAR[idioma][n_turno % 3]} {texto('algo_mas', idioma)}"
            ),
            carrito=carrito,
            modo="plantilla",
        )

    # Saludo suelto: variante corta por turno, no repetir la bienvenida entera.
    if clasificar_intencion(mensaje) == "saludo":
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=_SALUDOS_VAR[idioma][n_turno % 3],
            carrito=carrito,
            modo="plantilla",
        )

    # Cambio de cantidad («cambia a 3», «no, eran 2», «change to 3»).
    cantidad_cambio, objetivo_cambio = _extraer_cambio_cantidad(
        mensaje, catalogo, carrito, producto_pendiente_id, ultimo_producto_id
    )
    if objetivo_cambio is not None:
        return _respuesta_cambia_cantidad(
            catalogo, carrito, idioma, cantidad_cambio, objetivo_cambio
        )

    # Retiro pedido («quita el aceite», «ya no quiero la canela», «quita eso»).
    retiro = extraer_retiro(mensaje)
    if retiro is not None:
        return _respuesta_retiro(
            catalogo, carrito, idioma, retiro[0], retiro[1], ultimo_producto_id
        )

    # Aceptación de lo ofrecido tras una descripción («¿Cuánto vas a
    # querer?»): con cantidad o «sí» se suma; con «no» no se agrega.
    if producto_pendiente_id and producto_pendiente_id in catalogo.productos:
        if es_negacion(mensaje):
            return ResultadoMensaje(
                tipo="respuesta",
                respuesta_tienda=texto("no_agrego", idioma),
                carrito=carrito,
                modo="plantilla",
            )
        nombre_pendiente = catalogo.productos[producto_pendiente_id].get("nombre", "")
        cantidad_pedida = _cantidad_en_mensaje(mensaje)
        tokens_pendiente = set(normalizar(mensaje).split())
        # Otro producto nombrado, sin contar unidades ni cantidades
        # («deme 10 libras» no nombra otro producto: es la oferta pendiente).
        tokens_otro = [
            t
            for t in normalizar(mensaje).split()
            if t
            not in {
                "libra", "libras", "litro", "litros", "kilo", "kilos",
                "gramo", "gramos", "funda", "fundas", "paquete", "paquetes",
                "unidad", "unidades", "sobre", "sobres", "botella", "botellas",
            }
            and not t.isdigit()
            and t not in NUMEROS_PALABRA
        ]
        otro = (
            producto_desde_texto(catalogo, " ".join(tokens_otro)) if tokens_otro else None
        )
        # La cantidad sola («dos», «10 libras») acepta la oferta; si el
        # mensaje nombra otro producto («un litro de crema de leche» tras
        # preguntar por la leche), es un pedido nuevo y manda ese.
        tokens_cantidad_sola = (
            set(NUMEROS_PALABRA)
            | tokens_pendiente.intersection(
                {t for t in tokens_pendiente if t.isdigit()}
            )
            | {
                "de", "por", "favor", "litro", "litros", "libra", "libras",
                "kilo", "kilos", "funda", "fundas", "paquete", "paquetes",
                "unidad", "unidades", "si", "yes", "ok", "quiero", "dame", "deme", "denme",
                "give", "me",
            }
        )
        cantidad_sola = (
            cantidad_pedida is not None and tokens_pendiente <= tokens_cantidad_sola
        )
        acepta = (
            es_confirmacion(mensaje)
            or cantidad_sola
            or bool(
                tokens_pendiente
                & {"quiero", "dame", "deme", "denme", "llevo", "add", "want", "give"}
            )
            or normalizar(mensaje) == normalizar(nombre_pendiente)
        )
        if (
            otro is not None
            and otro["id"] != producto_pendiente_id
            and tokens_pendiente & {"quiero", "dame", "deme", "denme", "llevo", "want", "give"}
            and cantidad_pedida is not None
        ):
            acepta = False  # está pidiendo otro producto por su nombre
        if acepta and cantidad_pedida == 0.5:
            # «Medio» solo vale si la presentación es por peso/volumen:
            # se redondea a 1 unidad; si no, se pregunta sin agregar.
            producto_pend = catalogo.productos[producto_pendiente_id]
            if not es_por_peso_o_volumen(producto_pend):
                return ResultadoMensaje(
                    tipo="respuesta",
                    respuesta_tienda=formatear_pregunta_cantidad(
                        {"producto_id": producto_pendiente_id}, catalogo, idioma
                    ),
                    carrito=carrito,
                    modo="plantilla",
                    sugerencia_pendiente_id=producto_pendiente_id,
                )
            cantidad_pedida = 1
        if acepta:
            return _respuesta_acepta_pendiente(
                catalogo,
                carrito,
                idioma,
                producto_pendiente_id,
                int(cantidad_pedida) if cantidad_pedida else 1,
            )

    # Elíptica sobre lo pedido («y el comino?», «and the cumin?»): si ya
    # está en la canasta se muestra su precio y se ofrece con cantidad;
    # si no está, suma 1 como continuación del pedido.
    eliptico = _producto_elided(catalogo, mensaje)
    if eliptico is not None:
        try:
            actuales_el = items_de_carrito(carrito)
        except TypeError:
            actuales_el = {}
        hay_contexto = bool(actuales_el) or ultimo_producto_id is not None
        if eliptico["id"] in actuales_el:
            respuesta_el = (
                f"{eliptico.get('nombre', eliptico['id'])}"
                f" ({eliptico.get('presentacion', '')}):"
                f" {formato_dinero(eliptico['precio_unitario'])}.\n"
                + texto("pregunta_cantidad", idioma).format(
                    nombre=eliptico.get("nombre", eliptico["id"])
                )
            )
            return ResultadoMensaje(
                tipo="respuesta",
                respuesta_tienda=respuesta_el,
                carrito=carrito,
                modo="plantilla",
                sugerencia_pendiente_id=eliptico["id"],
            )
        if hay_contexto:
            # Continuación del pedido («y el comino?» tras ordenar): sigue
            # por la vía normal de pedido, sin el signo que la volvía pregunta.
            mensaje = mensaje.rstrip(" ?")

    # Mensaje mixto («dame 2 de aceite, ¿para qué se usa el arroz?»): la
    # pregunta de uso se responde aparte y su producto no se agrega
    # como pedido; la orden que la precede se procesa normal. Tras la
    # descripción el vendedor pregunta cuánto se va a querer.
    orden_sin_pregunta, producto_uso = extraer_pregunta_uso(mensaje)
    if producto_uso is not None:
        respuesta_uso = responder_plantilla(
            f"¿Para qué sirve {producto_uso}?", catalogo, idioma
        ) or texto("escribe_algo", idioma)
        producto_resuelto = producto_desde_texto(catalogo, producto_uso)
        pendiente_id = producto_resuelto["id"] if producto_resuelto else None
        if pendiente_id:
            respuesta_uso += "\n" + texto("pregunta_cantidad", idioma).format(
                nombre=producto_resuelto.get("nombre", pendiente_id)
            )
        orden_limpia = orden_sin_pregunta.strip().strip("¿?¡!,. ")
        if orden_limpia and normalizar(orden_limpia):
            resultado = procesar_texto(
                orden_limpia,
                catalogo,
                carrito,
                idioma,
                esperando_confirmacion=esperando_confirmacion,
                n_turno=n_turno,
                ultimo_producto_id=ultimo_producto_id,
                usuario_modelo=usuario_modelo,
                **kwargs_interpretar,
            )
            # Una sola pregunta por turno: si la respuesta de uso ya
            # pregunta la cantidad, el aviso similar queda sin su «¿…?».
            if "?" in respuesta_uso or "¿" in respuesta_uso:
                resultado.respuesta_tienda = (
                    resultado.respuesta_tienda.replace(" ¿Prefieres ese?", "")
                    .replace(" Prefer that one?", "")
                )
                resultado.burbujas = [
                    b.replace(" ¿Prefieres ese?", "").replace(" Prefer that one?", "")
                    for b in resultado.burbujas
                ]
            if resultado.burbujas:
                resultado.burbujas.append(respuesta_uso)
                resultado.respuesta_tienda = "\n\n".join(resultado.burbujas)
            else:
                resultado.respuesta_tienda += f"\n{respuesta_uso}"
            resultado.sugerencia_pendiente_id = pendiente_id
            return resultado
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=respuesta_uso,
            carrito=carrito,
            modo="plantilla",
            sugerencia_pendiente_id=pendiente_id,
        )

    atendido = atender_mensaje(
        mensaje, catalogo, idioma, usuario_modelo=usuario_modelo, **kwargs_interpretar
    )

    if atendido["tipo"] == "respuesta":
        # El vendedor recuerda lo último preguntado: si el cliente
        # responde «deme el molido» o «deme 10 libras», se suma eso.
        # Solo si el producto está nombrado de verdad en el mensaje
        # (su sustantivo principal aparece entre las palabras dichas).
        mencionado = producto_desde_texto(catalogo, mensaje)
        pendiente_id = None
        if mencionado is not None:
            tokens_dichos = {
                TRADUCCIONES_INGLES.get(t, t) for t in normalizar(mensaje).split()
            }
            token_principal = next(
                (
                    t
                    for t in normalizar(mencionado.get("nombre", "")).split()
                    if len(t) >= 3
                ),
                "",
            )
            if token_principal in tokens_dichos:
                pendiente_id = mencionado["id"]
        return ResultadoMensaje(
            tipo="respuesta",
            respuesta_tienda=atendido["texto"],
            carrito=carrito,
            modo="plantilla",
            metricas=None,
            sugerencia_pendiente_id=pendiente_id,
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
        # Acuse corto y variable por turno (sin repetir dos veces seguidas);
        # con 3+ productos va en una sola línea para no alargar la respuesta.
        acuse = _ACUSES_VAR[idioma][n_turno % 3]
        lineas_agregadas = [
            linea
            for linea in detalle["lineas"]
            if linea["id"] in {item["producto_id"] for item in items_agregados}
        ]
        if len(lineas_agregadas) >= 3:
            resumen_items = "; ".join(
                f"{linea['cantidad']} x {linea['nombre']} {formato_dinero(linea['subtotal'])}"
                for linea in lineas_agregadas
            )
            partes.append(f"{acuse} {resumen_items}.")
        else:
            partes.append(acuse)
            for linea in lineas_agregadas:
                partes.append(
                    f"- {linea['cantidad']} x {linea['nombre']}: {formato_dinero(linea['subtotal'])}"
                )
        partes.append(f"Total: {formato_dinero(detalle['total'])}")
        avisos_similares = atendido.get("avisos_similares", [])
        if len(avisos_similares) == 1:
            partes.append(formatear_aviso_similar(avisos_similares[0], idioma))
        elif len(avisos_similares) > 1:
            # Un solo aviso combinado, sin segunda pregunta en el turno.
            otros = "; ".join(
                f"{aviso.get('otro_nombre', aviso.get('otro_id', ''))}"
                f" ({formato_dinero(aviso['otro_precio'])})"
                if aviso.get("otro_precio") is not None
                else f"{aviso.get('otro_nombre', aviso.get('otro_id', ''))}"
                for aviso in avisos_similares
            )
            partes.append(
                f"También: {otros}." if idioma == "es" else f"Also: {otros}."
            )
        partes.extend(
            formatear_correcciones(atendido.get("correcciones_ortograficas", []), idioma)
        )
    # Conversiones de unidad dichas en una línea y preguntas de unidad
    # sin agregar (P18 Arreglos 5–6); nunca en silencio, haya o no ítems.
    partes.extend(atendido.get("conversiones", []))
    partes.extend(
        formatear_pregunta_cantidad(p, catalogo, idioma)
        for p in atendido.get("preguntas", [])
    )

    if errores:
        partes.extend(mensaje_error_localizado(error, idioma) for error in errores)

    if atendido["no_entendidos"] and not atendido.get("preguntas"):
        desconocidos = ", ".join(str(x) for x in atendido["no_entendidos"])
        if atendido["modo"] == "respaldo" and items_agregados:
            # Nada se pierde en silencio (P18 Arreglo 2): se nombran los
            # fragmentos no entendidos en una línea.
            partes.append(
                f"I didn't understand: {desconocidos}."
                if idioma == "en"
                else f"No entendí: {desconocidos}."
            )
        else:
            partes.append(f"{texto('no_encontrado', idioma)} {desconocidos}.")

    if (
        not items_agregados
        and not errores
        and atendido["no_entendidos"]
        and not atendido.get("preguntas")
    ):
        respuesta = mensaje_error_localizado(ERR_PRODUCTO, idioma)
    elif not partes:
        respuesta = texto("escribe_algo", idioma)
    else:
        respuesta = "\n".join(partes)

    # Último aviso de similar sobre lo recién agregado: queda pendiente
    # por si el cliente lo rechaza («no me des eso») o acepta el otro.
    aviso_pendiente_nuevo = None
    ids_agregados = {item["producto_id"] for item in items_agregados}
    for aviso in atendido.get("avisos_similares", []):
        if aviso.get("elegido_id") in ids_agregados:
            aviso_pendiente_nuevo = {
                "elegido_id": aviso["elegido_id"],
                "otro_id": aviso.get("otro_id"),
            }

    return ResultadoMensaje(
        tipo="pedido",
        respuesta_tienda=respuesta,
        carrito=carrito_nuevo,
        items_agregados=items_agregados,
        no_entendidos=list(atendido["no_entendidos"]),
        errores=errores,
        modo=atendido["modo"],
        metricas=atendido["metricas"],
        avisos_similares=list(atendido.get("avisos_similares", [])),
        correcciones_ortograficas=list(atendido.get("correcciones_ortograficas", [])),
        aviso_pendiente=aviso_pendiente_nuevo,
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
        if lineas:
            # Compra sin receta: repartidor, gracias y felices fiestas,
            # pero sin recordatorio de receta (no hubo receta entregada).
            burbujas.extend(burbujas_cierre_venta(datos_flujo, idioma))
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

    # Cierre tras confirmar, en orden: repartidor en camino,
    # agradecimiento, felices fiestas, regresa cuando quieras y el
    # recordatorio de la receta (el total va en el resumen inicial).
    burbujas.extend(burbujas_cierre_venta(datos_flujo, idioma))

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


def mensaje_agregado_al_carrito(
    catalogo: Catalogo, carrito, nombre: str, idioma: str = "es", producto_id: str | None = None
) -> str:
    """Burbuja corta al agregar con un clic: solo el producto, su precio y el total.

    La lista completa que va sumando se ve en el panel «Tu canasta»
    del teléfono; la burbuja no la repite entera. El precio sale de
    la línea de ``resumen`` del producto recién agregado.
    """
    _validar_idioma(idioma)
    detalle = resumen(catalogo, carrito)
    linea = None
    for candidata in detalle["lineas"]:
        if producto_id is not None and candidata["id"] == producto_id:
            linea = candidata
            break
        if producto_id is None and candidata.get("nombre") == nombre:
            linea = candidata
    if linea is not None:
        encabezado = (
            f"{texto('agregado_sugerencia', idioma)} {linea['nombre']}"
            f" ({linea.get('presentacion', '')}): {formato_dinero(linea['subtotal'])}"
        )
    else:
        encabezado = f"{texto('agregado_sugerencia', idioma)} {nombre}."
    return f"{encabezado}\nTotal: {formato_dinero(detalle['total'])}"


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


def contar_modos(registros: list[dict]) -> dict[str, int]:
    """Cuenta mensajes por modo desde el registro local (P11 Cambio 1).

    Solo cuentan los pasos de atención al cliente (`interpretar_pedido`
    en pantalla y `procesar_mensaje` en el agente); las pruebas y los
    scripts quedan fuera del conteo del panel.
    """
    conteos = {"reglas": 0, "modelo": 0, "respaldo": 0, "plantilla": 0}
    for registro in registros or []:
        if registro.get("paso") not in ("interpretar_pedido", "procesar_mensaje"):
            continue
        modo = registro.get("modo")
        if modo in conteos:
            conteos[modo] += 1
    return conteos


def rendimiento_filas(
    rendimiento: dict | None, idioma: str = "es", conteos: dict | None = None
) -> list[tuple[str, str]]:
    """Filas (campo, valor) del panel de rendimiento, solo con valores reales.

    Lo que no existe se muestra como "no disponible", nunca con un
    número inventado. Sin rendimiento previo, todas las filas lo
    dicen así. Con ``conteos`` (de :func:`contar_modos`) se agrega la
    fila de mensajes por modo.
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

    filas = [
        (etq["modelo"], valor("modelo")),
        (etq["latencia"], latencia_texto),
        (etq["tokens_seg"], valor("tokens_por_seg")),
        (etq["modo"], valor("modo")),
        (etq["pasos"], pasos_texto),
    ]
    if conteos is not None:
        etiqueta_modos = "Mensajes por modo" if etiquetas_es else "Messages by mode"
        texto_conteos = (
            f"reglas: {conteos.get('reglas', 0)} · modelo: {conteos.get('modelo', 0)}"
            f" · respaldo: {conteos.get('respaldo', 0)}"
        )
        if conteos.get("plantilla"):
            texto_conteos += f" · plantilla: {conteos['plantilla']}"
        filas.append((etiqueta_modos, texto_conteos))
    return filas


def contar_items(carrito) -> int:
    """Cantidad total de unidades en el carrito (para mostrar y para el botón).

    Acepta las formas restauradas del carrito (ver
    ``items_de_carrito``); ante cualquier otra cosa cuenta cero.
    """
    try:
        return sum(int(cantidad) for cantidad in items_de_carrito(carrito).values())
    except (TypeError, ValueError):
        return 0


def normalizar_carrito(catalogo: Catalogo, carrito) -> Carrito:
    """Devuelve siempre un ``Carrito`` vigente de este catálogo.

    La sesión de Streamlit puede restaurar un carrito guardado por una
    versión anterior del código (otra clase ``Carrito`` recargada, un
    diccionario serializado o incluso un valor irreconocible): sin
    normalizar, ``resumen`` lanzaba «El carrito debe ser un Carrito o
    un diccionario…». Se rescatan los ítems válidos (producto del
    catálogo, cantidad entera ≥ 1) y el resto se descarta.
    """
    if isinstance(carrito, Carrito) and carrito.catalogo is catalogo:
        return carrito
    try:
        crudos = items_de_carrito(carrito)
    except TypeError:
        crudos = {}
    items = {
        producto_id: cantidad
        for producto_id, cantidad in crudos.items()
        if producto_id in catalogo.productos
        and isinstance(cantidad, int)
        and not isinstance(cantidad, bool)
        and cantidad >= 1
    }
    return Carrito(catalogo=catalogo, items=items)
