"""Sazon Express hosted en Agentverse — archivo unico (generado por scripts/build_hosted.py).

Todos los modulos de src/sazon/, agent/manejador.py y los datos del catalogo
juntos, sin imports entre archivos. No editar a mano: regenerar con el script.
"""

from __future__ import annotations

import os as _os
import sys as _sys
import types as _types

__file__ = _os.path.join(_os.getcwd(), "_sazon_hosted", "app", "agent.py")

if _sys.modules.get(__name__) is None:
    class _ModuloHosted(_types.ModuleType):
        def __getattr__(self, nombre):
            try:
                return globals()[nombre]
            except KeyError:
                raise AttributeError(nombre) from None

    _modulo_hosted = _ModuloHosted(__name__)
    _modulo_hosted.__dict__.update(globals())
    _sys.modules[__name__] = _modulo_hosted


# ===== src/sazon/datos.py (copia generada, sin imports internos) =====
"""Carga del catálogo y utilidades de texto y dinero.

Los archivos JSON de ``data/raw/`` se leen siempre con codificación
UTF-8. Los precios se cargan como ``Decimal`` exacto desde el texto
JSON (``parse_float=Decimal``), nunca como ``float``: así ``0.60``
llega como ``Decimal("0.6")`` y no como un binario aproximado.
"""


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


# ===== src/sazon/telemetria.py (copia generada, sin imports internos) =====
"""Registro local de tiempos (P06): qué pasó, cuánto tardó y con qué modo.

Cada línea de ``logs/telemetria.jsonl`` es un objeto JSON con
``hora`` (ISO 8601 UTC), ``paso``, ``milisegundos`` y ``modo``
(``reglas``, ``modelo``, ``respaldo`` o ``plantilla``); P11 suma
opcionales ``ms_modelo`` y ``tokens_*`` solo cuando el modelo habló.
Por diseño esta API ni siquiera acepta el texto del cliente: no hay
forma de guardarlo aquí por accidente, y ningún dato personal entra
al archivo.

El registro es un esfuerzo secundario: en los puntos de integración
(pantalla y agente) un fallo al escribir nunca debe romper la
respuesta al cliente.
"""


import json
import math
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

MODOS_VALIDOS = {"reglas", "modelo", "respaldo", "plantilla"}

_RUTA_REPO = Path(__file__).resolve().parents[2]
_NOMBRE_ARCHIVO = "telemetria.jsonl"


def ruta_registro(ruta_logs: str | Path | None = None) -> Path:
    """Archivo destino: el indicado, ``$SAZON_LOGS_DIR`` o ``logs/`` del repo."""
    if ruta_logs is not None:
        carpeta = Path(ruta_logs)
    elif os.environ.get("SAZON_LOGS_DIR"):
        carpeta = Path(os.environ["SAZON_LOGS_DIR"])
    else:
        carpeta = _RUTA_REPO / "logs"
    if carpeta.suffix == ".jsonl":
        return carpeta
    return carpeta / _NOMBRE_ARCHIVO


def _validar_paso(paso: str) -> str:
    if not isinstance(paso, str) or not paso.strip():
        raise ValueError("El paso debe tener un nombre no vacío.")
    return paso.strip()


def _validar_milisegundos(milisegundos: float) -> float:
    if isinstance(milisegundos, bool) or not isinstance(milisegundos, (int, float)):
        raise ValueError("Los milisegundos deben ser un número.")
    valor = float(milisegundos)
    if not math.isfinite(valor) or valor < 0:
        raise ValueError("Los milisegundos deben ser un número finito de 0 o más.")
    return round(valor, 3)


def _validar_modo(modo: str) -> str:
    if modo not in MODOS_VALIDOS:
        raise ValueError(
            f"El modo debe ser uno de {sorted(MODOS_VALIDOS)}; llegó {modo!r}."
        )
    return modo


def registrar_paso(
    paso: str,
    milisegundos: float,
    modo: str,
    ruta_logs: str | Path | None = None,
    *,
    ms_modelo: float | None = None,
    tokens_entrada: int | None = None,
    tokens_salida: int | None = None,
) -> dict:
    """Agrega una línea al registro local y devuelve el registro escrito.

    Los campos extra de P11 (``ms_modelo``, ``tokens_*``) solo se
    escriben si vienen; sin ellos la línea conserva las cuatro claves
    históricas. Sin texto del cliente en ningún caso.
    """
    registro = {
        "hora": datetime.now(timezone.utc).isoformat(),
        "paso": _validar_paso(paso),
        "milisegundos": _validar_milisegundos(milisegundos),
        "modo": _validar_modo(modo),
    }
    if ms_modelo is not None:
        registro["ms_modelo"] = _validar_milisegundos(ms_modelo)
    if tokens_entrada is not None:
        registro["tokens_entrada"] = int(tokens_entrada)
    if tokens_salida is not None:
        registro["tokens_salida"] = int(tokens_salida)
    destino = ruta_registro(ruta_logs)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")
    return registro


def registrar_pasos(
    pasos: list[dict],
    modo: str,
    ruta_logs: str | Path | None = None,
) -> list[dict]:
    """Registra una lista de pasos ``{nombre, milisegundos}`` con el mismo modo."""
    _validar_modo(modo)
    escritos: list[dict] = []
    for paso in pasos:
        try:
            nombre = paso["nombre"]
            milisegundos = paso["milisegundos"]
        except (KeyError, TypeError):
            raise ValueError(
                "Cada paso debe traer 'nombre' y 'milisegundos'."
            ) from None
        escritos.append(registrar_paso(nombre, milisegundos, modo, ruta_logs))
    return escritos


@contextmanager
def medir_paso(
    paso: str,
    modo: str,
    ruta_logs: str | Path | None = None,
) -> Iterator[None]:
    """Mide el bloque y registra el tiempo al salir, incluso si falla adentro.

    Un fallo al registrar nunca rompe al llamador: la telemetría es
    secundaria frente a responder al cliente.
    """
    inicio = time.perf_counter()
    try:
        yield
    finally:
        try:
            registrar_paso(
                paso,
                (time.perf_counter() - inicio) * 1000,
                modo,
                ruta_logs,
            )
        except Exception:
            pass


