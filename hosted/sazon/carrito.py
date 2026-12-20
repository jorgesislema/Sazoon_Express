"""Carrito de compras y cálculo de precios con regla de mayoreo.

Regla de mayoreo (fija): ``precio_mayor`` es el TOTAL del paquete de
``cantidad_mayor`` unidades. Por debajo de esa cantidad se cobra por
unidad; desde esa cantidad se cobran paquetes completos más las
unidades sueltas restantes. Ejemplo con el comino (esp_001): 4
fundas = 4 x $0.60 = $2.40; 10 fundas = $5.00; 12 fundas =
$5.00 + 2 x $0.60 = $6.20.

Las funciones no modifican el carrito recibido: devuelven uno nuevo.
Todo el dinero se calcula con ``Decimal`` y se redondea al centavo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional

from sazon.datos import (
    CENTAVO,
    ERR_CANTIDAD,
    ERR_PRODUCTO,
    ERR_STOCK,
    Catalogo,
    a_decimal,
)


@dataclass
class Carrito:
    """Carrito asociado a un catálogo, para poder validar al agregar.

    ``items`` guarda id de producto a cantidad. La firma de P01 para
    ``agregar`` no recibe el catálogo, pero validar existencia y
    stock lo exige; por eso el catálogo viaja dentro del carrito.
    Quien prefiera un diccionario simple puede usarlo igual: las
    funciones aceptan ``dict`` y, si se pasa el catálogo por el
    parámetro opcional, validan de la misma manera.
    """

    catalogo: Optional[Catalogo] = None
    items: dict[str, int] = field(default_factory=dict)

    def cantidad_de(self, producto_id: str) -> int:
        """Cantidad actual de un producto (0 si no está en el carrito)."""
        return self.items.get(producto_id, 0)

    def __contains__(self, producto_id: str) -> bool:
        return producto_id in self.items

    def __iter__(self):
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


def crear_carrito(catalogo: Optional[Catalogo] = None) -> Carrito:
    """Crea un carrito vacío, asociado al catálogo si se indica."""
    return Carrito(catalogo=catalogo, items={})


def items_de_carrito(carrito) -> dict[str, int]:
    """Ítems id→cantidad de un carrito, incluidas las formas restauradas.

    Acepta ``Carrito``, un diccionario simple id→cantidad y las formas
    que deja una sesión restaurada o una clase recargada por el
    vigilante de Streamlit: un objeto con atributo ``items`` (dict) y
    el diccionario serializado ``{"items": {...}, "catalogo": ...}``.
    Cualquier otra cosa conserva el ``TypeError`` del contrato original.
    """
    if isinstance(carrito, dict):
        interno = carrito.get("items")
        if isinstance(interno, dict) and set(carrito) <= {"items", "catalogo"}:
            return dict(interno)
        return dict(carrito)
    items = getattr(carrito, "items", None)
    if isinstance(items, dict):
        return dict(items)
    raise TypeError("El carrito debe ser un Carrito o un diccionario de id a cantidad.")


def _items_de(carrito) -> dict[str, int]:
    """Copia los ítems del carrito (ver :func:`items_de_carrito`)."""
    return items_de_carrito(carrito)


def _catalogo_efectivo(carrito, catalogo: Optional[Catalogo]) -> Optional[Catalogo]:
    """El catálogo explícito tiene prioridad; si no hay, se usa el del carrito.

    Un carrito restaurado (otra clase, mismo atributo ``catalogo``)
    también aporta su catálogo, sea o no de la clase vigente.
    """
    if catalogo is not None:
        return catalogo
    if isinstance(carrito, Carrito):
        return carrito.catalogo
    catalogo_attr = getattr(carrito, "catalogo", None)
    return catalogo_attr if isinstance(getattr(carrito, "items", None), dict) else None


def _nuevo_carrito(modelo, items: dict[str, int], catalogo: Optional[Catalogo]):
    """Construye el carrito nuevo conservando el tipo recibido."""
    efectivo = _catalogo_efectivo(modelo, catalogo)
    if (
        isinstance(modelo, Carrito)
        or isinstance(getattr(modelo, "items", None), dict)
        or efectivo is not None
    ):
        return Carrito(catalogo=efectivo, items=items)
    return dict(items)


def _validar_cantidad(cantidad: int) -> int:
    """Exige un entero de 1 o más; cualquier otro caso da ERR_CANTIDAD."""
    if isinstance(cantidad, bool) or not isinstance(cantidad, int) or cantidad < 1:
        raise ValueError(ERR_CANTIDAD)
    return cantidad


def _producto_o_error(catalogo: Catalogo, producto_id: str) -> dict:
    """Busca el producto por id o levanta ERR_PRODUCTO."""
    try:
        return catalogo.productos[producto_id]
    except (KeyError, TypeError):
        raise ValueError(ERR_PRODUCTO) from None


def precio_linea(producto: dict, cantidad: int) -> dict:
    """Calcula una línea: paquetes de mayoreo, sueltas y subtotal.

    Devuelve ``{cantidad, paquetes, sueltas, subtotal}`` con el
    subtotal en ``Decimal`` redondeado a dos decimales. Si el producto
    no tiene paquete de mayoreo válido, todo se cobra por unidad.
    """
    cantidad = _validar_cantidad(cantidad)
    if producto.get("precio_unitario") is None:
        raise ValueError(
            f"El producto {producto.get('nombre', producto.get('id', ''))} "
            "no tiene precio unitario."
        )
    precio_unitario = a_decimal(producto["precio_unitario"])

    cantidad_mayor = producto.get("cantidad_mayor")
    precio_mayor = producto.get("precio_mayor")
    hay_mayoreo = (
        isinstance(cantidad_mayor, int)
        and not isinstance(cantidad_mayor, bool)
        and cantidad_mayor >= 1
        and precio_mayor is not None
        and cantidad >= cantidad_mayor
    )
    if hay_mayoreo:
        paquetes, sueltas = divmod(cantidad, cantidad_mayor)
        subtotal = paquetes * a_decimal(precio_mayor) + sueltas * precio_unitario
    else:
        paquetes, sueltas = 0, cantidad
        subtotal = cantidad * precio_unitario

    return {
        "cantidad": cantidad,
        "paquetes": paquetes,
        "sueltas": sueltas,
        "subtotal": subtotal.quantize(CENTAVO, rounding=ROUND_HALF_UP),
    }


def agregar(carrito, producto_id: str, cantidad: int = 1, catalogo: Optional[Catalogo] = None):
    """Devuelve un carrito nuevo con la cantidad sumada al producto.

    Si el carrito conoce el catálogo (o se pasa por ``catalogo``),
    valida que el producto exista y que la cantidad acumulada no
    supere el stock. Errores: ``ERR_PRODUCTO``, ``ERR_CANTIDAD`` y
    ``ERR_STOCK``. El carrito recibido no se modifica.
    """
    cantidad = _validar_cantidad(cantidad)
    efectivo = _catalogo_efectivo(carrito, catalogo)
    items = _items_de(carrito)

    nueva_cantidad = items.get(producto_id, 0) + cantidad
    if efectivo is not None:
        producto = _producto_o_error(efectivo, producto_id)
        stock = producto.get("stock")
        if isinstance(stock, int) and nueva_cantidad > stock:
            raise ValueError(
                ERR_STOCK.format(stock=stock, nombre=producto.get("nombre", producto_id))
            )
    items[producto_id] = nueva_cantidad
    return _nuevo_carrito(carrito, items, efectivo)


def quitar(carrito, producto_id: str, catalogo: Optional[Catalogo] = None):
    """Devuelve un carrito nuevo sin el producto indicado.

    Si el producto no estaba en el carrito, el resultado es igual al
    carrito recibido (copia nueva): quitar dos veces no es un error.
    """
    items = _items_de(carrito)
    items.pop(producto_id, None)
    return _nuevo_carrito(carrito, items, catalogo)


def resumen(catalogo: Catalogo, carrito) -> dict:
    """Arma el resumen de compra con los montos que calcula el programa.

    Devuelve ``{lineas, total}``; cada línea trae ``id``, ``nombre``,
    ``presentacion``, ``cantidad`` y ``subtotal``. El total es la suma
    de los subtotales, redondeada al centavo. Un carrito vacío da
    cero líneas y total ``$0.00``. No valida stock: esa validación
    ocurre en ``agregar``.
    """
    lineas = []
    total = Decimal("0.00")
    for producto_id, cantidad in _items_de(carrito).items():
        producto = _producto_o_error(catalogo, producto_id)
        detalle = precio_linea(producto, cantidad)
        lineas.append(
            {
                "id": producto["id"],
                "nombre": producto.get("nombre", producto_id),
                "presentacion": producto.get("presentacion", ""),
                "cantidad": detalle["cantidad"],
                "subtotal": detalle["subtotal"],
            }
        )
        total += detalle["subtotal"]
    return {"lineas": lineas, "total": total.quantize(CENTAVO, rounding=ROUND_HALF_UP)}
