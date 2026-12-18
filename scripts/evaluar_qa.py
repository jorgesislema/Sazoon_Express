"""Evaluación de los 50 casos de ``qa_dataset.json`` (P06), sin modelo real.

Por defecto responde solo con plantillas y el respaldo sin IA
(``plazo_segundos=0``: determinista y con costo cero) y aplica el
criterio de aceptación de P06 a cada caso:

(a) todo monto con ``$`` de la respuesta es un precio del catálogo
    (unitario o de paquete) o un subtotal/total calculado por el
    programa para ese caso, y
(b) la respuesta no contiene nada de la lista ``no_debe`` del caso.

Ojo: pasar este criterio formal no equivale a que la respuesta sea
semánticamente igual a ``respuesta_esperada``; el reporte lo dice y
lista los fallos con su motivo. Una corrida con el modelo real
requiere aprobación expresa y no está en este script.

Uso: ``python scripts/evaluar_qa.py``
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from sazon import Catalogo, cargar_catalogo, crear_carrito, registrar_paso, resumen
from sazon.datos import formato_dinero
from sazon.ui.logica import procesar_texto

_PATRON_MONTO = re.compile(r"\$\s*(\d+(?:\.\d+)?)")
_CENTAVO = Decimal("0.01")


def extraer_montos(texto: str) -> list[Decimal]:
    """Montos con ``$`` de una respuesta, redondeados al centavo."""
    return [Decimal(monto).quantize(_CENTAVO) for monto in _PATRON_MONTO.findall(texto)]


def montos_permitidos(catalogo: Catalogo, carrito) -> set[Decimal]:
    """Precios del catálogo más los subtotales y total calculados para el caso."""
    permitidos: set[Decimal] = set()
    for producto in catalogo.productos.values():
        if producto.get("precio_unitario") is not None:
            permitidos.add(Decimal(str(producto["precio_unitario"])).quantize(_CENTAVO))
        if producto.get("precio_mayor") is not None:
            permitidos.add(Decimal(str(producto["precio_mayor"])).quantize(_CENTAVO))
    detalle = resumen(catalogo, carrito)
    permitidos.add(detalle["total"].quantize(_CENTAVO))
    for linea in detalle["lineas"]:
        permitidos.add(linea["subtotal"].quantize(_CENTAVO))
    return permitidos


def dictaminar(respuesta: str, permitidos: set[Decimal], no_debe: list) -> tuple[bool, list[str]]:
    """Aplica el criterio (a) precios y (b) ``no_debe`` a una respuesta dada."""
    motivos: list[str] = []
    desconocidos = sorted({m for m in extraer_montos(respuesta) if m not in permitidos})
    for monto in desconocidos:
        motivos.append(f"precio no permitido: {formato_dinero(monto)}")
    texto = (respuesta or "").casefold()
    for fragmento in no_debe or []:
        if str(fragmento).casefold() in texto:
            motivos.append(f"contiene no_debe: {fragmento!r}")
    if not str(respuesta or "").strip():
        motivos.append("respuesta vacía")
    return (not motivos), motivos


def responder_sin_modelo(pregunta: str, catalogo: Catalogo) -> tuple[str, set[Decimal], str]:
    """Responde con plantillas/respaldo (plazo 0) y devuelve lo permitido."""
    resultado = procesar_texto(
        pregunta, catalogo, crear_carrito(catalogo), "es", plazo_segundos=0
    )
    return resultado.respuesta_tienda, montos_permitidos(catalogo, resultado.carrito), resultado.modo


def evaluar_caso(caso: dict, catalogo: Catalogo) -> dict:
    """Evalúa un caso de QA y devuelve su veredicto con el tiempo medido."""
    inicio = time.perf_counter()
    respuesta, permitidos, modo = responder_sin_modelo(caso.get("pregunta", ""), catalogo)
    pasa, motivos = dictaminar(respuesta, permitidos, caso.get("no_debe", []))
    return {
        "id": caso.get("id", ""),
        "tipo": caso.get("tipo", ""),
        "modo": modo,
        "pasa": pasa,
        "motivos": motivos,
        "respuesta": respuesta,
        "tiempo_ms": round((time.perf_counter() - inicio) * 1000, 3),
    }


def evaluar_todos(catalogo: Catalogo, casos: list[dict]) -> tuple[list[dict], dict, int]:
    """Evalúa todo y resume por tipo (conservando el orden de aparición)."""
    resultados = [evaluar_caso(caso, catalogo) for caso in casos]
    por_tipo: dict[str, list[int]] = {}
    for resultado in resultados:
        acumulado = por_tipo.setdefault(resultado["tipo"], [0, 0])
        acumulado[1] += 1
        if resultado["pasa"]:
            acumulado[0] += 1
    sin_modelo = sum(1 for resultado in resultados if resultado["modo"] != "modelo")
    return resultados, por_tipo, sin_modelo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluación QA de Sazón Express (P06)")
    parser.add_argument(
        "--qa",
        default=str(RAIZ / "data" / "raw" / "qa_dataset.json"),
        help="Ruta al qa_dataset.json (por defecto data/raw/qa_dataset.json)",
    )
    args = parser.parse_args(argv)

    datos = json.loads(Path(args.qa).read_text(encoding="utf-8"))
    casos = datos.get("casos", [])
    catalogo = cargar_catalogo(RAIZ / "data" / "raw")

    inicio = time.perf_counter()
    resultados, por_tipo, sin_modelo = evaluar_todos(catalogo, casos)
    for resultado in resultados:
        registrar_paso(f"qa_{resultado['id']}", resultado["tiempo_ms"], resultado["modo"])
    total_ms = round((time.perf_counter() - inicio) * 1000, 1)

    print("Evaluación QA — criterio P06: (a) precios del catálogo o calculados, (b) nada de no_debe")
    print("Método: solo plantillas y respaldo sin IA (sin modelo real, costo cero)")
    print(f"{'Tipo':<20} Pasan")
    for tipo, (pasan, total) in por_tipo.items():
        print(f"{tipo:<20} {pasan:>2}/{total:<2}")

    fallos = [resultado for resultado in resultados if not resultado["pasa"]]
    if fallos:
        print("\nFallos:")
        for resultado in fallos:
            print(
                f"- {resultado['id']} ({resultado['tipo']}): "
                + "; ".join(resultado["motivos"])
            )
            print(f"  Respuesta: {resultado['respuesta'][:140]}")

    total_pasan = sum(1 for resultado in resultados if resultado["pasa"])
    print(
        f"\nTotal: {total_pasan}/{len(resultados)} pasan el criterio P06 | "
        f"respondidos sin modelo: {sin_modelo}/{len(resultados)} | "
        f"tiempo total: {total_ms:.1f} ms"
    )
    print(
        "Nota: pasar es cumplir (a) y (b); no garantiza igualdad semántica "
        "con respuesta_esperada."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