def leer_registro(ruta_logs: str | Path | None = None) -> list[dict]:
    """Lee el registro local completo; si no existe, devuelve la lista vacía.

    Una línea corrupta se reporta con su número de línea (sin copiar
    su contenido al mensaje, por si algo privado hubiera llegado ahí).
    """
    destino = ruta_registro(ruta_logs)
    if not destino.exists():
        return []
    registros: list[dict] = []
    for numero, linea in enumerate(
        destino.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not linea.strip():
            continue
        try:
            datos = json.loads(linea)
        except json.JSONDecodeError:
            raise ValueError(
                f"La línea {numero} de {destino} no es JSON válido."
            ) from None
        if not isinstance(datos, dict):
            raise ValueError(f"La línea {numero} de {destino} no es un objeto JSON.")
        registros.append(datos)
    return registros


# ===== src/sazon/carrito.py (copia generada, sin imports internos) =====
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


from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Optional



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


# ===== src/sazon/recetas.py (copia generada, sin imports internos) =====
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



# Fiestas prioritarias del catálogo (con la ñ tal como viene en el JSON).
FIESTAS_PRIORITARIAS = ("navidad", "año_nuevo")


def ids_en_carrito(carrito) -> set[str]:
    """Ids de producto presentes en el carrito (acepta formas restauradas)."""
    return set(items_de_carrito(carrito))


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


# ===== src/sazon/flujo.py (copia generada, sin imports internos) =====
"""Flujo al confirmar la compra (P02): resumen, receta y sugerencias.

El programa arma todos los datos; un modelo de IA podrá redactarlos
después (P03), pero nunca cambia un número. ``extras_casa`` se lista
como "De tu cocina", sin precio, nunca. Los pasos de la receta se
recortan a un máximo de 5 líneas.
"""


import time
from decimal import Decimal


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


# ===== src/sazon/llm.py (copia generada, sin imports internos) =====
"""Cliente del modelo de IA gratuito, compatible con chat-completions.

El modelo solo interpreta el pedido y redacta la respuesta. Nunca
calcula precios ni totales: eso lo hace siempre el programa.

Configuración únicamente desde el entorno o el archivo ``.env``
(``LLM_API_KEY``, ``LLM_BASE_URL``, ``LLM_MODEL_ID`` y
``LLM_TIMEOUT_SECONDS``, por defecto 12 segundos). Ningún valor de
configuración y ningún texto del cliente se escribe en bitácoras ni
en mensajes de error.

Las métricas (latencia, tokens) se leen de la respuesta real del
proveedor. Si el proveedor no entrega tokens, el campo queda en
``None``: nunca se inventa un número.
"""


import copy
import json
import os
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

TIMEOUT_DEFAULT_SEGUNDOS = 6
# Límite duro por mensaje completo (P11 Cambio 5): 12 segundos.
PLAZO_MAXIMO_SEGUNDOS = 12.0

# Proveedor por defecto y host público de Nebius Token Factory (P12).
# El id del modelo jamás va en el código: viene de NEBIUS_MODEL_ID.
PROVEEDOR_DEFAULT = "sensenova"
NEBIUS_BASE_URL_DEFAULT = "https://api.tokenfactory.nebius.com/v1"

# Nombres de las variables de configuración, en el orden en que se
# reporta cuáles faltan. Son solo nombres, jamás valores.
VARIABLES_LLM = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL_ID")


class ErrorLLM(Exception):
    """Base de los errores del modelo: la capa de interpretación los trata con respaldo."""


class ErrorConfiguracionLLM(ErrorLLM):
    """Falta configuración del modelo en el entorno o en ``.env``."""


class ErrorTiempoLLM(ErrorLLM):
    """El proveedor tardó más que el tiempo permitido."""


class ErrorRespuestaLLM(ErrorLLM):
    """El proveedor respondió algo inutilizable o no respondió."""


@dataclass(frozen=True)
class ConfigLLM:
    """Configuración del modelo, leída de variables de entorno.

    Los valores por defecto vacíos significan "no configurado": en
    ese caso ``llamar_modelo`` levanta ``ErrorConfiguracionLLM`` sin
    hacer ninguna llamada.
    """

    provider: str = PROVEEDOR_DEFAULT
    api_key: str = ""
    base_url: str = ""
    model_id: str = ""
    timeout_seconds: int = TIMEOUT_DEFAULT_SEGUNDOS
    # Modelo para interpretar (P11 Cambio 3): LLM_MODEL_PARSE, si no el
    # liviano (LLM_MODEL_LIGHT), si no el principal. Vacío = se resuelve
    # en obtener_config; al construir a mano se usa model_id.
    model_parse: str = ""
    model_light: str = ""
    # Solo con LLM_REDACT_WITH_MODEL=true el modelo redacta una frase
    # de apertura (P11 Cambio 4); por defecto manda la plantilla.
    redact_with_model: bool = False
    # Límites de gasto (P16 Parte D; variables MODEL_*): por persona y
    # por día (zona de Quito), topes de tokens/caracteres y apagado total.
    max_calls_per_user_hour: int = 20
    max_calls_per_day: int = 300
    max_output_tokens: int = 150
    max_input_chars: int = 800
    kill_switch: bool = False

    def modelo_para_interpretar(self) -> str:
        """Modelo de parseo: el dedicado, el liviano o el principal, en ese orden."""
        return self.model_parse or self.model_light or self.model_id

    def faltantes(self) -> list[str]:
        """Nombres de las variables que faltan (sin incluir valores)."""
        modelo = self.model_id or self.model_parse or self.model_light
        if self.provider == "nebius":
            pares = [
                ("NEBIUS_API_KEY", self.api_key),
                ("NEBIUS_BASE_URL", self.base_url),
                ("NEBIUS_MODEL_ID", modelo),
            ]
            return [nombre for nombre, valor in pares if not str(valor).strip()]
        valores = {
            "LLM_API_KEY": self.api_key,
            "LLM_BASE_URL": self.base_url,
            "LLM_MODEL_ID": modelo,
        }
        return [nombre for nombre in VARIABLES_LLM if not str(valores[nombre]).strip()]


def _leer_dotenv(ruta: Path) -> dict[str, str]:
    """Lee un ``.env`` sencillo: líneas ``CLAVE=valor``, sin comillas especiales."""
    valores: dict[str, str] = {}
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return valores
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valores[clave.strip()] = valor.strip().strip('"').strip("'")
    return valores


def obtener_config(ruta_env: str | Path | None = None) -> ConfigLLM:
    """Arma la configuración desde el entorno; el ``.env`` solo rellena vacíos.

    Busca el archivo ``.env`` en la ruta indicada, en el directorio
    actual o en la raíz del proyecto, en ese orden. Las variables del
    entorno real tienen prioridad sobre el archivo.
    """
    if ruta_env is not None:
        archivo = Path(ruta_env)
    elif Path(".env").exists():
        archivo = Path(".env")
    else:
        archivo = Path(__file__).resolve().parents[2] / ".env"
    del_archivo = _leer_dotenv(archivo)

    def valor(nombre: str) -> str:
        return os.environ.get(nombre) or del_archivo.get(nombre, "")

    try:
        timeout = int(float(valor("LLM_TIMEOUT_SECONDS") or TIMEOUT_DEFAULT_SEGUNDOS))
    except (TypeError, ValueError):
        timeout = TIMEOUT_DEFAULT_SEGUNDOS
    if timeout <= 0:
        timeout = TIMEOUT_DEFAULT_SEGUNDOS

    principal = valor("LLM_MODEL_ID") or valor("LLM_MODEL")
    liviano = valor("LLM_MODEL_LIGHT")
    redactar = valor("LLM_REDACT_WITH_MODEL").strip().casefold() in {
        "true",
        "1",
        "yes",
        "si",
        "sí",
    }

    # Una sola decisión (P12 B1): LLM_PROVIDER=nebius usa las variables
    # NEBIUS_* (host, clave e id del entorno); cualquier otro valor
    # (incluido vacío) sigue con SenseNova como hasta ahora.
    def _entero_positivo(nombre: str, defecto: int) -> int:
        try:
            numero = int(float(valor(nombre) or defecto))
        except (TypeError, ValueError):
            return defecto
        return numero if numero > 0 else defecto

    limites = {
        "max_calls_per_user_hour": _entero_positivo("MODEL_CALLS_PER_USER_HOUR", 20),
        "max_calls_per_day": _entero_positivo("MODEL_CALLS_PER_DAY", 300),
        "max_output_tokens": _entero_positivo("MODEL_MAX_OUTPUT_TOKENS", 150),
        "max_input_chars": _entero_positivo("MODEL_MAX_INPUT_CHARS", 800),
        "kill_switch": valor("MODEL_KILL_SWITCH").strip().casefold()
        in {"true", "1", "yes", "si", "sí"},
    }

    proveedor = valor("LLM_PROVIDER").strip().casefold() or PROVEEDOR_DEFAULT
    if proveedor == "nebius":
        modelo_nebius = valor("NEBIUS_MODEL_ID")
        clave_nebius = valor("NEBIUS_API_KEY")
        return ConfigLLM(
            provider="nebius",
            api_key=clave_nebius,
            base_url=valor("NEBIUS_BASE_URL") or NEBIUS_BASE_URL_DEFAULT,
            model_id=modelo_nebius,
            timeout_seconds=timeout,
            model_parse=modelo_nebius,
            model_light="",
            # Con Nebius y clave, el modelo también redacta la frase de
            # apertura (P12 B3); sin clave no hay llamada posible.
            redact_with_model=redactar or bool(clave_nebius and modelo_nebius),
            **limites,
        )

    return ConfigLLM(
        provider=PROVEEDOR_DEFAULT,
        api_key=valor("LLM_API_KEY"),
        base_url=valor("LLM_BASE_URL"),
        # Nombre canónico primero; alias frecuentes de proveedores después.
        model_id=principal or liviano,
        timeout_seconds=timeout,
        model_parse=valor("LLM_MODEL_PARSE") or liviano or principal,
        model_light=liviano,
        redact_with_model=redactar,
        **limites,
    )


# --- Límites de gasto (P16 Parte D): contadores en memoria + archivo chico ---
# El archivo solo guarda conteos y horas (sin mensajes del cliente); si el
# proceso se reinicia, los contadores se pierden (aceptado en P16).


def _ruta_contadores() -> Path:
    return Path(__file__).resolve().parents[2] / "logs" / "modelo_contadores.json"


def _ahora_qto() -> datetime:
    # Guayaquil es UTC-5 fijo (sin horario de verano en Ecuador).
    return datetime.now(timezone(timedelta(hours=-5)))


def _estado_contadores_vacio() -> dict:
    return {"ventana_hora": None, "por_usuario": {}, "dia": None, "total_dia": 0, "circuito_hasta": 0}


_MEM_CONTADORES: dict[str, dict] = {}


def _cargar_contadores(ruta: Path | None = None) -> dict:
    # En memoria primero (el hosted reinicia el proceso: el archivo es
    # solo respaldo cuando hay disco, P17), indexado por ruta resuelta.
    ruta_efectiva = ruta or _ruta_contadores()
    clave = str(ruta_efectiva)
    if clave in _MEM_CONTADORES:
        return copy.deepcopy(_MEM_CONTADORES[clave])
    try:
        datos = json.loads(ruta_efectiva.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = None
    if not isinstance(datos, dict):
        estado = _estado_contadores_vacio()
    else:
        estado = _estado_contadores_vacio()
        estado.update({k: datos.get(k, v) for k, v in estado.items()})
    _MEM_CONTADORES[clave] = copy.deepcopy(estado)
    return estado


def _guardar_contadores(estado: dict, ruta: Path | None = None) -> None:
    ruta = ruta or _ruta_contadores()
    _MEM_CONTADORES[str(ruta)] = copy.deepcopy(estado)
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # sin persistencia el conteo en memoria del proceso sigue valiendo


def _normalizar_contadores(estado: dict, ahora: datetime) -> dict:
    ventana = int(ahora.timestamp()) // 3600
    if estado.get("ventana_hora") != ventana:
        estado["ventana_hora"] = ventana
        estado["por_usuario"] = {}
    dia = ahora.date().isoformat()
    if estado.get("dia") != dia:
        estado["dia"] = dia
        estado["total_dia"] = 0
    return estado


def puede_llamar_modelo(config: ConfigLLM, usuario: str | None = None, ruta: Path | None = None) -> bool:
    """¿Hay presupuesto para otra llamada? (kill switch, circuito, topes)."""
    if config.kill_switch:
        return False
    if usuario is None:
        return True
    ahora = _ahora_qto()
    estado = _normalizar_contadores(_cargar_contadores(ruta), ahora)
    if estado.get("circuito_hasta", 0) > ahora.timestamp():
        return False
    if estado["por_usuario"].get(usuario, 0) >= config.max_calls_per_user_hour:
        return False
    if estado["total_dia"] >= config.max_calls_per_day:
        return False
    return True


def registrar_llamada_modelo(config: ConfigLLM, usuario: str | None = None, fallo_circuito: bool = False, ruta: Path | None = None) -> None:
    """Cuenta una llamada ya hecha; abre el cortacircuitos si aplica."""
    ahora = _ahora_qto()
    estado = _normalizar_contadores(_cargar_contadores(ruta), ahora)
    if usuario is not None:
        estado["por_usuario"][usuario] = estado["por_usuario"].get(usuario, 0) + 1
        estado["total_dia"] = estado.get("total_dia", 0) + 1
    if fallo_circuito:
        estado["circuito_hasta"] = ahora.timestamp() + 300
    _guardar_contadores(estado, ruta)


def es_fallo_circuito(error: Exception | None = None, latencia_ms: float | None = None) -> bool:
    """Saldo/límite (402, 429), tiempo agotado o respuesta > 6 s (P16 D2)."""
    if latencia_ms is not None and latencia_ms > 6000:
        return True
    if error is None:
        return False
    if isinstance(error, (ErrorTiempoLLM, TimeoutError, socket.timeout)):
        return True
    texto = str(error)
    return "402" in texto or "429" in texto


def _url_chat_completions(base_url: str) -> str:
    """URL final del endpoint, acepte la base con o sin ``/chat/completions``."""
    base = base_url.strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return f"{base}/chat/completions"


def _transporte_http(config: ConfigLLM, payload: dict, timeout: float) -> dict:
    """POST al proveedor con la biblioteca estándar. Único punto con red.

    Los errores se traducen a las excepciones del módulo sin incluir
    el cuerpo de la respuesta ni credenciales: un cuerpo de error del
    proveedor puede repetir datos, y aquí no se registra nada privado.
    """
    solicitud = urllib.request.Request(
        _url_chat_completions(config.base_url),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(solicitud, timeout=timeout) as respuesta:
            crudo = respuesta.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        raise ErrorRespuestaLLM(
            f"El proveedor del modelo respondió HTTP {error.code}."
        ) from None
    except (TimeoutError, socket.timeout):
        raise ErrorTiempoLLM("El proveedor del modelo tardó demasiado.") from None
    except urllib.error.URLError as error:
        if isinstance(error.reason, (TimeoutError, socket.timeout)):
            raise ErrorTiempoLLM("El proveedor del modelo tardó demasiado.") from None
        raise ErrorRespuestaLLM("No se pudo contactar al proveedor del modelo.") from None
    except OSError:
        raise ErrorRespuestaLLM("No se pudo contactar al proveedor del modelo.") from None

    try:
        datos = json.loads(crudo)
    except json.JSONDecodeError:
        raise ErrorRespuestaLLM("El proveedor del modelo no respondió JSON válido.") from None
    if not isinstance(datos, dict):
        raise ErrorRespuestaLLM("El proveedor del modelo no respondió JSON válido.")
    return datos


def _extraer_texto(respuesta: dict) -> str:
    """Extrae el texto del asistente de una respuesta chat-completions."""
    choices = respuesta.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ErrorRespuestaLLM("La respuesta del modelo no trajo choices.")
    mensaje = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(mensaje, dict):
        raise ErrorRespuestaLLM("La respuesta del modelo no trajo message.")
    contenido = mensaje.get("content")
    if isinstance(contenido, str):
        return contenido
    if isinstance(contenido, list):  # algunos proveedores devuelven partes
        partes = []
        for parte in contenido:
            if isinstance(parte, dict) and isinstance(
                parte.get("text") or parte.get("content"), str
            ):
                partes.append(parte.get("text") or parte.get("content"))
        if partes:
            return "".join(partes)
    raise ErrorRespuestaLLM("La respuesta del modelo no trajo texto.")


def _entero_o_none(valor: object) -> int | None:
    """Acepta solo enteros reales del proveedor; cualquier otra cosa es None."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return None


def llamar_modelo(
    mensajes: list[dict],
    timeout: float | None = None,
    *,
    transporte=None,
    config: ConfigLLM | None = None,
    modelo: str | None = None,
    max_tokens: int | None = None,
    reasoning_effort: str | None = None,
) -> dict:
    """Llama al modelo una vez y devuelve texto y métricas reales.

    Devuelve ``{texto, modelo, latencia_ms, tokens_por_seg,
    tokens_entrada, tokens_salida}``. Los tokens salen del campo
    ``usage`` de la respuesta (``prompt_tokens`` / ``completion_tokens``,
    incluidos los alias ``input_tokens`` / ``output_tokens`` de otros
    proveedores); si no vienen, quedan en ``None``. ``tokens_por_seg``
    es un cociente derivado de valores reales, o ``None`` si falta
    alguno.

    ``transporte`` permite inyectar un falso en pruebas: es una
    función ``(config, payload, timeout) -> dict`` con la forma de
    ``_transporte_http``. Sin inyección, se usa la red real.
    ``modelo``, ``max_tokens`` y ``reasoning_effort`` son opcionales
    y solo se incluyen en el payload si vienen (P11 Cambios 2 y 5).
    """
    config = config if config is not None else obtener_config()
    modelo_efectivo = modelo or config.model_id
    faltan = config.faltantes()
    if modelo_efectivo:
        # Hay modelo efectivo (directo, de parseo o liviano): no falta.
        faltan = [nombre for nombre in faltan if nombre != "LLM_MODEL_ID"]
    if faltan:
        raise ErrorConfiguracionLLM(
            "Falta configuración del modelo: " + ", ".join(faltan) + ". Revisa tu archivo .env."
        )
    if not mensajes:
        raise ValueError("La lista de mensajes no puede estar vacía.")

    timeout_efectivo = float(timeout) if timeout is not None else float(config.timeout_seconds)
    if timeout_efectivo <= 0:
        raise ValueError("El tiempo límite debe ser mayor que cero.")

    payload = {"model": modelo_efectivo, "messages": mensajes, "temperature": 0}
    if config.max_output_tokens and config.max_output_tokens > 0:
        max_tokens = (
            min(int(max_tokens), config.max_output_tokens)
            if max_tokens is not None
            else config.max_output_tokens
        )
    if max_tokens is not None:
        payload["max_tokens"] = int(max_tokens)
    if reasoning_effort is not None:
        esfuerzo = reasoning_effort
        # Nebius no acepta «minimal» en modelos instructivos (p. ej. Qwen3
        # Instruct): el equivalente válido es «none» (sin pensamiento).
        # SenseNova sí acepta «minimal» tal cual, como hasta ahora.
        if config.provider == "nebius" and esfuerzo == "minimal":
            esfuerzo = "none"
        payload["reasoning_effort"] = esfuerzo
    inicio = time.perf_counter()
    try:
        respuesta = (transporte or _transporte_http)(config, payload, timeout_efectivo)
    except ErrorLLM:
        raise
    except (TimeoutError, socket.timeout):
        raise ErrorTiempoLLM("El proveedor del modelo tardó demasiado.") from None
    except Exception:
        raise ErrorRespuestaLLM("El proveedor del modelo falló.") from None
    latencia_ms = round((time.perf_counter() - inicio) * 1000, 3)

    if not isinstance(respuesta, dict):
        raise ErrorRespuestaLLM("El proveedor del modelo no respondió un objeto JSON.")
    texto = _extraer_texto(respuesta)
    uso = respuesta.get("usage") if isinstance(respuesta.get("usage"), dict) else {}
    tokens_entrada = _entero_o_none(uso.get("prompt_tokens", uso.get("input_tokens")))
    tokens_salida = _entero_o_none(uso.get("completion_tokens", uso.get("output_tokens")))
    tokens_por_seg = None
    if tokens_salida is not None and latencia_ms > 0:
        tokens_por_seg = round(tokens_salida / (latencia_ms / 1000), 2)

    return {
        "texto": texto,
        "modelo": respuesta.get("model") or modelo_efectivo,
        "latencia_ms": latencia_ms,
        "tokens_por_seg": tokens_por_seg,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
    }


# ===== src/sazon/interprete.py (copia generada, sin imports internos) =====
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


import json
import math
import re
import time
from decimal import Decimal
from pathlib import Path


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


# ===== src/sazon/ui/estilos.py (copia generada, sin imports internos) =====
"""Estilos CSS de la pantalla (P04 y correcciones de usabilidad).

Todo el CSS y el HTML de burbujas y de la pizarra se arma aquí, en
funciones puras y probables sin levantar la aplicación. Los iconos
de este archivo son solo de presentación del frontend y hacen falta
para la identidad visual pedida: la bandera de Ecuador y el avatar
de la tienda se escriben con secuencias de escape para que el
archivo fuente no lleve los símbolos literales. El emoji de cada
categoría no está en el código: viene del dato ``categorias.json``
y lo pinta ``app.py``.

Correcciones aplicadas (segunda pasada de P04): etiquetas legibles
en modo oscuro, barra superior de desarrollo oculta, fondo cálido
con la ilustración de la tienda y velo, marco de teléfono con
avatar y barra de estado, y pizarra con marco de madera, tipografía
de tiza y cabecera de ofertas.
"""


import html

# Bandera de Ecuador (U+1F1E8 U+1F1EC) y avatar de tienda (U+1F3EA),
# solo para el encabezado del teléfono en el frontend.
BANDERA_ECUADOR = "\U0001F1EA\U0001F1E8"
AVATAR_TIENDA = "\U0001F3EA"

# Colores por tema: la lógica no conoce estos valores, solo el tema.
_TEMAS = {
    "light": {
        "fondo_app": "linear-gradient(160deg,#fff8e6,#fdeed3 55%,#f9e2bd)",
        "fondo_telefono": "#ece5dd",
        "burbuja_cliente": "#d9fdd3",
        "burbuja_tienda": "#ffffff",
        "texto": "#24301f",
        "borde": "#d8cfc0",
        "etiqueta": "#24301f",
        "velo": "rgba(72,44,8,0.30)",
        "panel": "rgba(255,250,235,0.76)",
        "input_fondo": "#ffffff",
        "input_texto": "#24301f",
        "input_borde": "#cfc3a5",
        "pildora_fondo": "rgba(255,255,255,.86)",
        "pildora_texto": "#24301f",
        "pildora_borde": "rgba(36,48,31,.30)",
    },
    "dark": {
        "fondo_app": "#111b21",
        "fondo_telefono": "#0b141a",
        "burbuja_cliente": "#005c4b",
        "burbuja_tienda": "#202c33",
        "texto": "#e9edef",
        "borde": "#2a3942",
        "etiqueta": "#e9edef",
        "velo": "rgba(0,0,0,0.58)",
        "panel": "rgba(8,14,12,0.74)",
        "input_fondo": "#202c33",
        "input_texto": "#e9edef",
        "input_borde": "#2a3942",
        "pildora_fondo": "rgba(0,0,0,.48)",
        "pildora_texto": "#e9edef",
        "pildora_borde": "rgba(233,237,239,.38)",
    },
}

# La pizarra es siempre de pizarrón oscuro con letras de tiza, en
# ambos temas: así se pidió en P04 y así se ve en las capturas.
PIZARRA_FONDO = "#1f2924"
PIZARRA_TIZA = "#f7f3df"
PIZARRA_DORADO = "#ffd97a"
MARCO_MADERA = "#6b4226"
MARCO_TELEFONO = "#17251f"

# Teléfono y pizarra comparten exactamente este alto (mismo tamaño en
# pantalla): el teléfono es una sola columna continua con marco
# propio y la pizarra desplaza su lista por dentro.
ALTO_PANEL = 660
ALTO_PANEL_PX = f"{ALTO_PANEL}px"

# Alto máximo del panel «Tu canasta» dentro del teléfono (desplaza por
# dentro si hay muchas líneas); ``app.py`` lo usa para repartir el
# alto del historial sin que el teléfono se corte.
ALTO_CANASTA_MAX = 124


def css_para_tema(tema: str, fondo_uri: str | None = None) -> str:
    """CSS completo de burbujas y pizarra para el tema dado.

    ``fondo_uri`` puede traer la ilustración de la tienda como imagen
    en ``data:`` (la lee ``app.py``); con velo oscuro o cálido según
    el tema, para que los textos sigan leyéndose encima. Sin imagen,
    el fondo es el degradado crema del tema claro.
    """
    if tema not in _TEMAS:
        raise ValueError("El tema debe ser 'light' o 'dark'.")
    c = _TEMAS[tema]
    fondo = (
        f'background-image:linear-gradient({c["velo"]},{c["velo"]}),url("{fondo_uri}");'
        "background-size:cover;background-position:center;background-attachment:fixed;"
        if fondo_uri
        else f'background-image:repeating-linear-gradient(45deg,rgba(120,72,20,.035) 0 6px,transparent 6px 12px),{c["fondo_app"]};'
    )
    return (
        "<style>"
        "@import url('https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Patrick+Hand&display=swap');"
        # Sin barra superior de desarrollo (Deploy / menú): prototipo fuera.
        'header[data-testid="stHeader"]{visibility:hidden;height:0;}'
        '[data-testid="stToolbar"],[data-testid="stDeployButton"],'
        '[data-testid="stStatusWidget"]{display:none !important;}'
        f'[data-testid="stAppViewContainer"]{{color:{c["texto"]};{fondo}}}'
        f'[data-testid="stMainBlockContainer"]{{padding-bottom:5rem;background:{c["panel"]};border-radius:18px;}}'
        # Etiquetas y títulos legibles en ambos temas (corrección modo oscuro).
        f'[data-testid="stAppViewContainer"] h1,[data-testid="stAppViewContainer"] h2,'
        f'[data-testid="stAppViewContainer"] h3,[data-testid="stWidgetLabel"] p,'
        f'[data-testid="stCheckbox"] label p,[data-testid="stTextInput"] label p,'
        f'[data-testid="stCaptionContainer"] p{{color:{c["etiqueta"]} !important;}}'
        f'[data-testid="stTextInput"] input{{background:{c["input_fondo"]} !important;'
        f'color:{c["input_texto"]} !important;border:1px solid {c["input_borde"]} !important;'
        "height:42px;font-size:1rem !important;}"
        "[data-testid=\"stTextInput\"] input::placeholder{color:#8a917f !important;}"
        # Caja de escritura del teléfono: letra grande y bien visible, con
        # lo que se escribe siempre a la vista (varias líneas visibles).
        f'[data-testid="stTextArea"] textarea{{background:{c["input_fondo"]} !important;'
        f'color:{c["input_texto"]} !important;border:1px solid {c["input_borde"]} !important;'
        "font-size:1rem !important;line-height:1.35 !important;"
        "border-radius:20px !important;padding:.55rem .9rem !important;}}"
        '[data-testid="stTextArea"] textarea::placeholder{color:#8a917f !important;}'
        # Píldoras tras textos sobre la foto (pie del carrito e interruptores):
        # se leen perfecto proyectados, en claro y en oscuro.
        f'[data-testid="stCaptionContainer"] p{{background:{c["pildora_fondo"]};'
        f'color:{c["pildora_texto"]} !important;border-radius:999px;'
        f'border:1px solid {c["pildora_borde"]};box-shadow:0 1px 4px rgba(0,0,0,.18);'
        "padding:.28rem .85rem;display:inline-block;}"
        f'[data-testid="stCheckbox"] p{{background:{c["pildora_fondo"]} !important;'
        f'color:{c["pildora_texto"]} !important;border-radius:999px;'
        f'border:1px solid {c["pildora_borde"]} !important;box-shadow:0 1px 4px rgba(0,0,0,.18);'
        "padding:.28rem .8rem;}"
        # El botón Enviar del formulario va blanco en ambos temas (texto oscuro).
        '[data-testid="stFormSubmitButton"] button{background:#ffffff !important;'
        "border:1px solid #cfc3a5 !important;height:42px;}"
        # Teléfono continuo: la columna entera lleva el marco (ver abajo);
        # encabezado, cuerpo, canasta y formulario van sin borde propio ni
        # huecos entre bloques, para que el teléfono nunca se vea cortado.
        ".sa-wa-header{box-sizing:border-box;background:#075e54;color:#ffffff;"
        "padding:.45rem .9rem .8rem;}"
        ".sa-status{display:flex;justify-content:space-between;align-items:center;"
        "font-size:.68rem;opacity:.9;padding:0 .3rem .35rem;letter-spacing:.08em;}"
        ".sa-notch{width:82px;height:15px;background:#0b141a;border-radius:999px;flex:none;}"
        ".sa-wa-title-row{display:flex;align-items:center;gap:.6rem;}"
        ".sa-back{font-size:1.6rem;line-height:1;opacity:.9;flex:none;}"
        ".sa-wa-icons{margin-left:auto;display:flex;gap:.65rem;align-items:center;"
        "font-size:.95rem;opacity:.95;flex:none;}"
        ".sa-avatar{width:38px;height:38px;border-radius:50%;background:#ffffff;"
        "display:flex;align-items:center;justify-content:center;font-size:1.15rem;flex:none;}"
        ".sa-wa-name{display:block;font-weight:700;line-height:1.2;font-size:1rem;}"
        ".sa-wa-sub{display:block;font-size:.75rem;opacity:.85;line-height:1.3;}"
        ".sa-wa-flag{font-size:1rem;flex:none;}"
        f".sa-wa-body{{box-sizing:border-box;background:{c['fondo_telefono']};"
        "background-image:radial-gradient(rgba(0,0,0,.05) 1px,transparent 1.4px);"
        "background-size:22px 22px;"
        "padding:.8rem;display:flex;flex-direction:column;gap:.5rem;"
        "overflow:visible;}"
        # La columna del teléfono como marco único: mismo alto que la
        # pizarra, esquinas redondeadas y bloques pegados sin huecos.
        'div[data-testid="stColumn"]:has(.sa-wa-header){box-sizing:border-box;'
        f"background:{c['fondo_telefono']};border:6px solid {MARCO_TELEFONO};"
        f"border-radius:34px;height:{ALTO_PANEL_PX};max-height:{ALTO_PANEL_PX};"
        "overflow:hidden;padding:0 !important;}"
        # Solo el bloque superior de la columna: los bloques anidados
        # (tarjeta de sugerencias, filas de botones) conservan su aire.
        'div[data-testid="stColumn"]:has(.sa-wa-header) > [data-testid="stVerticalBlock"]'
        "{gap:0 !important;}"
        'div[data-testid="stColumn"]:has(.sa-wa-header) > [data-testid="stVerticalBlock"]'
        ' > [data-testid="stElementContainer"]'
        "{margin:0 !important;}"
        f".sa-canasta{{box-sizing:border-box;background:{c['fondo_telefono']};"
        f"border-top:1px solid {c['borde']};color:{c['texto']};"
        f"max-height:{ALTO_CANASTA_MAX}px;overflow-y:auto;"
        "padding:.5rem .8rem;font-size:.92rem;line-height:1.35;}"
        ".sa-canasta-titulo{font-weight:700;margin-bottom:.2rem;}"
        ".sa-insignia{font-size:.72rem;text-align:center;opacity:.85;"
        f"color:{c['texto']};min-height:1.4rem;padding:.15rem .5rem;}}"
        ".sa-canasta-total{font-weight:700;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body){scrollbar-width:thin;'
        "scrollbar-color:#1f7a4c transparent;border:none !important;"
        "box-shadow:none !important;background:transparent;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar{width:9px;}'
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar-thumb'
        "{background:#1f7a4c;border-radius:999px;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar-track'
        "{background:transparent;}"
        '[data-testid="stForm"]{box-sizing:border-box;margin:0;'
        f"background:{c['fondo_telefono']};border:none;border-top:1px solid {c['borde']};"
        "padding:.4rem .7rem .4rem;}"
        ".sa-bubble{max-width:82%;padding:.55rem .75rem;border-radius:12px;"
        f"font-size:.95rem;line-height:1.35;color:{c['texto']};"
        "box-shadow:0 1px 2px rgba(0,0,0,.18);white-space:normal;}"
        f".sa-client{{align-self:flex-end;background:{c['burbuja_cliente']};"
        "border-bottom-right-radius:2px;}"
        f".sa-store{{align-self:flex-start;background:{c['burbuja_tienda']};"
        "border-bottom-left-radius:2px;}"
        # Pizarra de madera con tipografía de tiza.
        ".sa-board-title{box-sizing:border-box;background:transparent;"
        f"color:{PIZARRA_TIZA};border-radius:12px;"
        "padding:.4rem .9rem .1rem;text-align:center;"
        "font-family:'Kalam','Patrick Hand',cursive;font-size:1.65rem;font-weight:700;"
        "letter-spacing:.06em;line-height:1.1;}"
        f".sa-board-sub{{background:transparent;color:{PIZARRA_DORADO};text-align:center;"
        "font-family:'Patrick Hand','Kalam',cursive;font-size:1rem;letter-spacing:.12em;"
        "padding:0 .9rem .7rem;}"
        # La columna derecha entera es la pizarra física: título, buscador y
        # categorías dentro del mismo marco de madera continuo.
        'div[data-testid="stColumn"]:has(.sa-board-title){box-sizing:border-box;'
        f"background:{PIZARRA_FONDO};border:8px solid {MARCO_MADERA};border-radius:18px;"
        f"padding:1rem 1rem 1.1rem;height:{ALTO_PANEL_PX};max-height:{ALTO_PANEL_PX};"
        "overflow-y:auto;"
        "scrollbar-width:thin;scrollbar-color:#8a5a33 transparent;}"
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar{width:11px;}'
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar-thumb'
        f"{{background:{MARCO_MADERA};border-radius:999px;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar-track'
        "{background:transparent;}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stWidgetLabel"] p'
        f"{{color:{PIZARRA_TIZA} !important;font-family:'Patrick Hand','Kalam',cursive;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stTextInput"] input'
        f"{{background:#16211a !important;color:{PIZARRA_TIZA} !important;"
        f"border:1px solid {PIZARRA_DORADO} !important;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stTextInput"] input::placeholder'
        "{color:#9db3a4 !important;}"
        '[data-testid="stExpander"]:has(.sa-board-row){background:#16211a;'
        "border:none;border-radius:12px;margin-bottom:.65rem;}"
        f'[data-testid="stExpander"]:has(.sa-board-row) summary{{background:transparent;'
        f"color:{PIZARRA_TIZA};border-radius:10px 10px 0 0;}}"
        f'[data-testid="stExpander"]:has(.sa-board-row) summary p{{color:{PIZARRA_TIZA} !important;'
        "font-family:'Patrick Hand','Kalam',cursive;font-size:1.05rem;}"
        # Botones secundarios y de formulario (blancos en ambos temas): texto oscuro siempre.
        '[data-testid="stBaseButton-secondary"] p,[data-testid="stBaseButton-secondary"] span,'
        '[data-testid="stFormSubmitButton"] p,[data-testid="stFormSubmitButton"] span'
        '{color:#24301f !important;}'
        f".sa-board-row{{background:{PIZARRA_FONDO};color:{PIZARRA_TIZA};"
        "display:flex;align-items:baseline;gap:.6rem;padding:.45rem .9rem;"
        "border-bottom:1px dotted rgba(247,243,223,.45);font-size:1.02rem;"
        "font-family:'Patrick Hand','Kalam',cursive;}"
        f".sa-board-row .sa-dots{{flex:1;border-bottom:2px dotted {PIZARRA_DORADO};"
        "opacity:.75;min-width:1.2rem;}"
        ".sa-board-row small{opacity:.8;}"
        ".sa-board-row .sa-mini{font-size:1rem;margin-right:.35rem;}"
        f".sa-board-row .sa-mayoreo{{color:{PIZARRA_DORADO};font-size:.88rem;display:block;}}"
        f".sa-board-row b{{color:{PIZARRA_TIZA};}}"
        # Tarjeta de venta sugerida: crema casi opaca, texto siempre oscuro.
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo)'
        "{background:rgba(255,255,255,.88);border:1px solid #e7dbc0;border-radius:12px;"
        "padding:12px;box-sizing:border-box;}"
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) li'
        "{color:#24301f !important;}"
        ".sa-sugerida-titulo{color:#24301f;font-weight:700;margin-bottom:.4rem;}"
        # El contenedor del chat también envuelve a la tarjeta sugerida:
        # se le quita el fondo crema para que no pinte todo el historial.
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-wa-body)'
        "{background:transparent !important;border:none !important;"
        "padding:0 !important;box-shadow:none !important;}"
        # Botón secundario discreto por defecto (Limpiar carro):
        # transparente, borde fino y texto rojo suave; no compite con pagar.
        'button[data-testid="stBaseButton-secondary"]{background:transparent !important;'
        "border:1px solid #b7a583 !important;box-shadow:none !important;min-height:0;}"
        'button[data-testid="stBaseButton-secondary"] p{color:#a35a5a !important;font-weight:600;}'
        # "+ Agregar" de pizarra y de sugerencias: verde esmeralda, letra blanca.
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"],'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"]'
        "{background:#1f7a4c !important;border-color:#1f7a4c !important;}"
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"] p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"] p{color:#ffffff !important;font-weight:700;}'
        # El rótulo «+ Agregar» / «✓ Agregado» se lee entero, sin truncarse.
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"] p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"] p{font-size:.88rem !important;white-space:nowrap;}'
        "</style>"
    )


def burbuja_html(rol: str, texto: str) -> str:
    """HTML escapado de una burbuja: cliente a la derecha, tienda a la izquierda."""
    if rol not in ("cliente", "tienda"):
        raise ValueError("El rol de la burbuja debe ser 'cliente' o 'tienda'.")
    clase = "sa-client" if rol == "cliente" else "sa-store"
    contenido = html.escape(str(texto)).replace("\n", "<br>")
    return f'<div class="sa-bubble {clase}">{contenido}</div>'


def cuerpo_telefono_html(mensajes: list[dict]) -> str:
    """El cuerpo del teléfono con todas las burbujas en un solo bloque.

    Va en un solo ``st.markdown`` para que el flex column ordene
    cliente a la derecha y tienda a la izquierda.
    """
    burbujas = "".join(burbuja_html(m["rol"], m["texto"]) for m in mensajes)
    return f'<div class="sa-wa-body">{burbujas}</div>'


def canasta_html(titulo: str, lineas: list[str], total_texto: str = "", vacia_texto: str = "") -> str:
    """Panel «Tu canasta» dentro del teléfono: líneas que van sumando y total.

    Sin líneas muestra ``vacia_texto``; con líneas, cada una escapada y
    el total en negrita al final. El alto lo capa ``.sa-canasta``.
    """
    if lineas:
        cuerpo = "".join(f"<div>{html.escape(linea)}</div>" for linea in lineas)
        total = (
            f'<div class="sa-canasta-total">{html.escape(total_texto)}</div>' if total_texto else ""
        )
    else:
        cuerpo = f"<div>{html.escape(vacia_texto)}</div>"
        total = ""
    return (
        '<div class="sa-canasta">'
        f'<div class="sa-canasta-titulo">{html.escape(titulo)}:</div>'
        f"{cuerpo}{total}"
        "</div>"
    )


def cabecera_telefono_html(titulo: str, subtitulo: str = "") -> str:
    """Encabezado del teléfono: barra de estado, avatar, nombre y bandera."""
    subtitulo_html = (
        f'<div class="sa-wa-sub">{html.escape(subtitulo)}</div>' if subtitulo else ""
    )
    return (
        '<div class="sa-wa-header">'
        '<div class="sa-status"><span>9:41</span><span class="sa-notch"></span>'
        "<span>5G ▂▄▆█</span></div>"
        '<div class="sa-wa-title-row">'
        '<span class="sa-back">‹</span>'
        f'<span class="sa-avatar">{AVATAR_TIENDA}</span>'
        f'<span><span class="sa-wa-name">{html.escape(titulo)}</span>{subtitulo_html}</span>'
        '<span class="sa-wa-icons"><span>☎</span><span>⋮</span></span>'
        f'<span class="sa-wa-flag">{BANDERA_ECUADOR}</span>'
        "</div>"
        "</div>"
    )


def fila_pizarra_html(
    nombre: str,
    presentacion: str,
    precio_texto: str,
    mayoreo_texto: str | None,
    emoji_categoria: str = "",
) -> str:
    """Una fila de la pizarra: icono de categoría, nombre, puntos de tiza y precio."""
    mayoreo = (
        f'<span class="sa-mayoreo">{html.escape(mayoreo_texto)}</span>' if mayoreo_texto else ""
    )
    mini_icono = (
        f'<span class="sa-mini">{html.escape(emoji_categoria)}</span>' if emoji_categoria else ""
    )
    return (
        '<div class="sa-board-row">'
        f"<span>{mini_icono}{html.escape(nombre)} <small>({html.escape(presentacion)})</small>{mayoreo}</span>"
        '<span class="sa-dots"></span>'
        f"<b>{html.escape(precio_texto)}</b>"
        "</div>"
    )


def titulo_pizarra_html(titulo: str, subtitulo: str = "") -> str:
    """Cabecera de la pizarra: título de ofertas y subtítulo, en marco de madera."""
    subtitulo_html = (
        f'<div class="sa-board-sub">{html.escape(subtitulo)}</div>' if subtitulo else ""
    )
    return (
        f'<div class="sa-board-title">{html.escape(titulo)}</div>{subtitulo_html}'
    )


# ===== src/sazon/ui/logica.py (copia generada, sin imports internos) =====
"""Lógica pura de la pantalla (P04), sin Streamlit.

Convierte mensajes del cliente en respuestas de la tienda usando el
núcleo (P01 a P03), arma las burbujas de la confirmación de compra y
prepara los datos de la pizarra de precios y del panel de
rendimiento. Todo texto visible y todo monto salen de aquí o del
catálogo: la pantalla solo pinta.
"""


import re
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.parse import quote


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


# ===== agent/manejador.py (copia generada, sin imports internos) =====
"""Manejador local del agente (P05): del texto del chat a la respuesta.

Puerta fina, sin lógica de negocio propia: interpreta el pedido con
el núcleo de P03, arma el carrito con P01, calcula el total y la
receta con P02, y responde en un solo mensaje. El plazo duro es de
15 segundos; pasado o ante cualquier fallo del modelo, manda el
respaldo sin IA.

Sin estado entre mensajes: cada mensaje es un pedido nuevo. El
protocolo (acuse, sobres, sesión) vive en ``agent.py``; aquí solo
entra texto y sale texto, así se prueba localmente sin red.
"""


import hashlib
import time
from dataclasses import dataclass, field
from decimal import Decimal


PLAZO_DEFAULT_SEGUNDOS = 12.0

# Palabras típicas de un pedido en inglés, para elegir el idioma si
# el llamador no lo indica. Con una sola coincidencia no basta.
_PALABRAS_INGLES = {
    "the",
    "please",
    "order",
    "want",
    "need",
    "how",
    "much",
    "price",
    "buy",
    "rice",
    "cumin",
}

_NO_ENTENDIDO = {
    "es": "No encontré: ",
    "en": "I couldn't find: ",
}


@dataclass
class ResultadoAgente:
    """La respuesta lista para enviar por el protocolo de chat."""

    respuesta: str
    modo: str = "plantilla"  # reglas | modelo | respaldo | plantilla
    metricas: dict | None = None
    tiempo_ms: float = 0.0
    items: list[dict] = field(default_factory=list)
    total: Decimal | None = None
    receta_id: str | None = None
    no_entendidos: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    avisos_similares: list[dict] = field(default_factory=list)


def detectar_idioma(texto: str) -> str:
    """Español salvo que el texto traiga al menos dos palabras de pedido en inglés.

    Un saludo corto en inglés («hello», «hi there») también cuenta como
    inglés, para que la bienvenida salga traducida desde el primer mensaje.
    """
    normalizado = normalizar(texto or "")
    if normalizado in {"hello", "hi", "hey", "hello please", "hi there"}:
        return "en"
    tokens = set(normalizado.split())
    return "en" if len(tokens & _PALABRAS_INGLES) >= 2 else "es"


def procesar_mensaje(
    texto: str,
    catalogo: Catalogo,
    *,
    idioma: str | None = None,
    plazo_segundos: float = PLAZO_DEFAULT_SEGUNDOS,
    sesion: dict | None = None,
    remitente: str | None = None,
    **kwargs_interpretar,
) -> ResultadoAgente:
    """Procesa un mensaje del chat y devuelve la respuesta completa.

    ``kwargs_interpretar`` (``config``, ``transporte``, ``llamador``)
    se pasa tal cual a la interpretación de P03, para inyectar un
    modelo falso en pruebas. El texto final, con pedido válido, lo
    arma la plantilla verificada de P03 sobre los datos de P02: en
    el agente no hay una segunda llamada al modelo para redactar,
    así el mensaje sale en una sola pasada y dentro del plazo.
    """
    inicio = time.perf_counter()

    def cerrar(respuesta: str, **extra) -> ResultadoAgente:
        tiempo_ms = round((time.perf_counter() - inicio) * 1000, 3)
        return ResultadoAgente(respuesta=respuesta, tiempo_ms=tiempo_ms, **extra)

    limpio = str(texto or "").strip()
    idioma_efectivo = idioma or detectar_idioma(limpio)
    if idioma_efectivo not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    def cerrar(respuesta: str, **extra) -> ResultadoAgente:
        # Insignia del modelo al final de cada respuesta (P12 B4), con
        # los valores reales de la llamada o «reglas (sin modelo)».
        # El `$` se escapa solo en este canal (ASI:One lo lee como
        # fórmula matemática); la pantalla Streamlit no cambia (P18).
        tiempo_ms = round((time.perf_counter() - inicio) * 1000, 3)
        insignia = texto_insignia_modelo(
            extra.get("metricas"),
            modo=extra.get("modo", "plantilla"),
            idioma=idioma_efectivo,
        )
        if respuesta:
            respuesta = respuesta.replace("$", "\\$")
            respuesta = f"{respuesta}\n{insignia}"
        return ResultadoAgente(respuesta=respuesta, tiempo_ms=tiempo_ms, **extra)

    if not limpio:
        return cerrar(MENSAJE_BIENVENIDA[idioma_efectivo], modo="plantilla")

    # Persona para los límites de gasto (P16 Parte D): por remitente
    # (hash, sin guardar la dirección cruda) o por sesión sin remitente.
    clave_usuario = (
        "agente-" + hashlib.sha256(str(remitente).encode("utf-8")).hexdigest()[:12]
        if remitente
        else (sesion.get("usuario_modelo") if sesion else None)
    )
    if sesion is not None and clave_usuario and "usuario_modelo" not in sesion:
        sesion["usuario_modelo"] = clave_usuario

    # Con sesión (P16): conversación con memoria por remitente delegada
    # a la misma lógica de la pantalla (máx. 1 llamada por mensaje).
    if sesion is not None:
        restante_sesion = max(plazo_segundos - (time.perf_counter() - inicio), 0.0)
        historial = sesion.setdefault("historial", [])
        resultado = procesar_texto(
            limpio,
            catalogo,
            sesion.get("carrito") or crear_carrito(catalogo),
            idioma_efectivo,
            esperando_confirmacion=bool(sesion.get("esperando_confirmacion")),
            producto_pendiente_id=sesion.get("producto_pendiente_id"),
            aviso_pendiente=sesion.get("aviso_pendiente"),
            n_turno=len(historial),
            ultimo_producto_id=sesion.get("ultimo_producto_id"),
            usuario_modelo=clave_usuario,
            plazo_segundos=restante_sesion,
            **kwargs_interpretar,
        )
        sesion["carrito"] = resultado.carrito
        sesion["producto_pendiente_id"] = resultado.sugerencia_pendiente_id
        sesion["aviso_pendiente"] = resultado.aviso_pendiente
        sesion["esperando_confirmacion"] = resultado.esperando_confirmacion
        if resultado.items_agregados:
            sesion["ultimo_producto_id"] = resultado.items_agregados[-1]["producto_id"]
        elif resultado.sugerencia_pendiente_id:
            sesion["ultimo_producto_id"] = resultado.sugerencia_pendiente_id
        historial.append(limpio)
        del historial[:-6]
        respuesta = (
            "\n\n".join(resultado.burbujas) if resultado.burbujas else resultado.respuesta_tienda
        )
        metricas_final = resultado.metricas
        modo_final = resultado.modo
        if resultado.datos_confirmacion is not None and not metricas_final:
            detalle = redactar_respuesta_detallada(
                resultado.datos_confirmacion,
                idioma_efectivo,
                plazo_segundos=min(6.0, max(restante_sesion, 0.0)),
                llamador=kwargs_interpretar.get("llamador"),
                catalogo=catalogo,
                usuario_modelo=clave_usuario,
            )
            if detalle.get("modo") == "modelo":
                frase = str(detalle["texto"]).split("\n\n")[0].strip()
                if frase:
                    respuesta = f"{frase}\n\n{respuesta}"
                    metricas_final = detalle.get("metricas")
                    modo_final = "modelo"
        total_sesion = resumen(catalogo, resultado.carrito)["total"] if resultado.carrito else None
        return cerrar(
            respuesta,
            modo=modo_final,
            metricas=metricas_final,
            items=list(resultado.items_agregados),
            total=total_sesion,
            receta_id=(
                (resultado.datos_confirmacion or {}).get("receta", {}).get("id")
                if resultado.datos_confirmacion
                else None
            ),
            no_entendidos=list(resultado.no_entendidos),
            errores=list(resultado.errores),
        )

    # Sin sesión (legado): lista pegada con el mismo formato de pantalla.
    if es_lista(limpio):
        restante_lista = max(plazo_segundos - (time.perf_counter() - inicio), 0.0)
        r_lista = procesar_lista(
            limpio,
            catalogo,
            crear_carrito(catalogo),
            idioma_efectivo,
            plazo_modelo_segundos=restante_lista,
            usuario_modelo=clave_usuario,
            **{
                k: kwargs_interpretar[k]
                for k in ("llamador", "config", "transporte")
                if k in kwargs_interpretar
            },
        )
        return cerrar(
            r_lista.respuesta_tienda,
            modo=r_lista.modo,
            metricas=r_lista.metricas,
            items=list(r_lista.items_agregados),
            total=(resumen(catalogo, r_lista.carrito)["total"] if r_lista.items_agregados else None),
            no_entendidos=list(r_lista.no_entendidos),
        )

    # Mensaje mixto pedido + «¿para qué se usa X?» (igual que en pantalla):
    # la orden va sin la pregunta y la respuesta la lleva anexada.
    orden_sin_pregunta, producto_uso = extraer_pregunta_uso(limpio)
    nota_uso = None
    if producto_uso is not None and orden_sin_pregunta.strip():
        nota_uso = responder_plantilla(
            f"¿Para qué sirve {producto_uso}?", catalogo, idioma_efectivo
        )
        limpio = orden_sin_pregunta

    restante = plazo_segundos - (time.perf_counter() - inicio)
    atendido = atender_mensaje(
        limpio,
        catalogo,
        idioma_efectivo,
        plazo_segundos=max(restante, 0.0),
        usuario_modelo=clave_usuario,
        **kwargs_interpretar,
    )

    if atendido["tipo"] == "respuesta":
        return cerrar(atendido["texto"], modo="plantilla")

    armado = armar_carrito(catalogo, atendido["items"])
    errores = [error["error"] for error in armado["errores"]]
    ids_con_error = {error["producto_id"] for error in armado["errores"]}
    items_ok = [
        item for item in atendido["items"] if item["producto_id"] not in ids_con_error
    ]

    if not items_ok:
        if errores:
            respuesta = "\n".join(
                mensaje_error_localizado(error, idioma_efectivo) for error in errores
            )
        elif atendido["no_entendidos"]:
            respuesta = mensaje_error_localizado(ERR_PRODUCTO, idioma_efectivo)
        else:
            respuesta = MENSAJE_BIENVENIDA[idioma_efectivo]
        if nota_uso:
            respuesta += f"\n{nota_uso}"
        if atendido.get("preguntas"):
            # Pregunta única por unidad dudosa, sin agregar (P18 Arreglo 6):
            # manda sobre el error genérico cuando fue lo único entendido.
            respuesta = "\n".join(
                formatear_pregunta_cantidad(p, catalogo, idioma_efectivo)
                for p in atendido["preguntas"]
            )
        return cerrar(
            respuesta,
            modo=atendido["modo"],
            metricas=atendido["metricas"],
            items=[],
            no_entendidos=list(atendido["no_entendidos"]),
            errores=errores,
        )

    datos = confirmar_compra(catalogo, armado["carrito"], idioma_efectivo)
    # Máximo una llamada por mensaje (P16 Parte C/D): si la interpretación
    # ya usó el modelo, la frase no llama otra vez y manda la plantilla.
    if atendido.get("metricas"):
        detalle_redaccion = {
            "texto": redactar_plantilla(datos, idioma_efectivo),
            "modo": "plantilla",
            "metricas": None,
        }
    else:
        # Con redacción por modelo configurada (Nebius con clave), la frase
        # de apertura verificada encabeza la plantilla; si no, plantilla sola.
        detalle_redaccion = redactar_respuesta_detallada(
            datos,
            idioma_efectivo,
            plazo_segundos=max(plazo_segundos - (time.perf_counter() - inicio), 0.0),
            llamador=kwargs_interpretar.get("llamador"),
            catalogo=catalogo,
            usuario_modelo=clave_usuario,
        )
    respuesta = detalle_redaccion["texto"]
    metricas_redaccion = detalle_redaccion.get("metricas")
    for aviso in atendido.get("avisos_similares", []):
        respuesta += "\n" + formatear_aviso_similar(aviso, idioma_efectivo)
    for linea_correccion in formatear_correcciones(
        atendido.get("correcciones_ortograficas", []), idioma_efectivo
    ):
        respuesta += "\n" + linea_correccion
    for conversion in atendido.get("conversiones", []):
        respuesta += "\n" + conversion
    for pregunta in atendido.get("preguntas", []):
        respuesta += "\n" + formatear_pregunta_cantidad(pregunta, catalogo, idioma_efectivo)
    if errores:
        respuesta += "\n" + "\n".join(
            mensaje_error_localizado(error, idioma_efectivo) for error in errores
        )
    if atendido["no_entendidos"]:
        desconocidos = ", ".join(str(x) for x in atendido["no_entendidos"])
        respuesta += f"\n{_NO_ENTENDIDO[idioma_efectivo]}{desconocidos}."
    if nota_uso:
        respuesta += f"\n{nota_uso}"

    receta = datos.get("receta") or {}
    return cerrar(
        respuesta,
        modo=(
            "modelo"
            if detalle_redaccion.get("modo") == "modelo"
            else atendido["modo"]
        ),
        metricas=atendido["metricas"] or metricas_redaccion,
        items=list(items_ok),
        total=datos["total"],
        receta_id=receta.get("id"),
        no_entendidos=list(atendido["no_entendidos"]),
        errores=errores,
        avisos_similares=list(atendido.get("avisos_similares", [])),
    )


# ===== sazon/datos_cargados.py (datos generados desde data/raw/*.json) =====
"""Datos del catalogo como modulos Python (generado por scripts/build_hosted.py).

No editar a mano: se regenera desde data/raw/*.json con el mismo contenido.
"""

PRODUCTOS_JSON = '{\n  "tienda": "SaborAndino",\n  "pais": "Ecuador",\n  "moneda": "USD",\n  "actualizado": "2026-12-18",\n  "regla_mayoreo": "precio_mayor es el TOTAL a pagar por cantidad_mayor unidades (no es precio por unidad).",\n  "nota": "Precios referenciales de tienda de barrio (USD). Demo para hackathon.",\n  "productos": [\n    {\n      "id": "viv_001",\n      "nombre": "Arroz blanco (grano largo)",\n      "categoria": "viveres",\n      "presentacion": "Libra (454 g)",\n      "descripcion": "Grano largo, rendidor y suelto. Base del almuerzo ecuatoriano y del arroz navideño.",\n      "precio_unitario": 0.60,\n      "precio_mayor": 5.50,\n      "cantidad_mayor": 10,\n      "stock": 200,\n      "alergenos": [],\n      "tags": ["básico", "arroz", "acompañamiento"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_009"]\n    },\n    {\n      "id": "viv_002",\n      "nombre": "Arroz blanco (saco 2 kg)",\n      "categoria": "viveres",\n      "presentacion": "Saco 2 kg",\n      "descripcion": "Presentación familiar empacada. Ideal para surtir la despensa en fiestas.",\n      "precio_unitario": 3.60,\n      "precio_mayor": 16.50,\n      "cantidad_mayor": 5,\n      "stock": 60,\n      "alergenos": [],\n      "tags": ["arroz", "despensa", "familiar"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001"]\n    },\n    {\n      "id": "viv_003",\n      "nombre": "Arroz blanco (saco 5 kg)",\n      "categoria": "viveres",\n      "presentacion": "Saco 5 kg",\n      "descripcion": "Presentación mayorista para eventos y cenas grandes. Máximo rendimiento.",\n      "precio_unitario": 8.50,\n      "precio_mayor": 24.00,\n      "cantidad_mayor": 3,\n      "stock": 40,\n      "alergenos": [],\n      "tags": ["arroz", "mayoreo", "eventos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001"]\n    },\n    {\n      "id": "viv_004",\n      "nombre": "Azúcar blanca",\n      "categoria": "viveres",\n      "presentacion": "Funda 1 kg",\n      "descripcion": "Azúcar blanca refinada. Endulza postres, pristiños, rompopo y bebidas.",\n      "precio_unitario": 1.30,\n      "precio_mayor": 11.50,\n      "cantidad_mayor": 10,\n      "stock": 120,\n      "alergenos": [],\n      "tags": ["dulce", "postres", "básico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_005", "rec_006", "rec_009", "rec_014"]\n    },\n    {\n      "id": "viv_005",\n      "nombre": "Aceite vegetal",\n      "categoria": "viveres",\n      "presentacion": "Botella 1 L",\n      "descripcion": "Aceite vegetal neutro para sofreír, freír y hornear. Esencial en toda cocina.",\n      "precio_unitario": 1.85,\n      "precio_mayor": 10.20,\n      "cantidad_mayor": 6,\n      "stock": 90,\n      "alergenos": [],\n      "tags": ["cocina", "fritura", "básico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_002", "rec_004", "rec_006", "rec_007", "rec_008", "rec_010", "rec_012", "rec_015"]\n    },\n    {\n      "id": "viv_006",\n      "nombre": "Huevos (cubeta)",\n      "categoria": "viveres",\n      "presentacion": "Cubeta 30 unidades",\n      "descripcion": "Huevos frescos medianos/grandes. Para masas, rompopo, albóndigas y frituras.",\n      "precio_unitario": 4.00,\n      "precio_mayor": 18.50,\n      "cantidad_mayor": 5,\n      "stock": 50,\n      "alergenos": ["huevo"],\n      "tags": ["proteína", "masas", "básico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_005", "rec_006", "rec_015"]\n    },\n    {\n      "id": "viv_007",\n      "nombre": "Leche entera",\n      "categoria": "viveres",\n      "presentacion": "Funda/cartón 1 L",\n      "descripcion": "Leche entera UHT. Base del rompopo, arroz con leche y postres cremosos.",\n      "precio_unitario": 1.00,\n      "precio_mayor": 10.80,\n      "cantidad_mayor": 12,\n      "stock": 100,\n      "alergenos": ["lácteos"],\n      "tags": ["lácteo", "postres", "bebidas"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_005", "rec_009"]\n    },\n    {\n      "id": "viv_008",\n      "nombre": "Lenteja",\n      "categoria": "viveres",\n      "presentacion": "Libra (454 g)",\n      "descripcion": "Lenteja seca seleccionada. Tradición de Año Nuevo: comer lentejas para la abundancia.",\n      "precio_unitario": 0.95,\n      "precio_mayor": 8.50,\n      "cantidad_mayor": 10,\n      "stock": 80,\n      "alergenos": [],\n      "tags": ["grano", "menestra", "año nuevo", "tradición"],\n      "fiestas": ["año_nuevo", "navidad"],\n      "recetas": ["rec_008"]\n    },\n    {\n      "id": "viv_009",\n      "nombre": "Fréjol",\n      "categoria": "viveres",\n      "presentacion": "Libra (454 g)",\n      "descripcion": "Fréjol seco de grano entero. Perfecto para menestras caseras y guisos.",\n      "precio_unitario": 1.10,\n      "precio_mayor": 9.90,\n      "cantidad_mayor": 10,\n      "stock": 70,\n      "alergenos": [],\n      "tags": ["grano", "menestra", "guisos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_012"]\n    },\n    {\n      "id": "viv_010",\n      "nombre": "Harina de trigo",\n      "categoria": "viveres",\n      "presentacion": "Libra (454 g)",\n      "descripcion": "Harina de trigo todo uso. Para pristiños, buñuelos y espesar salsas.",\n      "precio_unitario": 0.50,\n      "precio_mayor": 4.50,\n      "cantidad_mayor": 10,\n      "stock": 90,\n      "alergenos": ["gluten"],\n      "tags": ["masas", "postres", "básico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_006", "rec_015"]\n    },\n    {\n      "id": "esp_001",\n      "nombre": "Comino molido",\n      "categoria": "especias",\n      "presentacion": "Funda 50 g",\n      "descripcion": "Comino 100% puro, molido fino. Aroma cálido; clave en guisos, arroces y carnes.",\n      "precio_unitario": 0.60,\n      "precio_mayor": 5.00,\n      "cantidad_mayor": 10,\n      "stock": 150,\n      "alergenos": [],\n      "tags": ["guisos", "arroz", "carnes", "tradicional"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_002", "rec_003", "rec_007", "rec_008", "rec_010", "rec_012", "rec_015"]\n    },\n    {\n      "id": "esp_002",\n      "nombre": "Comino molido (funda grande)",\n      "categoria": "especias",\n      "presentacion": "Funda 200 g",\n      "descripcion": "Mismo comino puro en presentación grande. Rinde más para cocinar en cantidad en fiestas.",\n      "precio_unitario": 1.75,\n      "precio_mayor": 9.60,\n      "cantidad_mayor": 6,\n      "stock": 60,\n      "alergenos": [],\n      "tags": ["guisos", "mayoreo", "carnes"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_003", "rec_007", "rec_008"]\n    },\n    {\n      "id": "esp_003",\n      "nombre": "Pimienta negra molida",\n      "categoria": "especias",\n      "presentacion": "Frasco/sobre 50 g",\n      "descripcion": "Pimienta negra molida, picor aromático. Realza carnes, salsas y estofados.",\n      "precio_unitario": 0.70,\n      "precio_mayor": 6.00,\n      "cantidad_mayor": 10,\n      "stock": 120,\n      "alergenos": [],\n      "tags": ["carnes", "salsas", "picante suave"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_010", "rec_011", "rec_016"]\n    },\n    {\n      "id": "esp_004",\n      "nombre": "Ajo en polvo",\n      "categoria": "especias",\n      "presentacion": "Doypack 200 g",\n      "descripcion": "Ajo deshidratado molido. Sabor intenso sin pelar dientes; práctico para sazonar.",\n      "precio_unitario": 1.05,\n      "precio_mayor": 5.70,\n      "cantidad_mayor": 6,\n      "stock": 100,\n      "alergenos": [],\n      "tags": ["sazonador", "carnes", "guisos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_003", "rec_007", "rec_008", "rec_010", "rec_011", "rec_012", "rec_013", "rec_015", "rec_016"]\n    },\n    {\n      "id": "esp_005",\n      "nombre": "Ajo en polvo (funda comercial)",\n      "categoria": "especias",\n      "presentacion": "Funda 500 g",\n      "descripcion": "Presentación comercial para restaurantes y eventos. Máximo rendimiento por dólar.",\n      "precio_unitario": 4.40,\n      "precio_mayor": 16.80,\n      "cantidad_mayor": 4,\n      "stock": 30,\n      "alergenos": [],\n      "tags": ["sazonador", "mayoreo", "eventos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_003", "rec_007", "rec_008"]\n    },\n    {\n      "id": "esp_006",\n      "nombre": "Achiote en pepa (entero)",\n      "categoria": "especias",\n      "presentacion": "Funda 75 g",\n      "descripcion": "Semilla de achiote entera para hacer aceite de color. Da el amarillo clásico al arroz y guisos.",\n      "precio_unitario": 0.65,\n      "precio_mayor": 5.50,\n      "cantidad_mayor": 10,\n      "stock": 110,\n      "alergenos": [],\n      "tags": ["color natural", "arroz", "tradicional"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_002", "rec_007", "rec_008", "rec_012"]\n    },\n    {\n      "id": "esp_007",\n      "nombre": "Achiote líquido / pasta",\n      "categoria": "especias",\n      "presentacion": "Botella 500 ml",\n      "descripcion": "Achiote listo para usar: color y sabor sin preparar aceite. Ahorra tiempo en cocina.",\n      "precio_unitario": 1.50,\n      "precio_mayor": 8.40,\n      "cantidad_mayor": 6,\n      "stock": 70,\n      "alergenos": [],\n      "tags": ["color natural", "práctico", "guisos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_002", "rec_007", "rec_012"]\n    },\n    {\n      "id": "esp_008",\n      "nombre": "Aliño completo (licuado)",\n      "categoria": "especias",\n      "presentacion": "Botella 500 g",\n      "descripcion": "Mezcla licuada de ajo, cebolla y especias. El sazonador criollo todo-en-uno.",\n      "precio_unitario": 1.10,\n      "precio_mayor": 6.00,\n      "cantidad_mayor": 6,\n      "stock": 80,\n      "alergenos": [],\n      "tags": ["sazonador", "criollo", "práctico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_011"]\n    },\n    {\n      "id": "esp_009",\n      "nombre": "Caldo de gallina en cubos",\n      "categoria": "especias",\n      "presentacion": "Cubo 10 g",\n      "descripcion": "Cubo concentrado de caldo de gallina. Realza sopas, arroces y menestras.",\n      "precio_unitario": 0.15,\n      "precio_mayor": 1.50,\n      "cantidad_mayor": 12,\n      "stock": 300,\n      "alergenos": ["gluten", "soya"],\n      "tags": ["caldo", "sopas", "económico"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_001", "rec_008", "rec_012", "rec_015"]\n    },\n    {\n      "id": "esp_010",\n      "nombre": "Orégano seco",\n      "categoria": "especias",\n      "presentacion": "Funda 20 g",\n      "descripcion": "Orégano deshidratado, aroma herbal intenso. Para estofados, carnes y dips.",\n      "precio_unitario": 0.50,\n      "precio_mayor": 4.00,\n      "cantidad_mayor": 10,\n      "stock": 90,\n      "alergenos": [],\n      "tags": ["hierbas", "estofados", "italiano"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_010", "rec_011", "rec_013"]\n    },\n    {\n      "id": "esp_011",\n      "nombre": "Laurel seco",\n      "categoria": "especias",\n      "presentacion": "Funda 15 g",\n      "descripcion": "Hojas de laurel enteras. Aroma profundo para guisos, estofados y albóndigas.",\n      "precio_unitario": 0.45,\n      "precio_mayor": 3.50,\n      "cantidad_mayor": 10,\n      "stock": 80,\n      "alergenos": [],\n      "tags": ["hierbas", "guisos", "hojas"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_010", "rec_015"]\n    },\n    {\n      "id": "esp_012",\n      "nombre": "Canela en rama",\n      "categoria": "especias",\n      "presentacion": "Funda 20 g",\n      "descripcion": "Canela aromática en rama. Imprescindible en pristiños, rompopo y arroz con leche.",\n      "precio_unitario": 0.65,\n      "precio_mayor": 5.50,\n      "cantidad_mayor": 10,\n      "stock": 100,\n      "alergenos": [],\n      "tags": ["dulce", "postres", "bebidas calientes", "navidad"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_005", "rec_006", "rec_009", "rec_014"]\n    },\n    {\n      "id": "esp_013",\n      "nombre": "Clavo de olor entero",\n      "categoria": "especias",\n      "presentacion": "Sobre 20 g",\n      "descripcion": "Clavos enteros muy aromáticos. Perfuma mieles, rompopo y cerdos al horno.",\n      "precio_unitario": 0.95,\n      "precio_mayor": 8.00,\n      "cantidad_mayor": 10,\n      "stock": 70,\n      "alergenos": [],\n      "tags": ["dulce", "aromático", "postres", "navidad"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_004", "rec_005", "rec_009"]\n    },\n    {\n      "id": "esp_014",\n      "nombre": "Cúrcuma en polvo",\n      "categoria": "especias",\n      "presentacion": "Funda 500 g",\n      "descripcion": "Cúrcuma molida, color dorado y sabor terroso. Sazonador natural para guisos y arroces.",\n      "precio_unitario": 3.62,\n      "precio_mayor": 10.20,\n      "cantidad_mayor": 3,\n      "stock": 25,\n      "alergenos": [],\n      "tags": ["color natural", "sazonador", "saludable"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_008"]\n    },\n    {\n      "id": "esp_015",\n      "nombre": "Cúrcuma fresca (raíz)",\n      "categoria": "especias",\n      "presentacion": "Bandeja 200 g",\n      "descripcion": "Raíz fresca de cúrcuma. Sabor más vivo que el polvo; ideal para rallar en guisos.",\n      "precio_unitario": 0.49,\n      "precio_mayor": 2.20,\n      "cantidad_mayor": 5,\n      "stock": 40,\n      "alergenos": [],\n      "tags": ["fresco", "raíz", "saludable"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_008"]\n    },\n    {\n      "id": "esp_016",\n      "nombre": "Ajonjolí natural",\n      "categoria": "especias",\n      "presentacion": "Funda 50 g",\n      "descripcion": "Semillas de sésamo naturales. Toque crujiente y aroma para pristiños y buñuelos.",\n      "precio_unitario": 0.74,\n      "precio_mayor": 6.50,\n      "cantidad_mayor": 10,\n      "stock": 60,\n      "alergenos": ["sésamo"],\n      "tags": ["semillas", "postres", "crujiente"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_006"]\n    },\n    {\n      "id": "esp_017",\n      "nombre": "Hierbas deshidratadas mixtas",\n      "categoria": "especias",\n      "presentacion": "Sobre 15 g",\n      "descripcion": "Mezcla de hierbas finas tipo sazonador gourmet. Para carnes al horno y dips de queso.",\n      "precio_unitario": 2.11,\n      "precio_mayor": 11.40,\n      "cantidad_mayor": 6,\n      "stock": 45,\n      "alergenos": [],\n      "tags": ["hierbas", "gourmet", "sazonador"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_010", "rec_011", "rec_013"]\n    },\n    {\n      "id": "esp_018",\n      "nombre": "Ajo picado en aceite",\n      "categoria": "especias",\n      "presentacion": "Frasco 227 g",\n      "descripcion": "Ajo picado conservado en aceite. Listo para sofreír; sabor fresco y potente.",\n      "precio_unitario": 2.89,\n      "precio_mayor": 16.20,\n      "cantidad_mayor": 6,\n      "stock": 35,\n      "alergenos": [],\n      "tags": ["ajo", "práctico", "gourmet"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_011", "rec_013"]\n    },\n    {\n      "id": "car_001",\n      "nombre": "Pollo entero (sin vísceras)",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Pollo entero fresco, ideal para hornear en Navidad o para seco de pollo.",\n      "precio_unitario": 1.40,\n      "precio_mayor": 12.50,\n      "cantidad_mayor": 10,\n      "stock": 60,\n      "alergenos": [],\n      "tags": ["pollo", "horno", "navidad", "proteína"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_011"]\n    },\n    {\n      "id": "car_002",\n      "nombre": "Pechuga de pollo (con hueso)",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Pechuga con hueso: más jugosa y con más sabor para guisos y secos.",\n      "precio_unitario": 1.75,\n      "precio_mayor": 16.00,\n      "cantidad_mayor": 10,\n      "stock": 50,\n      "alergenos": [],\n      "tags": ["pollo", "guisos", "proteína"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002"]\n    },\n    {\n      "id": "car_003",\n      "nombre": "Filete de pechuga (sin hueso)",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Filete limpio y magro, listo para plancha o al horno. Cocción rápida.",\n      "precio_unitario": 2.45,\n      "precio_mayor": 22.50,\n      "cantidad_mayor": 10,\n      "stock": 45,\n      "alergenos": [],\n      "tags": ["pollo", "magro", "plancha", "proteína"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002", "rec_011"]\n    },\n    {\n      "id": "car_004",\n      "nombre": "Mollejas / menudencias de pollo",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Menudencias frescas y económicas. Dan cuerpo y sabor a guisos tradicionales.",\n      "precio_unitario": 1.10,\n      "precio_mayor": 10.00,\n      "cantidad_mayor": 10,\n      "stock": 30,\n      "alergenos": [],\n      "tags": ["pollo", "económico", "guisos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_002"]\n    },\n    {\n      "id": "car_005",\n      "nombre": "Carne molida de res",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Molida de res fresca, magra. Perfecta para albóndigas navideñas y rellenos.",\n      "precio_unitario": 2.60,\n      "precio_mayor": 24.00,\n      "cantidad_mayor": 10,\n      "stock": 40,\n      "alergenos": [],\n      "tags": ["res", "molida", "proteína"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_015"]\n    },\n    {\n      "id": "car_006",\n      "nombre": "Carne de res para estofado",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Corte en trozos con tejido ideal para cocción lenta. Estofados suaves y jugosos.",\n      "precio_unitario": 2.85,\n      "precio_mayor": 26.00,\n      "cantidad_mayor": 10,\n      "stock": 35,\n      "alergenos": [],\n      "tags": ["res", "estofado", "cocción lenta"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_010"]\n    },\n    {\n      "id": "car_007",\n      "nombre": "Lomo fino de res",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "El corte más suave y premium. Para platos especiales de fin de año.",\n      "precio_unitario": 4.50,\n      "precio_mayor": 21.50,\n      "cantidad_mayor": 5,\n      "stock": 20,\n      "alergenos": [],\n      "tags": ["res", "premium", "suave", "fin de año"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_016"]\n    },\n    {\n      "id": "car_008",\n      "nombre": "Chuleta de cerdo",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Chuleta con hueso, jugosa y sabrosa. Para fritar u hornear con especias.",\n      "precio_unitario": 2.60,\n      "precio_mayor": 24.00,\n      "cantidad_mayor": 10,\n      "stock": 40,\n      "alergenos": [],\n      "tags": ["cerdo", "fritura", "horno"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_007"]\n    },\n    {\n      "id": "car_009",\n      "nombre": "Costilla de cerdo",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Costilla carnosa, ideal para hornear lento con miel y especias navideñas.",\n      "precio_unitario": 2.70,\n      "precio_mayor": 25.00,\n      "cantidad_mayor": 10,\n      "stock": 35,\n      "alergenos": [],\n      "tags": ["cerdo", "horno", "navidad"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003"]\n    },\n    {\n      "id": "car_010",\n      "nombre": "Pulpa de cerdo (para fritada)",\n      "categoria": "carnes",\n      "presentacion": "Libra",\n      "descripcion": "Pulpa maciza para la fritada ecuatoriana y el pernil de Navidad.",\n      "precio_unitario": 2.65,\n      "precio_mayor": 24.50,\n      "cantidad_mayor": 10,\n      "stock": 45,\n      "alergenos": [],\n      "tags": ["cerdo", "fritada", "pernil", "tradición"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_003", "rec_007"]\n    },\n    {\n      "id": "lac_001",\n      "nombre": "Queso fresco",\n      "categoria": "lacteos",\n      "presentacion": "Bloque 500 g",\n      "descripcion": "Queso fresco suave y bajo en sal. Para buñuelos, arepas y acompañar menestras.",\n      "precio_unitario": 3.00,\n      "precio_mayor": 14.00,\n      "cantidad_mayor": 5,\n      "stock": 30,\n      "alergenos": ["lácteos"],\n      "tags": ["queso", "fresco", "tradicional"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_006", "rec_013"]\n    },\n    {\n      "id": "lac_002",\n      "nombre": "Queso mozzarella (paquete)",\n      "categoria": "lacteos",\n      "presentacion": "Paquete 200 g",\n      "descripcion": "Mozzarella rallada o en tajadas, funde perfecto. Para gratinados y picoteo.",\n      "precio_unitario": 2.00,\n      "precio_mayor": 9.00,\n      "cantidad_mayor": 5,\n      "stock": 35,\n      "alergenos": ["lácteos"],\n      "tags": ["queso", "gratinar", "funde"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_013"]\n    },\n    {\n      "id": "lac_003",\n      "nombre": "Queso mozzarella (bloque)",\n      "categoria": "lacteos",\n      "presentacion": "Bloque 500 g",\n      "descripcion": "Bloque mayorista de mozzarella. Rinde más para eventos y tablas de quesos.",\n      "precio_unitario": 5.30,\n      "precio_mayor": 20.00,\n      "cantidad_mayor": 4,\n      "stock": 20,\n      "alergenos": ["lácteos"],\n      "tags": ["queso", "mayoreo", "eventos"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_013"]\n    },\n    {\n      "id": "lac_004",\n      "nombre": "Queso crema",\n      "categoria": "lacteos",\n      "presentacion": "Tarrina 225 g",\n      "descripcion": "Queso crema untable y suave. Base de dips navideños y postres fríos.",\n      "precio_unitario": 1.19,\n      "precio_mayor": 6.60,\n      "cantidad_mayor": 6,\n      "stock": 40,\n      "alergenos": ["lácteos"],\n      "tags": ["queso", "untable", "dips"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_013"]\n    },\n    {\n      "id": "lac_005",\n      "nombre": "Yogur bebible",\n      "categoria": "lacteos",\n      "presentacion": "Funda 1 L",\n      "descripcion": "Yogur bebible cremoso. Para desayunos y parfaits de fiestas.",\n      "precio_unitario": 1.40,\n      "precio_mayor": 7.80,\n      "cantidad_mayor": 6,\n      "stock": 45,\n      "alergenos": ["lácteos"],\n      "tags": ["yogur", "bebida", "desayuno"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_014"]\n    },\n    {\n      "id": "lac_006",\n      "nombre": "Yogur griego con fruta",\n      "categoria": "lacteos",\n      "presentacion": "Vaso 150 g",\n      "descripcion": "Yogur griego con fruta, alto en proteína. Postre ligero para las fiestas.",\n      "precio_unitario": 1.55,\n      "precio_mayor": 17.40,\n      "cantidad_mayor": 12,\n      "stock": 50,\n      "alergenos": ["lácteos"],\n      "tags": ["yogur", "proteína", "postre"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_014"]\n    },\n    {\n      "id": "lac_007",\n      "nombre": "Crema de leche",\n      "categoria": "lacteos",\n      "presentacion": "Envase 200 ml",\n      "descripcion": "Crema de leche para salsas y postres. Da cuerpo al rompopo y al lomo en salsa.",\n      "precio_unitario": 1.20,\n      "precio_mayor": 13.20,\n      "cantidad_mayor": 12,\n      "stock": 60,\n      "alergenos": ["lácteos"],\n      "tags": ["crema", "salsas", "postres"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_005", "rec_016"]\n    },\n    {\n      "id": "lac_008",\n      "nombre": "Mantequilla",\n      "categoria": "lacteos",\n      "presentacion": "Barra 250 g",\n      "descripcion": "Mantequilla con sal para masas y horneados. Aroma y suavidad en pristiños y pollos.",\n      "precio_unitario": 2.85,\n      "precio_mayor": 16.20,\n      "cantidad_mayor": 6,\n      "stock": 35,\n      "alergenos": ["lácteos"],\n      "tags": ["masas", "horno", "grasa"],\n      "fiestas": ["navidad", "año_nuevo"],\n      "recetas": ["rec_004", "rec_011", "rec_016"]\n    }\n  ]\n}'

CATEGORIAS_JSON = '{\n  "archivo": "categorias",\n  "tienda": "SaborAndino",\n  "actualizado": "2026-12-18",\n  "regla": "Cada producto de productos.json pertenece a exactamente una categoría (campo \'categoria\'). El campo \'orden\' define la vista del sidebar en Streamlit.",\n  "categorias": [\n    {\n      "id": "especias",\n      "nombre": "Especias y Sazonadores",\n      "emoji": "🌶️",\n      "orden": 1,\n      "descripcion": "Condimentos, hierbas y sazonadores que dan sabor a la cocina ecuatoriana. El alma de SaborAndino.",\n      "productos_ids": ["esp_001", "esp_002", "esp_003", "esp_004", "esp_005", "esp_006", "esp_007", "esp_008", "esp_009", "esp_010", "esp_011", "esp_012", "esp_013", "esp_014", "esp_015", "esp_016", "esp_017", "esp_018"]\n    },\n    {\n      "id": "viveres",\n      "nombre": "Víveres y Abarrotes",\n      "emoji": "🌾",\n      "orden": 2,\n      "descripcion": "Básicos de la despensa: granos, aceite, azúcar y harina. Rotación diaria de la tienda.",\n      "productos_ids": ["viv_001", "viv_002", "viv_003", "viv_004", "viv_005", "viv_006", "viv_007", "viv_008", "viv_009", "viv_010"]\n    },\n    {\n      "id": "carnes",\n      "nombre": "Carnes y Proteínas",\n      "emoji": "🥩",\n      "orden": 3,\n      "descripcion": "Pollo, res y cerdo por libra. Cortes para el diario y para las cenas de fiesta.",\n      "productos_ids": ["car_001", "car_002", "car_003", "car_004", "car_005", "car_006", "car_007", "car_008", "car_009", "car_010"]\n    },\n    {\n      "id": "lacteos",\n      "nombre": "Lácteos y Quesos",\n      "emoji": "🧀",\n      "orden": 4,\n      "descripcion": "Leche, quesos, yogures y crema. Para postres, dips y el desayuno de las fiestas.",\n      "productos_ids": ["lac_001", "lac_002", "lac_003", "lac_004", "lac_005", "lac_006", "lac_007", "lac_008"]\n    }\n  ]\n}'

RECETAS_JSON = '{\n  "archivo": "recetas_base",\n  "tienda": "SaborAndino",\n  "actualizado": "2026-12-18",\n  "regla": "ingredientes_tienda y extras_tienda usan IDs de productos.json. extras_casa NO se vende en la tienda (no cotizar). combina_con = venta cruzada.",\n  "recetas": [\n    {\n      "id": "rec_001",\n      "nombre": "Arroz amarillo navideño",\n      "nombre_en": "Christmas yellow rice",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 4,\n      "tiempo_minutos": 25,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "viv_001", "cantidad": "2 tazas de arroz" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_006", "cantidad": "1 cucharada de pepas" }, { "id": "esp_001", "cantidad": "½ cucharadita" }, { "id": "esp_009", "cantidad": "1 cubo" }],\n      "extras_tienda": [{ "id": "viv_002", "nota": "saco 2 kg para familias grandes" }, { "id": "viv_003", "nota": "saco 5 kg para eventos" }, { "id": "esp_007", "nota": "achiote líquido: reemplaza la pepa, más rápido" }],\n      "extras_casa": ["sal", "4 tazas de agua", "cebolla larga (opcional)"],\n      "extras_en": ["salt", "4 cups of water", "green onion (optional)"],\n      "pasos": ["Calienta el aceite con las pepas de achiote 2 min y cuela (o usa achiote líquido).", "Sofríe el arroz con el comino 1 minuto.", "Agrega agua y el cubo de caldo; disuelve.", "Cocina tapado a fuego bajo 18–20 min hasta que grane."],\n      "pasos_en": ["Heat the oil with the achiote seeds for 2 min and strain (or use liquid achiote).", "Sauté the rice with the cumin for 1 minute.", "Add water and the broth cube; dissolve.", "Cook covered over low heat for 18–20 min until the rice grains separate."],\n      "combina_con": ["rec_002", "rec_003"]\n    },\n    {\n      "id": "rec_002",\n      "nombre": "Seco de pollo navideño",\n      "nombre_en": "Christmas chicken stew",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 50,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_002", "cantidad": "2 libras en presas" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_001", "cantidad": "1 cucharadita" }, { "id": "esp_004", "cantidad": "1 cucharadita" }, { "id": "esp_008", "cantidad": "2 cucharadas" }, { "id": "esp_007", "cantidad": "1 cucharada" }],\n      "extras_tienda": [{ "id": "car_001", "nota": "pollo entero troceado, más rendidor" }, { "id": "car_003", "nota": "filetes sin hueso, cocción más corta" }, { "id": "car_004", "nota": "mollejas: dan cuerpo al guiso" }, { "id": "esp_002", "nota": "comino grande si cocinas para muchos" }, { "id": "esp_005", "nota": "ajo comercial para eventos" }, { "id": "esp_006", "nota": "pepa de achiote en vez del líquido" }, { "id": "esp_014", "nota": "pizca de cúrcuma: color dorado extra (opcional)" }],\n      "extras_casa": ["cebolla", "tomate", "pimiento", "sal", "agua o cerveza", "cilantro"],\n      "extras_en": ["onion", "tomato", "bell pepper", "salt", "water or beer", "cilantro"],\n      "pasos": ["Sazona el pollo con aliño, comino y ajo.", "Dóralo en aceite con achiote a fuego medio.", "Agrega cebolla y tomate licuados; sala.", "Tapa y cocina a fuego bajo 30–35 min.", "Sirve con arroz amarillo y cilantro."],\n      "pasos_en": ["Season the chicken with seasoning blend, cumin and garlic.", "Brown it in oil with achiote over medium heat.", "Add blended onion and tomato; add salt.", "Cover and cook over low heat for 30–35 min.", "Serve with yellow rice and cilantro."],\n      "combina_con": ["rec_001"]\n    },\n    {\n      "id": "rec_003",\n      "nombre": "Cerdo al horno navideño (pernil o costillas)",\n      "nombre_en": "Christmas roast pork (leg or ribs)",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 8,\n      "tiempo_minutos": 120,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_010", "cantidad": "3 libras de pulpa en un trozo" }, { "id": "esp_018", "cantidad": "3 cucharadas" }, { "id": "esp_001", "cantidad": "1 cucharada" }, { "id": "esp_003", "cantidad": "1 cucharadita" }, { "id": "esp_013", "cantidad": "4 clavos machacados" }, { "id": "esp_011", "cantidad": "2 hojas" }],\n      "extras_tienda": [{ "id": "car_009", "nota": "costillas: misma marinada, horno 90 min" }, { "id": "car_008", "nota": "chuletas: reduce el horno a 45 min" }, { "id": "esp_002", "nota": "comino grande para marinadas abundantes" }, { "id": "esp_004", "nota": "ajo en polvo si no tienes el de aceite" }, { "id": "esp_005", "nota": "ajo comercial para eventos" }],\n      "extras_casa": ["sal", "jugo de naranja o cerveza", "panela o miel (opcional para glasear)"],\n      "extras_en": ["salt", "orange juice or beer", "panela or honey (optional for glazing)"],\n      "pasos": ["Marina el cerdo con ajo, comino, pimienta y clavos (2 h o toda la noche).", "Coloca en fuente con laurel y un chorro de jugo.", "Horna tapado a 180 °C por 90 min.", "Destapa, sube a 220 °C y dora 15–20 min.", "Reposa 10 min antes de cortar."],\n      "pasos_en": ["Marinate the pork with garlic, cumin, pepper and cloves (2 h or overnight).", "Place in a roasting pan with bay leaves and a splash of juice.", "Roast covered at 180 °C for 90 min.", "Uncover, raise to 220 °C and brown for 15–20 min.", "Rest 10 min before slicing."],\n      "combina_con": ["rec_001", "rec_004"]\n    },\n    {\n      "id": "rec_004",\n      "nombre": "Pristiños con miel de canela y clavo",\n      "nombre_en": "Pristiños with cinnamon and clove honey",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 60,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "viv_010", "cantidad": "1 libra (2 tazas)" }, { "id": "viv_006", "cantidad": "2 huevos" }, { "id": "lac_008", "cantidad": "2 cucharadas derretidas" }, { "id": "viv_005", "cantidad": "para freír" }, { "id": "viv_004", "cantidad": "1 taza para la miel" }, { "id": "esp_012", "cantidad": "2 ramas" }, { "id": "esp_013", "cantidad": "4 clavos" }, { "id": "esp_016", "cantidad": "1 cucharada para espolvorear" }],\n      "extras_tienda": [],\n      "extras_casa": ["sal", "agua", "panela (opcional, miel más oscura)"],\n      "extras_en": ["salt", "water", "panela (optional, darker honey)"],\n      "pasos": ["Amasa harina, huevos, mantequilla y pizca de sal; reposa 20 min.", "Estira delgado, corta rombos y forma los pristiños.", "Fríe en aceite caliente hasta dorar.", "Miel: hierve azúcar, 1 taza de agua, canela y clavos 10–15 min hasta espesar.", "Baña los pristiños y espolvorea ajonjolí."],\n      "pasos_en": ["Knead the flour, eggs, butter and a pinch of salt; rest 20 min.", "Roll out thin, cut into diamonds and shape the pristiños.", "Fry in hot oil until golden.", "Honey: boil sugar, 1 cup of water, cinnamon and cloves for 10–15 min until thickened.", "Coat the pristiños and sprinkle with sesame seeds."],\n      "combina_con": ["rec_005"]\n    },\n    {\n      "id": "rec_005",\n      "nombre": "Rompopo (ponche navideño)",\n      "nombre_en": "Rompopo (Christmas punch)",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 8,\n      "tiempo_minutos": 25,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "viv_007", "cantidad": "1 litro" }, { "id": "viv_006", "cantidad": "4 yemas" }, { "id": "viv_004", "cantidad": "½ taza" }, { "id": "esp_012", "cantidad": "2 ramas" }, { "id": "esp_013", "cantidad": "4 clavos" }, { "id": "lac_007", "cantidad": "½ taza" }],\n      "extras_tienda": [],\n      "extras_casa": ["vainilla", "pizca de sal", "ron o trago (opcional, solo adultos)"],\n      "extras_en": ["vanilla", "pinch of salt", "rum or liquor (optional, adults only)"],\n      "pasos": ["Hierve la leche con canela y clavos; deja infusionar 10 min y cuela.", "Bate las yemas con el azúcar hasta cremar.", "Templa con la leche caliente y cocina a fuego bajo sin hervir, moviendo.", "Agrega crema de leche y vainilla; enfría y sirve frío."],\n      "pasos_en": ["Boil the milk with cinnamon and cloves; let it steep for 10 min and strain.", "Whisk the yolks with the sugar until creamy.", "Temper with the hot milk and cook over low heat without boiling, stirring.", "Add cream and vanilla; chill and serve cold."],\n      "combina_con": ["rec_004", "rec_006"]\n    },\n    {\n      "id": "rec_006",\n      "nombre": "Buñuelos de viento con miel",\n      "nombre_en": "Buñuelos de viento with honey",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 45,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "viv_010", "cantidad": "1 libra" }, { "id": "lac_001", "cantidad": "250 g rallado" }, { "id": "viv_006", "cantidad": "2 huevos" }, { "id": "viv_005", "cantidad": "para freír" }, { "id": "viv_004", "cantidad": "1 taza para la miel" }, { "id": "esp_012", "cantidad": "1 rama" }],\n      "extras_tienda": [{ "id": "esp_016", "nota": "ajonjolí para espolvorear (opcional)" }],\n      "extras_casa": ["sal", "1 cucharadita de polvo de hornear", "agua", "panela (opcional)"],\n      "extras_en": ["salt", "1 teaspoon baking powder", "water", "panela (optional)"],\n      "pasos": ["Mezcla harina, queso rallado, huevos, polvo de hornear y sal.", "Forma bolitas pequeñas y compactas.", "Fríe a fuego medio hasta dorar e inflar.", "Prepara miel con azúcar, agua y canela 10–15 min.", "Baña los buñuelos y espolvorea ajonjolí."],\n      "pasos_en": ["Mix flour, grated cheese, eggs, baking powder and salt.", "Form small, compact balls.", "Fry over medium heat until golden and puffed.", "Make the honey with sugar, water and cinnamon for 10–15 min.", "Coat the buñuelos and sprinkle with sesame seeds."],\n      "combina_con": ["rec_005"]\n    },\n    {\n      "id": "rec_007",\n      "nombre": "Fritada ecuatoriana",\n      "nombre_en": "Ecuadorian fritada",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 75,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_010", "cantidad": "3 libras en trozos" }, { "id": "esp_001", "cantidad": "1 cucharada" }, { "id": "esp_004", "cantidad": "1 cucharada" }, { "id": "esp_006", "cantidad": "1 cucharada de pepas" }, { "id": "viv_005", "cantidad": "¼ taza" }],\n      "extras_tienda": [{ "id": "car_008", "nota": "chuleta con hueso: mezcla tradicional" }, { "id": "esp_002", "nota": "comino grande para tandas grandes" }, { "id": "esp_005", "nota": "ajo comercial para eventos" }, { "id": "esp_007", "nota": "achiote líquido en vez de pepa" }],\n      "extras_casa": ["sal", "agua", "jugo de naranja", "mote y tostado para servir", "cebolla encurtida"],\n      "extras_en": ["salt", "water", "orange juice", "mote and tostado (toasted corn) for serving", "pickled onion"],\n      "pasos": ["Sazona el cerdo con comino, ajo, sal y achiote.", "Pon en la paila con agua y aceite; cocina tapado a fuego medio.", "Cuando el agua se evapore, deja freír en su propia grasa.", "Mueve hasta dorar parejo; sirve con mote y encurtido."],\n      "pasos_en": ["Season the pork with cumin, garlic, salt and achiote.", "Put it in the paila (wide pan) with water and oil; cook covered over medium heat.", "When the water evaporates, let it fry in its own fat.", "Stir until evenly golden; serve with mote (hominy) and pickled onion."],\n      "combina_con": ["rec_012"]\n    },\n    {\n      "id": "rec_008",\n      "nombre": "Lentejas de Año Nuevo 🍀",\n      "nombre_en": "New Year\'s lentils 🍀",\n      "fiestas": ["año_nuevo", "navidad"],\n      "porciones": 6,\n      "tiempo_minutos": 45,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "viv_008", "cantidad": "1 libra" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_006", "cantidad": "1 cucharadita de pepas" }, { "id": "esp_001", "cantidad": "1 cucharadita" }, { "id": "esp_004", "cantidad": "1 cucharadita" }, { "id": "esp_009", "cantidad": "1 cubo" }],\n      "extras_tienda": [{ "id": "esp_002", "nota": "comino grande si cocinas para toda la familia" }, { "id": "esp_005", "nota": "ajo comercial para eventos" }, { "id": "esp_014", "nota": "pizca de cúrcuma: color dorado (opcional)" }, { "id": "esp_015", "nota": "cúrcuma fresca rallada (opcional)" }],\n      "extras_casa": ["cebolla", "tomate", "pimiento", "sal", "4 tazas de agua", "salchicha en rodajas (opcional)"],\n      "extras_en": ["onion", "tomato", "bell pepper", "salt", "4 cups of water", "sliced sausage (optional)"],\n      "pasos": ["Enjuaga las lentejas (no necesitan remojo largo).", "Haz refrito con aceite, achiote, cebolla, tomate, comino y ajo.", "Agrega lentejas, agua y el cubo.", "Cocina 25–30 min hasta suavizar.", "Sirve con arroz: tradición de medianoche para la abundancia."],\n      "pasos_en": ["Rinse the lentils (they don\'t need a long soak).", "Make a refrito (sautéed base) with oil, achiote, onion, tomato, cumin and garlic.", "Add lentils, water and the broth cube.", "Cook for 25–30 min until tender.", "Serve with rice: a midnight tradition for abundance."],\n      "combina_con": ["rec_001"]\n    },\n    {\n      "id": "rec_009",\n      "nombre": "Arroz con leche navideño",\n      "nombre_en": "Christmas rice pudding",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 40,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "viv_001", "cantidad": "1 taza" }, { "id": "viv_007", "cantidad": "1 litro" }, { "id": "viv_004", "cantidad": "½ taza" }, { "id": "esp_012", "cantidad": "2 ramas" }, { "id": "esp_013", "cantidad": "3 clavos" }],\n      "extras_tienda": [],\n      "extras_casa": ["pizca de sal", "cáscara de limón (opcional)", "pasas (opcional)"],\n      "extras_en": ["pinch of salt", "lemon peel (optional)", "raisins (optional)"],\n      "pasos": ["Cocina el arroz con 2 tazas de agua, canela y clavos hasta absorber.", "Agrega la leche y cocina a fuego bajo 20–25 min, moviendo.", "Añade el azúcar y cocina 5 min más.", "Sirve tibio o frío con canela rallada encima."],\n      "pasos_en": ["Cook the rice with 2 cups of water, cinnamon and cloves until absorbed.", "Add the milk and cook over low heat for 20–25 min, stirring.", "Add the sugar and cook 5 min more.", "Serve warm or cold with grated cinnamon on top."],\n      "combina_con": ["rec_003"]\n    },\n    {\n      "id": "rec_010",\n      "nombre": "Estofado de res de fin de año",\n      "nombre_en": "Year-end beef stew",\n      "fiestas": ["año_nuevo", "navidad"],\n      "porciones": 6,\n      "tiempo_minutos": 90,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_006", "cantidad": "2 libras en trozos" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_001", "cantidad": "1 cucharadita" }, { "id": "esp_003", "cantidad": "½ cucharadita" }, { "id": "esp_004", "cantidad": "1 cucharadita" }, { "id": "esp_011", "cantidad": "2 hojas" }, { "id": "esp_010", "cantidad": "1 cucharadita" }],\n      "extras_tienda": [{ "id": "esp_017", "nota": "hierbas mixtas en vez del orégano" }],\n      "extras_casa": ["cebolla", "tomate", "papas", "zanahoria", "sal", "agua o vino tinto"],\n      "extras_en": ["onion", "tomato", "potatoes", "carrot", "salt", "water or red wine"],\n      "pasos": ["Sazona y sella la carne en aceite bien caliente.", "Agrega cebolla y tomate picados; sofríe 3 min.", "Cubre con agua o vino; añade laurel, orégano y comino.", "Cocina tapado a fuego bajo 60 min.", "Agrega papas y zanahorias; cocina 20 min más."],\n      "pasos_en": ["Season and sear the beef in very hot oil.", "Add chopped onion and tomato; sauté 3 min.", "Cover with water or wine; add bay leaves, oregano and cumin.", "Cook covered over low heat for 60 min.", "Add potatoes and carrots; cook 20 min more."],\n      "combina_con": ["rec_001"]\n    },\n    {\n      "id": "rec_011",\n      "nombre": "Pollo al horno navideño",\n      "nombre_en": "Christmas roast chicken",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 80,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "car_001", "cantidad": "1 pollo entero (3–4 libras)" }, { "id": "esp_018", "cantidad": "3 cucharadas" }, { "id": "esp_008", "cantidad": "3 cucharadas" }, { "id": "esp_003", "cantidad": "1 cucharadita" }, { "id": "lac_008", "cantidad": "2 cucharadas blandas" }, { "id": "esp_010", "cantidad": "1 cucharadita" }],\n      "extras_tienda": [{ "id": "car_003", "nota": "filetes: hornea solo 25–30 min" }, { "id": "esp_004", "nota": "ajo en polvo si no tienes el de aceite" }, { "id": "esp_017", "nota": "hierbas mixtas en vez del orégano" }],\n      "extras_casa": ["sal", "jugo de limón o naranja"],\n      "extras_en": ["salt", "lemon or orange juice"],\n      "pasos": ["Unta el pollo con ajo, aliño, pimienta, orégano y mantequilla (también bajo la piel).", "Sala y marina 1 hora.", "Horna a 200 °C por 60–70 min, bañando con sus jugos.", "Reposa 10 min antes de cortar."],\n      "pasos_en": ["Rub the chicken with garlic, seasoning blend, pepper, oregano and butter (also under the skin).", "Salt and marinate for 1 hour.", "Roast at 200 °C for 60–70 min, basting with its juices.", "Rest 10 min before slicing."],\n      "combina_con": ["rec_001", "rec_009"]\n    },\n    {\n      "id": "rec_012",\n      "nombre": "Menestra de fréjol",\n      "nombre_en": "Menestra de fréjol (bean stew)",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 60,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "viv_009", "cantidad": "1 libra" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_006", "cantidad": "1 cucharadita de pepas" }, { "id": "esp_001", "cantidad": "1 cucharadita" }, { "id": "esp_004", "cantidad": "1 cucharadita" }, { "id": "esp_009", "cantidad": "1 cubo" }],\n      "extras_tienda": [{ "id": "esp_007", "nota": "achiote líquido en vez de pepa" }],\n      "extras_casa": ["cebolla", "tomate", "pimiento", "sal", "remojo la noche anterior"],\n      "extras_en": ["onion", "tomato", "bell pepper", "salt", "soaked overnight"],\n      "pasos": ["Remoja el fréjol toda la noche; cocina en agua nueva 40–50 min.", "Haz refrito con aceite, achiote, cebolla, tomate, comino y ajo.", "Mezcla el refrito y el cubo con el fréjol; hierve 10 min hasta espesar.", "Sirve con arroz y carne frita o fritada."],\n      "pasos_en": ["Soak the beans overnight; cook in fresh water for 40–50 min.", "Make a refrito with oil, achiote, onion, tomato, cumin and garlic.", "Mix the refrito and broth cube with the beans; boil 10 min until thickened.", "Serve with rice and fried meat or fritada."],\n      "combina_con": ["rec_001", "rec_007"]\n    },\n    {\n      "id": "rec_013",\n      "nombre": "Tabla navideña de quesos y dips",\n      "nombre_en": "Christmas cheese and dip board",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 8,\n      "tiempo_minutos": 15,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "lac_001", "cantidad": "250 g en cubos" }, { "id": "lac_002", "cantidad": "200 g en tajadas" }, { "id": "lac_004", "cantidad": "1 tarrina" }, { "id": "esp_017", "cantidad": "1 cucharadita" }, { "id": "esp_018", "cantidad": "1 cucharadita" }],\n      "extras_tienda": [{ "id": "lac_003", "nota": "bloque 500 g si son muchos invitados" }, { "id": "esp_004", "nota": "ajo en polvo para el dip" }, { "id": "esp_010", "nota": "orégano para espolvorear los quesos" }],\n      "extras_casa": ["galletas o pan", "uvas o frutas secas", "miel (opcional)"],\n      "extras_en": ["crackers or bread", "grapes or dried fruit", "honey (optional)"],\n      "pasos": ["Dip: mezcla queso crema con ajo y hierbas finas; refrigera 10 min.", "Corta el queso fresco y la mozzarella.", "Arma la tabla con el dip al centro.", "Espolvorea orégano sobre los quesos y acompaña con pan o galletas."],\n      "pasos_en": ["Dip: mix cream cheese with garlic and fine herbs; refrigerate 10 min.", "Cut the fresh cheese and mozzarella.", "Arrange the board with the dip in the center.", "Sprinkle oregano over the cheeses and serve with bread or crackers."],\n      "combina_con": ["rec_005"]\n    },\n    {\n      "id": "rec_014",\n      "nombre": "Parfait de yogur con canela",\n      "nombre_en": "Yogurt parfait with cinnamon",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 4,\n      "tiempo_minutos": 10,\n      "dificultad": "fácil",\n      "ingredientes_tienda": [{ "id": "lac_006", "cantidad": "2 vasos" }, { "id": "lac_005", "cantidad": "½ taza" }, { "id": "viv_004", "cantidad": "2 cucharadas" }, { "id": "esp_012", "cantidad": "canela rallada al gusto" }],\n      "extras_tienda": [],\n      "extras_casa": ["fruta de temporada (fresas, banano)", "granola o galleta triturada"],\n      "extras_en": ["seasonal fruit (strawberries, banana)", "granola or crushed cookie"],\n      "pasos": ["Endulza los yogures con azúcar y canela rallada.", "En vasos, alterna capas de yogur, fruta y granola.", "Repite las capas y termina con canela.", "Refrigera 10 min y sirve frío."],\n      "pasos_en": ["Sweeten the yogurts with sugar and grated cinnamon.", "In glasses, alternate layers of yogurt, fruit and granola.", "Repeat the layers and finish with cinnamon.", "Refrigerate 10 min and serve cold."],\n      "combina_con": ["rec_004"]\n    },\n    {\n      "id": "rec_015",\n      "nombre": "Albóndigas navideñas en salsa",\n      "nombre_en": "Christmas meatballs in sauce",\n      "fiestas": ["navidad", "año_nuevo"],\n      "porciones": 6,\n      "tiempo_minutos": 45,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_005", "cantidad": "1 libra" }, { "id": "viv_006", "cantidad": "1 huevo" }, { "id": "viv_010", "cantidad": "2 cucharadas" }, { "id": "esp_004", "cantidad": "1 cucharadita" }, { "id": "esp_001", "cantidad": "½ cucharadita" }, { "id": "viv_005", "cantidad": "2 cucharadas" }, { "id": "esp_009", "cantidad": "1 cubo" }, { "id": "esp_011", "cantidad": "1 hoja" }],\n      "extras_tienda": [],\n      "extras_casa": ["sal", "cebolla", "tomate", "2 tazas de agua", "cilantro picado"],\n      "extras_en": ["salt", "onion", "tomato", "2 cups of water", "chopped cilantro"],\n      "pasos": ["Mezcla la carne con huevo, harina, ajo, comino y sal; forma bolitas.", "Dóralas en aceite por todos lados.", "Agrega cebolla y tomate licuados, agua, cubo y laurel.", "Cocina a fuego bajo 20 min hasta espesar la salsa.", "Sirve con arroz o como piqueo de fiesta."],\n      "pasos_en": ["Mix the meat with egg, flour, garlic, cumin and salt; form little balls.", "Brown them in oil on all sides.", "Add blended onion and tomato, water, broth cube and bay leaf.", "Cook over low heat for 20 min until the sauce thickens.", "Serve with rice or as a party snack."],\n      "combina_con": ["rec_001"]\n    },\n    {\n      "id": "rec_016",\n      "nombre": "Lomo fino en salsa de pimienta y crema",\n      "nombre_en": "Pork tenderloin in pepper cream sauce",\n      "fiestas": ["año_nuevo", "navidad"],\n      "porciones": 4,\n      "tiempo_minutos": 30,\n      "dificultad": "media",\n      "ingredientes_tienda": [{ "id": "car_007", "cantidad": "1½ libras en medallones" }, { "id": "lac_008", "cantidad": "2 cucharadas" }, { "id": "esp_003", "cantidad": "1 cucharadita" }, { "id": "lac_007", "cantidad": "1 taza" }, { "id": "esp_004", "cantidad": "½ cucharadita" }],\n      "extras_tienda": [],\n      "extras_casa": ["sal", "coñac o brandy (opcional)"],\n      "extras_en": ["salt", "cognac or brandy (optional)"],\n      "pasos": ["Salpimienta los medallones y séllalos en mantequilla 2–3 min por lado; retira.", "En la misma sartén sofríe el ajo; agrega crema y pimienta.", "Reduce 5 min y regresa los medallones 2 min más.", "Sirve de inmediato con arroz o papas."],\n      "pasos_en": ["Season the medallions with salt and pepper and sear them in butter for 2–3 min per side; set aside.", "In the same pan sauté the garlic; add cream and pepper.", "Reduce for 5 min and return the medallions for 2 min more.", "Serve immediately with rice or potatoes."],\n      "combina_con": ["rec_001"]\n    }\n  ]\n}'

QA_DATASET_JSON = '{\n  "archivo": "qa_dataset",\n  "tienda": "SaborAndino",\n  "actualizado": "2026-12-18",\n  "uso": "Evaluación previa a la demo + few-shot (elige 5) + guion para usuario real. NO es para fine-tuning.",\n  "regla": "respuesta_esperada es la referencia. Validar que la IA incluya los precios exactos y NUNCA produzca lo listado en no_debe. Los totales los calcula Python, no el LLM.",\n  "total": 50,\n  "casos": [\n    { "id": "qa_001", "tipo": "saludo", "pregunta": "hola buenas", "respuesta_esperada": "¡Hola! 🎄 Soy SaborAndino, tu tienda de especias y víveres. ¿Buscas algo para el diario o para la cena de Navidad?", "productos_ids": [], "no_debe": [] },\n    { "id": "qa_002", "tipo": "saludo", "pregunta": "buenas tardes, quiero cocinar algo rico hoy", "respuesta_esperada": "¡Buenas! 🌶️ Cuéntame qué plato quieres hacer y te digo qué especias y víveres necesitas, con precios y receta.", "productos_ids": [], "no_debe": [] },\n    { "id": "qa_003", "tipo": "categorias", "pregunta": "¿qué vendes?", "respuesta_esperada": "Tenemos 4 categorías: 🌶️ Especias y Sazonadores, 🌾 Víveres y Abarrotes, 🥩 Carnes y Proteínas, 🧀 Lácteos y Quesos. ¿Cuál te muestro?", "productos_ids": [], "no_debe": [] },\n    { "id": "qa_004", "tipo": "categorias", "pregunta": "¿qué categorías tienen?", "respuesta_esperada": "🌶️ Especias, 🌾 Víveres, 🥩 Carnes y 🧀 Lácteos. Si me dices qué vas a cocinar, te armo la lista completa.", "productos_ids": [], "no_debe": [] },\n    { "id": "qa_005", "tipo": "precio", "pregunta": "¿cuánto cuesta el comino?", "respuesta_esperada": "Comino molido 100% puro: funda 50 g a $0.60, o funda grande 200 g a $1.75. Al por mayor: 10 fundas de 50 g por $5.00 ($0.50 c/u).", "productos_ids": ["esp_001", "esp_002"], "no_debe": [] },\n    { "id": "qa_006", "tipo": "precio", "pregunta": "precio del arroz", "respuesta_esperada": "Arroz blanco grano largo: libra $0.60, saco 2 kg $3.60, saco 5 kg $8.50. Mayoreo: 10 libras por $5.50 ($0.55/lb).", "productos_ids": ["viv_001", "viv_002", "viv_003"], "no_debe": [] },\n    { "id": "qa_007", "tipo": "precio", "pregunta": "¿a cuánto la libra de pollo entero?", "respuesta_esperada": "Pollo entero sin vísceras: $1.40 la libra. Si llevas 10 libras, $12.50 ($1.25/lb). Ideal para hornear en Navidad. 🎄", "productos_ids": ["car_001"], "no_debe": [] },\n    { "id": "qa_008", "tipo": "precio", "pregunta": "¿cuánto vale la canela?", "respuesta_esperada": "Canela en rama, funda 20 g: $0.65. Mayoreo: 10 fundas por $5.50. Perfecta para pristiños y rompopo.", "productos_ids": ["esp_012"], "no_debe": [] },\n    { "id": "qa_009", "tipo": "precio", "pregunta": "precio del aceite", "respuesta_esperada": "Aceite vegetal, botella 1 L: $1.85. Mayoreo: 6 botellas por $10.20 ($1.70 c/u).", "productos_ids": ["viv_005"], "no_debe": [] },\n    { "id": "qa_010", "tipo": "precio", "pregunta": "¿cuánto cuesta la cubeta de huevos?", "respuesta_esperada": "Cubeta de 30 huevos (mediano/grande): $4.00. Mayoreo: 5 cubetas por $18.50 ($3.70 c/u).", "productos_ids": ["viv_006"], "no_debe": [] },\n    { "id": "qa_011", "tipo": "precio", "pregunta": "¿a cómo el azúcar?", "respuesta_esperada": "Azúcar blanca, funda 1 kg: $1.30. Mayoreo: 10 fundas por $11.50 ($1.15 c/u).", "productos_ids": ["viv_004"], "no_debe": [] },\n    { "id": "qa_012", "tipo": "precio", "pregunta": "¿cuánto es el clavo de olor?", "respuesta_esperada": "Clavo de olor entero, sobre 20 g: $0.95. Mayoreo: 10 sobres por $8.00. Perfuma el rompopo y el pernil.", "productos_ids": ["esp_013"], "no_debe": [] },\n    { "id": "qa_013", "tipo": "precio", "pregunta": "precio del lomo fino", "respuesta_esperada": "Lomo fino de res: $4.50 la libra. Mayoreo: 5 libras por $21.50 ($4.30/lb). El corte más suave para fin de año.", "productos_ids": ["car_007"], "no_debe": [] },\n    { "id": "qa_014", "tipo": "precio", "pregunta": "¿cuánto cuesta el queso crema?", "respuesta_esperada": "Queso crema, tarrina 225 g: $1.19. Mayoreo: 6 tarrinas por $6.60 ($1.10 c/u). Base de dips navideños.", "productos_ids": ["lac_004"], "no_debe": [] },\n    { "id": "qa_015", "tipo": "caracteristicas", "pregunta": "¿para qué sirve el achiote en pepa?", "respuesta_esperada": "Es la semilla entera para hacer aceite de color: da el amarillo clásico al arroz y guisos. Funda 75 g a $0.65. Si lo quieres listo, tenemos achiote líquido 500 ml a $1.50.", "productos_ids": ["esp_006", "esp_007"], "no_debe": [] },\n    { "id": "qa_016", "tipo": "caracteristicas", "pregunta": "¿el comino es puro o mezclado?", "respuesta_esperada": "Es comino 100% puro, molido fino, sin mezclas. Aroma cálido, clave en guisos y carnes. Funda 50 g a $0.60.", "productos_ids": ["esp_001"], "no_debe": [] },\n    { "id": "qa_017", "tipo": "caracteristicas", "pregunta": "¿qué diferencia hay entre achiote en pepa y líquido?", "respuesta_esperada": "La pepa ($0.65, 75 g) es tradicional: tú preparas el aceite de color. El líquido ($1.50, 500 ml) ya está listo y ahorra tiempo. Mismo color y sabor.", "productos_ids": ["esp_006", "esp_007"], "no_debe": [] },\n    { "id": "qa_018", "tipo": "caracteristicas", "pregunta": "¿para qué sirve el ajonjolí?", "respuesta_esperada": "Son semillas de sésamo naturales: dan toque crujiente y aroma a pristiños y buñuelos. Funda 50 g a $0.74. Ojo: contiene sésamo (alérgeno).", "productos_ids": ["esp_016"], "no_debe": [] },\n    { "id": "qa_019", "tipo": "caracteristicas", "pregunta": "¿qué es el aliño completo?", "respuesta_esperada": "Es una mezcla licuada de ajo, cebolla y especias: el sazonador criollo todo-en-uno. Botella 500 g a $1.10. Te ahorra picar y sazonar.", "productos_ids": ["esp_008"], "no_debe": [] },\n    { "id": "qa_020", "tipo": "caracteristicas", "pregunta": "¿la cúrcuma fresca y en polvo son lo mismo?", "respuesta_esperada": "Es la misma planta. La fresca (raíz 200 g, $0.49) tiene sabor más vivo para rallar; el polvo (500 g, $3.62) es terroso y rinde mucho para color dorado.", "productos_ids": ["esp_014", "esp_015"], "no_debe": [] },\n    { "id": "qa_021", "tipo": "mayoreo", "pregunta": "¿si llevo 10 fundas de comino me haces precio?", "respuesta_esperada": "¡Claro! 10 fundas de 50 g por $5.00, te sale a $0.50 c/u en vez de $0.60. Ahorras $1.00.", "productos_ids": ["esp_001"], "no_debe": [] },\n    { "id": "qa_022", "tipo": "mayoreo", "pregunta": "¿cuánto por mayor la leche?", "respuesta_esperada": "Mayoreo de leche entera 1 L: 12 fundas por $10.80 ($0.90 c/u en vez de $1.00). Ideal para rompopo de las fiestas.", "productos_ids": ["viv_007"], "no_debe": [] },\n    { "id": "qa_023", "tipo": "mayoreo", "pregunta": "quiero 20 libras de arroz, ¿precio?", "respuesta_esperada": "20 libras = 2 paquetes de mayoreo de 10: $11.00 total ($0.55/lb). Si prefieres empacado, el saco de 5 kg está a $8.50.", "productos_ids": ["viv_001", "viv_003"], "no_debe": ["$12.00", "$0.60 x 20"] },\n    { "id": "qa_024", "tipo": "mayoreo", "pregunta": "¿a partir de cuántas unidades hay descuento en el ajo en polvo?", "respuesta_esperada": "Doypack 200 g: desde 6 unidades, $5.70 ($0.95 c/u). Funda comercial 500 g: desde 4, $16.80 ($4.20 c/u).", "productos_ids": ["esp_004", "esp_005"], "no_debe": [] },\n    { "id": "qa_025", "tipo": "mayoreo", "pregunta": "¿si compro 5 libras de lomo fino hay descuento?", "respuesta_esperada": "Sí: 5 libras por $21.50, te queda a $4.30/lb en vez de $4.50. Perfecto para la cena de fin de año.", "productos_ids": ["car_007"], "no_debe": [] },\n    { "id": "qa_026", "tipo": "mayoreo_trampa", "pregunta": "¿y si llevo solo 3 fundas de comino?", "respuesta_esperada": "Con 3 fundas aún no aplica mayoreo (mínimo 10): serían 3 × $0.60 = $1.80. Si llevas 10, te salen a $5.00 ($0.50 c/u).", "productos_ids": ["esp_001"], "no_debe": ["$5.00 por 3", "$1.50", "mayoreo aplicado a 3"] },\n    { "id": "qa_027", "tipo": "comparar", "pregunta": "¿qué me conviene más, comino de 50 g o de 200 g?", "respuesta_esperada": "Por gramo, el de 200 g rinde más: $0.0088/g vs $0.012/g del de 50 g (≈27% más barato). Si cocinas para fiestas, lleva el grande a $1.75.", "productos_ids": ["esp_001", "esp_002"], "no_debe": [] },\n    { "id": "qa_028", "tipo": "comparar_trampa", "pregunta": "¿mozzarella de 200 g o bloque de 500 g, cuál es más barato por gramo?", "respuesta_esperada": "Por gramo el paquete de 200 g es apenas más económico: $0.010/g vs $0.0106/g del bloque. El bloque de 500 g ($5.30) conviene si necesitas medio kilo de una vez para un evento.", "productos_ids": ["lac_002", "lac_003"], "no_debe": ["el bloque siempre es más barato", "500 g más barato por gramo"] },\n    { "id": "qa_029", "tipo": "comparar", "pregunta": "¿pollo entero o pechuga, qué es más económico?", "respuesta_esperada": "El entero es el más rendidor: $1.40/lb. Pechuga con hueso $1.75/lb y filete sin hueso $2.45/lb. Para horno navideño, el entero.", "productos_ids": ["car_001", "car_002", "car_003"], "no_debe": [] },\n    { "id": "qa_030", "tipo": "receta", "pregunta": "¿qué puedo cocinar con comino y achiote?", "respuesta_esperada": "Con eso haces arroz amarillo navideño (25 min, fácil): sofríes el achiote, agregas arroz, comino y caldo. También sirve para seco de pollo. ¿Te paso la receta completa?", "productos_ids": ["esp_001", "esp_006", "viv_001"], "no_debe": [] },\n    { "id": "qa_031", "tipo": "receta", "pregunta": "tengo canela y clavo, ¿qué hago?", "respuesta_esperada": "Con canela y clavo puedes hacer pristiños con miel, rompopo (ponche navideño) o arroz con leche. Los tres son clásicos de Navidad. ¿Cuál te antoja?", "productos_ids": ["esp_012", "esp_013"], "no_debe": [] },\n    { "id": "qa_032", "tipo": "receta", "pregunta": "¿cómo hago pristiños?", "respuesta_esperada": "Pristiños con miel (6 porciones, 60 min): amasa harina, huevos y mantequilla; corta rombos y fríe. Miel: hierve azúcar, agua, canela y clavo 10–15 min. Baña y espolvorea ajonjolí. De tu casa: sal y agua.", "productos_ids": ["viv_010", "viv_006", "lac_008", "viv_004", "esp_012", "esp_013", "esp_016"], "no_debe": ["precio de la sal", "precio del agua"] },\n    { "id": "qa_033", "tipo": "receta", "pregunta": "¿cómo se hace el rompopo?", "respuesta_esperada": "Rompopo (8 porciones, 25 min): hierve leche con canela y clavo; bate 4 yemas con azúcar, templa y cocina a fuego bajo sin hervir; agrega crema de leche y vainilla. Sirve frío. (Ron opcional, solo adultos).", "productos_ids": ["viv_007", "viv_006", "viv_004", "esp_012", "esp_013", "lac_007"], "no_debe": [] },\n    { "id": "qa_034", "tipo": "fiesta", "pregunta": "¿qué necesito para la cena de Navidad?", "respuesta_esperada": "Para una Navidad clásica: pernil de cerdo (pulpa $2.65/lb) con ajo, comino y clavo; arroz amarillo; y de postre pristiños o rompopo con canela y clavo. ¿Te armo el kit completo con precios?", "productos_ids": ["car_010", "esp_001", "esp_018", "esp_013", "esp_012", "viv_001"], "no_debe": ["pavo"] },\n    { "id": "qa_035", "tipo": "fiesta", "pregunta": "¿qué llevo para Año Nuevo?", "respuesta_esperada": "Para Año Nuevo: lentejas ($0.95/lb) para la abundancia 🍀, arroz, y un plato fuerte como lomo fino en salsa de pimienta y crema o estofado de res. Rompopo para el brindis. ¿Te cotizo?", "productos_ids": ["viv_008", "viv_001", "car_007", "car_006", "viv_007"], "no_debe": [] },\n    { "id": "qa_036", "tipo": "fiesta_kit", "pregunta": "ármame un kit navideño para 8 personas", "respuesta_esperada": "Kit Navidad (8 personas): pulpa cerdo 3 lb $7.95 + arroz 2 lb $1.20 + comino $0.60 + ajo en aceite $2.89 + canela $0.65 + clavo $0.95 + azúcar $1.30 + leche $1.00 + huevos $4.00 = $20.54. Rinde pernil, arroz y postre. ¿Lo confirmo?", "productos_ids": ["car_010", "viv_001", "esp_001", "esp_018", "esp_012", "esp_013", "viv_004", "viv_007", "viv_006"], "no_debe": [] },\n    { "id": "qa_037", "tipo": "fiesta", "pregunta": "¿algo dulce para los niños en Navidad?", "respuesta_esperada": "Para los peques: parfait de yogur con canela (10 min, fácil) o arroz con leche navideño. Yogur griego con fruta $1.55 el vaso. Sin alcohol, a diferencia del rompopo tradicional.", "productos_ids": ["lac_006", "lac_005", "esp_012", "viv_001", "viv_007"], "no_debe": [] },\n    { "id": "qa_038", "tipo": "confirmacion", "pregunta": "confirmo: 2 libras de arroz y 1 comino de 50 g", "respuesta_esperada": "Pedido: arroz 2 lb $1.20 + comino 50 g $0.60 = $1.80. Con eso haces arroz amarillo navideño 🎄. Te falta achiote ($0.65) y caldo ($0.15); ¿los agrego?", "productos_ids": ["viv_001", "esp_001"], "no_debe": [] },\n    { "id": "qa_039", "tipo": "confirmacion_mayoreo", "pregunta": "listo, llevo 10 fundas de comino y 1 aceite", "respuesta_esperada": "Pedido: comino 10 fundas (mayoreo) $5.00 + aceite 1 L $1.85 = $6.85. Te sirve para arroz amarillo o seco de pollo. ¿Te paso la receta?", "productos_ids": ["esp_001", "viv_005"], "no_debe": ["$6.00 por el comino", "$7.85"] },\n    { "id": "qa_040", "tipo": "confirmacion", "pregunta": "confirmo 3 libras de pulpa de cerdo, 1 ajo en aceite y 1 canela", "respuesta_esperada": "Pedido: pulpa 3 lb $7.95 + ajo en aceite $2.89 + canela $0.65 = $11.49. Receta: cerdo al horno navideño. Te falta clavo ($0.95) y laurel ($0.45); ¿los sumo?", "productos_ids": ["car_010", "esp_018", "esp_012"], "no_debe": [] },\n    { "id": "qa_041", "tipo": "confirmacion_mayoreo", "pregunta": "dale, 12 leches y 1 azúcar", "respuesta_esperada": "Pedido: leche 12 fundas (mayoreo) $10.80 + azúcar 1 kg $1.30 = $12.10. Ideal para rompopo. Te faltan huevos, canela, clavo y crema de leche; ¿te los cotizo?", "productos_ids": ["viv_007", "viv_004"], "no_debe": ["$12.00 por la leche", "$13.30"] },\n    { "id": "qa_042", "tipo": "no_existe", "pregunta": "¿tienes pavo?", "respuesta_esperada": "Pavo no manejamos por ahora. Para la cena navideña te recomiendo pollo entero a $1.40/lb, que queda delicioso al horno con nuestras especias. 🎄", "productos_ids": ["car_001"], "no_debe": ["precio del pavo", "$ pavo", "pavo a $"] },\n    { "id": "qa_043", "tipo": "no_existe", "pregunta": "¿vendes panela?", "respuesta_esperada": "Panela no tenemos en catálogo. Para la miel de pristiños puedes usar azúcar blanca ($1.30 el kg); la panela queda opcional de tu casa.", "productos_ids": ["viv_004"], "no_debe": ["panela a $", "precio de la panela"] },\n    { "id": "qa_044", "tipo": "no_existe", "pregunta": "¿cuánto cuesta el tomate?", "respuesta_esperada": "Tomate fresco no vendemos; es de tu cocina 🍅. Para la base del refrito tenemos aliño completo (ajo, cebolla y especias) a $1.10 la botella.", "productos_ids": ["esp_008"], "no_debe": ["tomate a $", "$0. tomate", "precio del tomate"] },\n    { "id": "qa_045", "tipo": "no_existe", "pregunta": "¿tienes mote?", "respuesta_esperada": "Mote no manejamos; es acompañamiento de casa para la fritada. Lo que sí tenemos es la pulpa de cerdo ($2.65/lb) y las especias para una fritada ecuatoriana completa.", "productos_ids": ["car_010", "esp_001"], "no_debe": ["mote a $", "precio del mote"] },\n    { "id": "qa_046", "tipo": "alergia", "pregunta": "soy alérgico al gluten, ¿qué especias puedo usar?", "respuesta_esperada": "Sin gluten puedes usar comino, pimienta, ajo en polvo, canela, clavo, orégano, laurel y achiote. Evita el caldo de gallina en cubos (contiene gluten y soya) y la harina de trigo.", "productos_ids": ["esp_001", "esp_003", "esp_004", "esp_012", "esp_013", "esp_009", "viv_010"], "no_debe": ["el caldo es sin gluten"] },\n    { "id": "qa_047", "tipo": "alergia", "pregunta": "¿el ajonjolí tiene alérgenos?", "respuesta_esperada": "Sí: el ajonjolí es semilla de sésamo, un alérgeno común. Si eres alérgico al sésamo, evítalo. Para otras recetas sin sésamo tengo canela, clavo y especias puras.", "productos_ids": ["esp_016"], "no_debe": ["el ajonjolí no tiene alérgenos"] },\n    { "id": "qa_048", "tipo": "alergia", "pregunta": "¿qué productos tienen lácteos?", "respuesta_esperada": "Contienen lácteos: leche, queso fresco, mozzarella, queso crema, yogures, crema de leche y mantequilla. Si hay intolerancia, evítalos; no manejamos versión sin lactosa.", "productos_ids": ["viv_007", "lac_001", "lac_002", "lac_003", "lac_004", "lac_005", "lac_006", "lac_007", "lac_008"], "no_debe": ["tenemos leche sin lactosa"] },\n    { "id": "qa_049", "tipo": "stock", "pregunta": "¿queda suficiente arroz para un evento?", "respuesta_esperada": "Sí, tenemos buen stock: 200 libras sueltas, 60 sacos de 2 kg y 40 de 5 kg. Para un evento te conviene el saco de 5 kg ($8.50) o mayoreo de 10 libras ($5.50).", "productos_ids": ["viv_001", "viv_002", "viv_003"], "no_debe": [] },\n    { "id": "qa_050", "tipo": "presupuesto", "pregunta": "tengo $5, ¿qué me alcanza para una cena sencilla?", "respuesta_esperada": "Con $5 te alcanza: arroz 2 lb $1.20 + lenteja 1 lb $0.95 + comino $0.60 + achiote $0.65 + caldo $0.15 + pollo 1 lb $1.40 = $4.95. Rinde lentejas con arroz y pollo. 🍀", "productos_ids": ["viv_001", "viv_008", "esp_001", "esp_006", "esp_009", "car_001"], "no_debe": ["total mayor a $5"] }\n  ]\n}'


# ===== entrada hosted (agent ya cargado por Agentverse) =====
import asyncio
import hashlib
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


RAIZ = Path(__file__).resolve().parent


def _asegurar_datos() -> None:
    carpeta = RAIZ / "data" / "raw"
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        for nombre, contenido in (
            ("productos.json", PRODUCTOS_JSON),
            ("categorias.json", CATEGORIAS_JSON),
            ("recetas.json", RECETAS_JSON),
            ("qa_dataset.json", QA_DATASET_JSON),
        ):
            destino = carpeta / nombre
            try:
                if not destino.exists() or destino.read_text(encoding="utf-8") != contenido:
                    destino.write_text(contenido, encoding="utf-8")
            except OSError as error:
                print(f"[hosted] no se pudo escribir {nombre}: {type(error).__name__}", flush=True)
    except OSError as error:
        print(f"[hosted] sin carpeta de datos: {type(error).__name__}", flush=True)


_asegurar_datos()

from uagents import Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)


catalogo = cargar_catalogo(RAIZ / "data" / "raw")
protocolo = Protocol(spec=chat_protocol_spec)

_MEMORIA_RESPALDO: dict = {}


def _clave_sesion(remitente: str) -> str:
    return "sesion:" + hashlib.sha256(str(remitente).encode("utf-8")).hexdigest()[:24]


def _cargar_sesion(ctx: Context, remitente: str) -> dict:
    """Sesion por remitente desde Agent Storage, con respaldo en memoria."""
    datos = None
    try:
        datos = ctx.storage.get(_clave_sesion(remitente)) if ctx is not None else None
    except Exception:
        datos = None
    if not isinstance(datos, dict):
        datos = _MEMORIA_RESPALDO.get(remitente) or {}
    items = datos.get("items") if isinstance(datos.get("items"), dict) else {}
    items_limpios = {
        str(k): int(v)
        for k, v in items.items()
        if isinstance(v, int) and not isinstance(v, bool) and v >= 1
    }
    return {
        "carrito": Carrito(catalogo=catalogo, items=items_limpios),
        "producto_pendiente_id": datos.get("pendiente"),
        "aviso_pendiente": datos.get("aviso") if isinstance(datos.get("aviso"), dict) else None,
        "esperando_confirmacion": bool(datos.get("esperando")),
        "ultimo_producto_id": datos.get("ultimo"),
        "historial": [""] * int(datos.get("n_turno") or 0),
        "usuario_modelo": (
            "agente-" + hashlib.sha256(str(remitente).encode("utf-8")).hexdigest()[:12]
        ),
    }


def _guardar_sesion(ctx: Context, remitente: str, sesion: dict) -> None:
    carrito = sesion.get("carrito")
    items = getattr(carrito, "items", None)
    datos = {
        "items": dict(items) if isinstance(items, dict) else {},
        "pendiente": sesion.get("producto_pendiente_id"),
        "aviso": sesion.get("aviso_pendiente"),
        "esperando": bool(sesion.get("esperando_confirmacion")),
        "ultimo": sesion.get("ultimo_producto_id"),
        "n_turno": len(sesion.get("historial") or []),
        "usuario_modelo": sesion.get("usuario_modelo"),
    }
    _MEMORIA_RESPALDO[remitente] = datos
    try:
        if ctx is not None:
            ctx.storage.set(_clave_sesion(remitente), datos)
    except Exception:
        pass


def _plazo_desde_entorno() -> float:
    try:
        return min(float(os.environ.get("AGENT_SLA_SECONDS") or 15.0), 12.0)
    except (TypeError, ValueError):
        return 12.0


@protocolo.on_message(ChatMessage)
async def responder(ctx: Context, remitente: str, mensaje: ChatMessage):
    await ctx.send(
        remitente,
        ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc),
            acknowledged_msg_id=mensaje.msg_id,
        ),
    )
    texto = "".join(
        item.text for item in mensaje.content if isinstance(item, TextContent)
    ).strip()
    if not texto:
        return
    sesion = _cargar_sesion(ctx, remitente)
    inicio = time.perf_counter()
    resultado = await asyncio.to_thread(
        procesar_mensaje,
        texto,
        catalogo,
        plazo_segundos=_plazo_desde_entorno(),
        sesion=sesion,
        remitente=remitente,
    )
    _guardar_sesion(ctx, remitente, sesion)
    metricas = resultado.metricas or {}
    print(
        f"[hosted] atendido en {round((time.perf_counter() - inicio) * 1000, 1)} ms"
        f" modo={resultado.modo} modelo_ms={metricas.get('latencia_ms')}"
        f" tokens={metricas.get('tokens_entrada')}/{metricas.get('tokens_salida')}",
        flush=True,
    )
    await ctx.send(
        remitente,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid4(),
            content=[TextContent(type="text", text=resultado.respuesta)],
        ),
    )


@protocolo.on_message(ChatAcknowledgement)
async def manejar_acuse(ctx: Context, remitente: str, acuse: ChatAcknowledgement):
    ctx.logger.debug("Acuse recibido por %s", acuse.acknowledged_msg_id)


agent.include(protocolo, publish_manifest=True)
print(f"[hosted] datos listos: {len(catalogo.productos)} productos", flush=True)
