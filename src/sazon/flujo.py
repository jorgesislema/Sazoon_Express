"""Flujo al confirmar la compra (P02): resumen, receta y sugerencias.

El programa arma todos los datos; un modelo de IA podrá redactarlos
después (P03), pero nunca cambia un número. ``extras_casa`` se lista
como "De tu cocina", sin precio, nunca. Los pasos de la receta se
recortan a un máximo de 5 líneas.
"""

from __future__ import annotations

import time
from decimal import Decimal

from sazon.carrito import resumen
from sazon.datos import Catalogo
from sazon.recetas import (
    elegir_receta,
    ids_en_carrito,
    ingredientes_faltantes,
    sugerencia_cruzada,
)

# Mensajes fijos por idioma (P02). No cambian de texto.
MSG_SIN_RECETA = {
    "es": "Con estos productos no tengo una receta exacta. ¿Quieres que te sugiera algo?",
    "en": "I don't have an exact recipe for these items. Want a suggestion?",
}
MSG_CARRITO_VACIO = {
    "es": "Tu carrito está vacío. Agrega algo para empezar.",
    "en": "Your cart is empty. Add something to start.",
}

TITULOS = {
    "es": {
        "resumen": "Resumen",
        "receta": "Tu receta de regalo",
        "de_tu_cocina": "De tu cocina",
        "venta_sugerida": "Venta sugerida",
        "cruzada": "Combina con",
    },
    "en": {
        "resumen": "Summary",
        "receta": "Your free recipe",
        "de_tu_cocina": "From your kitchen",
        "venta_sugerida": "Suggested add-on",
        "cruzada": "Pairs well with",
    },
}

MAX_PASOS = 5

# Cierre de la venta confirmada, en orden: el repartidor ya va en
# camino, agradecimiento, felices fiestas, que regrese cuando
# quiera y el recordatorio de la receta entregada. Sin montos: el
# valor total va en el resumen de la misma respuesta.
CIERRE_VENTA = {
    "es": {
        "repartidor": "Nuestro repartidor ya va en camino con tu compra.",
        "gracias": [
            "¡Gracias por tu compra!",
            "¡Gracias por preferirnos!",
            "¡Muchas gracias por su compra!",
        ],
        "felices_fiestas": [
            "¡Te deseo felices fiestas!",
            "¡Que tengas unas felices fiestas!",
            "¡Felices fiestas para ti y los tuyos!",
        ],
        "regresa": [
            "Regresa cuando quieras, aquí te esperamos.",
            "Vuelve cuando quieras, aquí estamos.",
            "Cuando gustes, aquí te atendemos de nuevo.",
        ],
        "no_olvides_receta": "No olvides tu receta: {nombre}.",
    },
    "en": {
        "repartidor": "Our delivery rider is on the way with your purchase.",
        "gracias": [
            "Thank you for your purchase!",
            "Thanks for shopping with us!",
            "Thank you very much for your order!",
        ],
        "felices_fiestas": [
            "I wish you happy holidays!",
            "Have a happy holiday season!",
            "Happy holidays to you and yours!",
        ],
        "regresa": [
            "Come back whenever you like, we'll be waiting for you.",
            "Come back anytime, we're here for you.",
            "Whenever you like, we'll be glad to serve you again.",
        ],
        "no_olvides_receta": "Don't forget your recipe: {nombre}.",
    },
}


def texto_insignia_modelo(
    datos: dict | None = None,
    modo: str | None = None,
    idioma: str = "es",
    simulado: bool = False,
) -> str:
    """Insignia visible del modelo junto a la respuesta (P12 B4).

    Lee modelo, latencia y tokens de las métricas reales de la llamada;
    lo que el proveedor no entregó se muestra como «no disponible»,
    jamás un número inventado. Sin llamada dice «reglas (sin modelo)»;
    si el modelo falló, «sin modelo en esta respuesta». En demo o con
    un modelo falso, la insignia se marca SIMULADO.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")
    datos = datos or {}
    modelo = datos.get("modelo")
    latencia = datos.get("latencia_ms")
    tokens_seg = datos.get("tokens_por_seg")
    es_falso = bool(
        modelo
        and any(marca in str(modelo).casefold() for marca in ("falso", "fake", "mock", "simulad"))
    )

    def _fmt(valor, unidad, nombre_en, nombre_es):
        if valor is None:
            return nombre_en if idioma == "en" else nombre_es
        return f"{valor} {unidad}"

    if modelo:
        texto = (
            f"{modelo} · {_fmt(latencia, 'ms', 'latency: not available', 'latencia: no disponible')}"
            f" · {_fmt(tokens_seg, 'tok/s', 'tokens: not available', 'tokens: no disponible')}"
        )
    elif (modo or datos.get("modo")) == "limite":
        texto = "no model (limit)" if idioma == "en" else "sin modelo (limite)"
    elif (modo or datos.get("modo")) == "respaldo":
        texto = (
            "no model in this reply" if idioma == "en" else "sin modelo en esta respuesta"
        )
    else:
        texto = "rules (no model)" if idioma == "en" else "reglas (sin modelo)"
    if simulado or es_falso:
        return f"SIMULADO · {texto}" if idioma == "es" else f"SIMULATED · {texto}"
    return texto


def burbujas_cierre_venta(datos_flujo: dict, idioma: str = "es", turno: int = 0) -> list[str]:
    """Despedida de la compra confirmada, en el orden pedido por el cliente.

    El recordatorio de la receta solo va si el flujo entregó una
    (con su nombre ya localizado por ``confirmar_compra``). Gracias,
    felices fiestas y regreso rotan por turno (sin azar) para no
    repetir lo mismo dos veces seguidas.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")
    textos = CIERRE_VENTA[idioma]
    indice = (turno or 0) % 3
    burbujas = [
        textos["repartidor"],
        textos["gracias"][indice],
        textos["felices_fiestas"][indice],
        textos["regresa"][indice],
    ]
    receta = datos_flujo.get("receta") or {}
    if receta.get("nombre"):
        burbujas.append(textos["no_olvides_receta"].format(nombre=receta["nombre"]))
    return burbujas


