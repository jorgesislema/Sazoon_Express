"""Carga del catálogo y utilidades de texto y dinero.

Los archivos JSON de ``data/raw/`` se leen siempre con codificación
UTF-8. Los precios se cargan como ``Decimal`` exacto desde el texto
JSON (``parse_float=Decimal``), nunca como ``float``: así ``0.60``
llega como ``Decimal("0.6")`` y no como un binario aproximado.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

# Mensajes fijos de error (P01). No cambian de texto: los usan las
# pruebas y, más adelante, la pantalla.
ERR_PRODUCTO = "No encontré ese producto en SaborAndino."
ERR_CANTIDAD = "La cantidad debe ser 1 o más."
ERR_STOCK = "Solo tenemos {stock} disponibles de {nombre}."

# Los mismos mensajes fijos en inglés, para responder en el idioma
# elegido sin que queden restos en español (los montos no cambian:
# solo se traduce la frase, el {stock} sale del mismo error).
ERR_PRODUCTO_EN = "I couldn't find that product at SaborAndino."
ERR_CANTIDAD_EN = "Quantity must be 1 or more."
ERR_STOCK_EN = "Only {stock} available of {nombre}."


def mensaje_error_localizado(error: str, idioma: str = "es") -> str:
    """Traduce un mensaje fijo de error (P01) al idioma dado, si aplica."""
    if idioma != "en":
        return error
    if error == ERR_PRODUCTO:
        return ERR_PRODUCTO_EN
    if error == ERR_CANTIDAD:
        return ERR_CANTIDAD_EN
    coincidencia = re.match(r"Solo tenemos (\d+) disponibles de (.+)\.$", str(error))
    if coincidencia:
        return ERR_STOCK_EN.format(stock=coincidencia.group(1), nombre=coincidencia.group(2))
    return error

# Un centavo: todo monto se redondea a dos decimales.
CENTAVO = Decimal("0.01")


def a_decimal(valor: object) -> Decimal:
    """Convierte un valor numérico a ``Decimal`` exacto.

    Acepta ``Decimal``, ``int`` y ``str``. Si llega un ``float`` (solo
    debería pasar con datos armados a mano fuera de ``cargar_catalogo``),
    se convierte por su texto visible para no arrastrar el error
    binario: ``Decimal(str(0.6))`` es ``Decimal("0.6")``.
    """
    if isinstance(valor, bool):
        raise TypeError("El monto debe ser numérico, no verdadero/falso.")
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, float):
        return Decimal(str(valor))
    if isinstance(valor, str):
        try:
            return Decimal(valor.strip())
        except InvalidOperation:
            raise ValueError(f"Monto no válido: {valor!r}.") from None
    raise TypeError(f"Monto no válido: {valor!r}.")


def formato_dinero(valor: Decimal) -> str:
    """Devuelve el monto como texto ``$X.XX`` (siempre dos decimales).

    Redondea al centavo más cercano con ``ROUND_HALF_UP``.
    Ejemplo: ``formato_dinero(Decimal("0.5"))`` da ``"$0.50"``.
    """
    monto = a_decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    if monto == 0:
        monto = Decimal("0.00")  # evita mostrar "-$0.00"
    signo = "-" if monto < 0 else ""
    return f"{signo}${abs(monto):.2f}"


def normalizar(texto: str) -> str:
    """Pasa el texto a minúsculas, sin tildes y con espacios simples.

    Así "Azúcar", "AZUCAR" y "azucar" buscan igual. La letra ñ se
    normaliza a "n" a propósito: para buscar alcanza. También retira
    la puntuación (signos de pregunta, comas, puntos) para que una
    palabra pegada a un signo, como "comino?", busque igual.
    """
    sin_marcas = "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", str(texto))
        if unicodedata.category(caracter) != "Mn"
    )
    solo_letras_y_numeros = re.sub(r"[^a-z0-9\s]", " ", sin_marcas.casefold())
    return " ".join(solo_letras_y_numeros.split())


@dataclass
class Catalogo:
    """Catálogo completo en memoria.

    - ``productos``: diccionario de id de producto a producto.
    - ``categorias``: lista ordenada por el campo ``orden``.
    - ``recetas``: diccionario de id de receta a receta.
    """

    productos: dict[str, dict]
    categorias: list[dict]
    recetas: dict[str, dict]

    def __getitem__(self, clave: str):
        """Permite ``catalogo["productos"]`` además de ``catalogo.productos``."""
        if clave in ("productos", "categorias", "recetas"):
            return getattr(self, clave)
        raise KeyError(clave)


def _leer_json(ruta: Path) -> dict:
    """Lee un JSON en UTF-8 con números decimales exactos."""
    try:
        with ruta.open(encoding="utf-8") as archivo:
            return json.load(archivo, parse_float=Decimal)
    except FileNotFoundError:
        raise FileNotFoundError(f"No encontré el archivo de datos: {ruta}") from None
    except json.JSONDecodeError as error:
        raise ValueError(f"El archivo {ruta.name} no es un JSON válido: {error}") from error


def _indice_por_id(filas: list, nombre_archivo: str) -> dict[str, dict]:
    """Indexa una lista de filas por ``id`` y rechaza ids repetidos."""
    indice: dict[str, dict] = {}
    for fila in filas:
        if not isinstance(fila, dict) or "id" not in fila:
            raise ValueError(f"{nombre_archivo}: cada registro debe tener id.")
        if fila["id"] in indice:
            raise ValueError(f"{nombre_archivo}: id repetido: {fila['id']}.")
        indice[fila["id"]] = fila
    return indice


def _validar_referencias(productos: dict, categorias: list, recetas: dict) -> None:
    """Rechaza referencias rotas entre categorías, productos y recetas.

    Una referencia rota en los datos de referencia es un error de
    carga, no algo que haya que adivinar en tiempo de venta.
    """
    ids_categorias = {categoria["id"] for categoria in categorias}
    for categoria in categorias:
        for producto_id in categoria.get("productos_ids", []):
            if producto_id not in productos:
                raise ValueError(
                    f"La categoría {categoria['id']} referencia un producto "
                    f"que no existe: {producto_id}."
                )
    for producto in productos.values():
        if producto.get("categoria") not in ids_categorias:
            raise ValueError(
                f"El producto {producto['id']} tiene una categoría que no existe: "
                f"{producto.get('categoria')}."
            )
    for receta in recetas.values():
        referencias = [item["id"] for item in receta.get("ingredientes_tienda", [])]
        referencias += [item["id"] for item in receta.get("extras_tienda", [])]
        for producto_id in referencias:
            if producto_id not in productos:
                raise ValueError(
                    f"La receta {receta['id']} referencia un producto "
                    f"que no existe: {producto_id}."
                )
        for receta_id in receta.get("combina_con", []):
            if receta_id not in recetas:
                raise ValueError(
                    f"La receta {receta['id']} combina con una receta "
                    f"que no existe: {receta_id}."
                )


def cargar_catalogo(ruta_dir: str | Path) -> Catalogo:
    """Carga el catálogo desde una carpeta con los tres JSON de ``data/raw/``.

    Lee ``categorias.json``, ``productos.json`` y ``recetas.json`` en
    UTF-8, indexa productos y recetas por id, ordena las categorías
    por su campo ``orden`` y valida que todas las referencias entre
    archivos existan. Todos los precios quedan como ``Decimal``.
    """
    carpeta = Path(ruta_dir)
    datos_categorias = _leer_json(carpeta / "categorias.json")
    datos_productos = _leer_json(carpeta / "productos.json")
    datos_recetas = _leer_json(carpeta / "recetas.json")

    for nombre, datos, clave in (
        ("categorias.json", datos_categorias, "categorias"),
        ("productos.json", datos_productos, "productos"),
        ("recetas.json", datos_recetas, "recetas"),
    ):
        if not isinstance(datos.get(clave), list):
            raise ValueError(f"{nombre}: falta la lista '{clave}'.")

    productos = _indice_por_id(datos_productos["productos"], "productos.json")
    recetas = _indice_por_id(datos_recetas["recetas"], "recetas.json")
    for fila in datos_categorias["categorias"]:
        if not isinstance(fila, dict) or "id" not in fila or "orden" not in fila:
            raise ValueError("categorias.json: cada categoría debe tener id y orden.")
    categorias = sorted(datos_categorias["categorias"], key=lambda fila: fila["orden"])

    _validar_referencias(productos, categorias, recetas)
    return Catalogo(productos=productos, categorias=categorias, recetas=recetas)


def buscar_producto(catalogo: Catalogo, texto: str) -> list[dict]:
    """Busca productos por texto libre; devuelve hasta 5, mejor primero.

    La comparación ignora mayúsculas y tildes. Gana quien coincide por
    el nombre (exacto, al principio o contenido), luego por etiquetas
    o presentación, y al final por descripción o categoría. El empate
    se resuelve por nombre e id, para que el resultado sea estable.
    """
    consulta = normalizar(texto or "")
    if not consulta:
        return []
    tokens = consulta.split()

    nombres_categoria = {
        categoria["id"]: normalizar(categoria.get("nombre", ""))
        for categoria in catalogo.categorias
    }

    def puntaje(producto: dict) -> int:
        nombre = normalizar(producto.get("nombre", ""))
        presentacion = normalizar(producto.get("presentacion", ""))
        etiquetas = " ".join(normalizar(etiqueta) for etiqueta in producto.get("tags", []))
        descripcion = normalizar(producto.get("descripcion", ""))
        categoria = nombres_categoria.get(producto.get("categoria", ""), "")

        if nombre == consulta:
            return 100
        if nombre.startswith(consulta):
            return 80
        if consulta in nombre:
            return 60
        if all(token in nombre for token in tokens):
            return 45
        if all(token in etiquetas or token in presentacion for token in tokens):
            return 30
        if all(
            token in descripcion or token in categoria or token in etiquetas
            for token in tokens
        ):
            return 15
        return 0

    coincidencias = []
    for producto in catalogo.productos.values():
        puntos = puntaje(producto)
        if puntos > 0:
            coincidencias.append((puntos, producto))
    coincidencias.sort(
        key=lambda par: (-par[0], normalizar(par[1].get("nombre", "")), par[1]["id"])
    )
    return [producto for _, producto in coincidencias[:5]]
