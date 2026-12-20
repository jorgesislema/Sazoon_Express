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

from __future__ import annotations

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