def _cronometro(pasos: list[dict]):
    """Marca el inicio de un paso; devuelve la función para cerrarlo."""
    inicio = time.perf_counter()

    def cerrar(nombre: str) -> None:
        milisegundos = (time.perf_counter() - inicio) * 1000
        pasos.append({"nombre": nombre, "milisegundos": round(milisegundos, 3)})

    return cerrar


def _productos_populares_especias(catalogo: Catalogo) -> list[dict]:
    """Dos especias populares para cuando no hay receta.

    Criterio fijo: productos de la categoría ``especias`` ordenados
    por cuántas recetas los referencian (campo ``recetas``), de mayor
    a menor; empate por id. Así salen siempre las mismas dos.
    """
    especias = [
        producto
        for producto in catalogo.productos.values()
        if producto.get("categoria") == "especias"
    ]
    especias.sort(key=lambda p: (-len(p.get("recetas") or []), p["id"]))
    return [
        {
            "id": producto["id"],
            "nombre": producto.get("nombre", producto["id"]),
            "presentacion": producto.get("presentacion", ""),
            "precio_unitario": producto.get("precio_unitario"),
        }
        for producto in especias[:2]
    ]


def confirmar_compra(catalogo: Catalogo, carrito, idioma: str = "es") -> dict:
    """Arma la respuesta completa al confirmar la compra.

    Claves siempre presentes: ``resumen``, ``receta``, ``pasos``
    (máximo 5), ``de_tu_cocina``, ``venta_sugerida``, ``cruzada``,
    ``total`` y ``telemetria_paso`` (nombre y milisegundos de cada
    paso). Claves extra para la pantalla y la redacción: ``mensaje``
    (texto fijo cuando el carrito está vacío o no hay receta; si no,
    ``None``), ``titulos`` del idioma y ``sugerencias_populares``
    (dos especias solo cuando no hay receta).

    Con el carrito vacío no se busca receta y el total es $0.00.
    ``receta`` y ``cruzada`` son copias del registro del catálogo.
    """
    if idioma not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    telemetria_paso: list[dict] = []

    cerrar = _cronometro(telemetria_paso)
    detalle_resumen = resumen(catalogo, carrito)
    cerrar("resumen")

    resultado: dict = {
        "resumen": detalle_resumen,
        "receta": None,
        "pasos": [],
        "de_tu_cocina": [],
        "venta_sugerida": [],
        "cruzada": None,
        "total": detalle_resumen["total"],
        "telemetria_paso": telemetria_paso,
        "mensaje": None,
        "titulos": TITULOS[idioma],
        "sugerencias_populares": [],
    }

    if not ids_en_carrito(carrito):
        resultado["mensaje"] = MSG_CARRITO_VACIO[idioma]
        resultado["total"] = Decimal("0.00")
        return resultado

    cerrar = _cronometro(telemetria_paso)
    eleccion = elegir_receta(catalogo, carrito)
    cerrar("elegir_receta")

    if eleccion["receta"] is None:
        resultado["mensaje"] = MSG_SIN_RECETA[idioma]
        resultado["sugerencias_populares"] = _productos_populares_especias(catalogo)
        return resultado

    receta = dict(eleccion["receta"])
    if idioma == "en":
        # La receta se presenta traducida (campos ``*_en`` del dato);
        # sin traducción en el dato, se deja la versión en español.
        if receta.get("nombre_en"):
            receta["nombre"] = receta["nombre_en"]
        if receta.get("pasos_en"):
            receta["pasos"] = receta["pasos_en"]
        if receta.get("extras_en"):
            receta["extras_casa"] = receta["extras_en"]
    resultado["receta"] = receta
    resultado["pasos"] = list(receta.get("pasos", []))[:MAX_PASOS]
    # De tu cocina: textos del cliente, jamás con precio.
    resultado["de_tu_cocina"] = list(receta.get("extras_casa", []))

    cerrar = _cronometro(telemetria_paso)
    resultado["venta_sugerida"] = ingredientes_faltantes(catalogo, receta, carrito)
    cerrar("ingredientes_faltantes")

    cerrar = _cronometro(telemetria_paso)
    cruzada = sugerencia_cruzada(catalogo, receta)
    if cruzada is not None:
        cruzada = dict(cruzada)
        if idioma == "en" and cruzada.get("nombre_en"):
            cruzada["nombre"] = cruzada["nombre_en"]
    resultado["cruzada"] = cruzada
    cerrar("sugerencia_cruzada")

    return resultado
