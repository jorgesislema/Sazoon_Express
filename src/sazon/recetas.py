"""Elección de la receta de regalo según el contenido del carrito.

Desempate fijo (P02), en este orden:

1. Mayor puntaje: cantidad de ``ingredientes_tienda`` de la receta
   que están en el carrito.
2. Mayor proporción: puntaje dividido por el total de
   ``ingredientes_tienda`` de la receta.
3. La que tenga fiesta ``navidad`` o ``año_nuevo``.
4. El id más bajo.

Si ninguna receta suma un puntaje de 1 o más, no se entrega receta:
el flujo avisa con ``MSG_SIN_RECETA`` y sugiere productos populares.
"""

from __future__ import annotations

from sazon.carrito import Carrito
from sazon.datos import Catalogo

# Fiestas prioritarias del catálogo (con la ñ tal como viene en el JSON).
FIESTAS_PRIORITARIAS = ("navidad", "año_nuevo")


def ids_en_carrito(carrito) -> set[str]:
    """Ids de producto presentes en el carrito, sea ``Carrito`` o diccionario."""
    if isinstance(carrito, Carrito):
        return set(carrito.items)
    if isinstance(carrito, dict):
        return set(carrito)
    raise TypeError("El carrito debe ser un Carrito o un diccionario de id a cantidad.")


def puntaje_receta(receta: dict, ids_carrito: set[str]) -> tuple[int, float]:
    """Puntaje y proporción de una receta frente a los ids del carrito."""
    ingredientes = receta.get("ingredientes_tienda", [])
    puntaje = sum(1 for item in ingredientes if item.get("id") in ids_carrito)
    proporcion = puntaje / len(ingredientes) if ingredientes else 0.0
    return puntaje, proporcion


def elegir_receta(catalogo: Catalogo, carrito) -> dict:
    """Elige la receta de regalo aplicando el desempate fijo.

    Devuelve ``{"receta": receta_o_None, "puntaje": int,
    "proporcion": float}``. La receta es el registro del catálogo
    (no modificarlo). Si el mejor puntaje es 0, ``receta`` es ``None``.
    """

    ids_carrito = ids_en_carrito(carrito)

    def clave_orden(item: tuple[str, dict]) -> tuple:
        receta_id, receta = item
        puntaje, proporcion = puntaje_receta(receta, ids_carrito)
        tiene_fiesta = any(
            fiesta in (receta.get("fiestas") or []) for fiesta in FIESTAS_PRIORITARIAS
        )
        # Orden ascendente: se niegan los criterios de "mayor gana".
        return (-puntaje, -proporcion, 0 if tiene_fiesta else 1, receta_id)
    if not catalogo.recetas:
        return {"receta": None, "puntaje": 0, "proporcion": 0.0}

    receta_id, receta = min(catalogo.recetas.items(), key=clave_orden)
    puntaje, proporcion = puntaje_receta(receta, ids_carrito)
    if puntaje < 1:
        return {"receta": None, "puntaje": 0, "proporcion": 0.0}
    return {"receta": receta, "puntaje": puntaje, "proporcion": proporcion}


def ingredientes_faltantes(catalogo: Catalogo, receta: dict | None, carrito) -> list[dict]:
    """Ingredientes de tienda de la receta que no están en el carrito.

    Cada faltante trae ``id``, ``nombre``, ``presentacion`` y
    ``precio_unitario`` (``Decimal`` del catálogo), en el orden de la
    receta. Sin receta, la lista es vacía.
    """
    if not receta:
        return []
    ids_carrito = ids_en_carrito(carrito)
    faltantes = []
    for item in receta.get("ingredientes_tienda", []):
        producto_id = item.get("id")
        if producto_id in ids_carrito:
            continue
        producto = catalogo.productos.get(producto_id)
        if producto is None:
            continue  # cargar_catalogo ya validó las referencias; no inventar
        faltantes.append(
            {
                "id": producto["id"],
                "nombre": producto.get("nombre", producto_id),
                "presentacion": producto.get("presentacion", ""),
                "precio_unitario": producto.get("precio_unitario"),
            }
        )
    return faltantes


def sugerencia_cruzada(catalogo: Catalogo, receta: dict | None) -> dict | None:
    """Una receta de ``combina_con`` para la venta cruzada, o ``None``.

    Se toma la primera receta listada en ``combina_con`` que exista en
    el catálogo: el orden del JSON es el criterio editorial de la
    tienda. Sin receta o sin combinaciones, devuelve ``None``.
    """
    if not receta:
        return None
    for receta_id in receta.get("combina_con", []):
        candidata = catalogo.recetas.get(receta_id)
        if candidata is not None:
            return candidata
    return None
