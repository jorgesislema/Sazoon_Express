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
    resultado["receta"] = receta
    resultado["pasos"] = list(receta.get("pasos", []))[:MAX_PASOS]
    # De tu cocina: textos del cliente, jamás con precio.
    resultado["de_tu_cocina"] = list(receta.get("extras_casa", []))

    cerrar = _cronometro(telemetria_paso)
    resultado["venta_sugerida"] = ingredientes_faltantes(catalogo, receta, carrito)
    cerrar("ingredientes_faltantes")

    cerrar = _cronometro(telemetria_paso)
    cruzada = sugerencia_cruzada(catalogo, receta)
    resultado["cruzada"] = dict(cruzada) if cruzada is not None else None
    cerrar("sugerencia_cruzada")

    return resultado
