"""Prueba de humo de punta a punta (P06), con modelo falso y sin red.

Corre 5 pedidos por el agente local (interpretar, armar, total y
receta en un solo mensaje) y muestra una tabla de tiempos. El modelo
es un transporte falso inyectado: no se llama a ningún proveedor.

Uso: ``python scripts/prueba_humo.py``
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ))

from agent.manejador import procesar_mensaje
from sazon import ConfigLLM, cargar_catalogo, registrar_paso
from sazon.datos import formato_dinero

CONFIG_FALSA = ConfigLLM(
    api_key="clave-falsa-para-pruebas",
    base_url="https://ejemplo.invalid/v1",
    model_id="modelo-falso-1",
    timeout_seconds=5,
)


def _transporte_falso(contenido: str):
    """Transporte de mentira con la forma de respuesta del proveedor."""

    def transporte(config, payload, timeout):
        return {
            "model": "modelo-falso-1",
            "choices": [{"message": {"role": "assistant", "content": contenido}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }

    return transporte


# (nombre, texto del cliente, lo que responde el modelo falso)
CASOS = [
    (
        "pedido_modelo",
        "1 lb de arroz, comino y achiote",
        '{"items": [{"producto_id": "viv_001", "cantidad": 1},'
        ' {"producto_id": "esp_001", "cantidad": 1},'
        ' {"producto_id": "esp_006", "cantidad": 1}], "no_entendidos": []}',
    ),
    (
        "precio_plantilla",
        "¿cuánto cuesta el comino?",
        '{"items": [], "no_entendidos": []}',  # no se llama: manda la plantilla
    ),
    (
        "no_existe",
        "quiero pavo",
        '{"items": [], "no_entendidos": ["pavo"]}',
    ),
    (
        "reglas_sin_modelo",
        "2 fundas de comino, tres huevos",
        '{"items": [], "no_entendidos": []}',
    ),
    (
        "saludo",
        "hola",
        '{"items": [], "no_entendidos": []}',
    ),
]


def correr_casos(catalogo) -> list[dict]:
    """Corre los 5 casos y devuelve las filas de la tabla (con errores anotados)."""
    filas: list[dict] = []
    for nombre, texto, contenido in CASOS:
        try:
            resultado = procesar_mensaje(
                texto,
                catalogo,
                plazo_segundos=15,
                config=CONFIG_FALSA,
                transporte=_transporte_falso(contenido),
            )
            registrar_paso(f"prueba_humo_{nombre}", resultado.tiempo_ms, resultado.modo)
            filas.append(
                {
                    "nombre": nombre,
                    "pedido": texto,
                    "modo": resultado.modo,
                    "tiempo_ms": resultado.tiempo_ms,
                    "total": (
                        formato_dinero(resultado.total)
                        if resultado.total is not None
                        else "—"
                    ),
                    "receta_id": resultado.receta_id or "—",
                    "ok": True,
                    "error": "",
                }
            )
        except Exception as error:  # el humo sigue y reporta el caso fallido
            filas.append(
                {
                    "nombre": nombre,
                    "pedido": texto,
                    "modo": "error",
                    "tiempo_ms": 0.0,
                    "total": "—",
                    "receta_id": "—",
                    "ok": False,
                    "error": f"{type(error).__name__}: {error}",
                }
            )
    return filas


def main() -> int:
    catalogo = cargar_catalogo(RAIZ / "data" / "raw")
    filas = correr_casos(catalogo)

    print("Sazón Express — prueba de humo (modelo falso, sin red al proveedor)")
    print(f"{'#':<3} {'Pedido':<38} {'Modo':<10} {'Tiempo ms':>10}  {'Total':<8} Receta")
    total_ms = 0.0
    for indice, fila in enumerate(filas, start=1):
        total_ms += fila["tiempo_ms"]
        pedido = fila["pedido"][:37]
        print(
            f"{indice:<3} {pedido:<38} {fila['modo']:<10} {fila['tiempo_ms']:>10.1f}"
            f"  {fila['total']:<8} {fila['receta_id']}"
        )
        if fila["error"]:
            print(f"    ERROR en {fila['nombre']}: {fila['error']}")
    print(
        f"\nCasos: {len(filas)} | tiempo total medido: {total_ms:.1f} ms | "
        "registro local: logs/telemetria.jsonl"
    )
    return 0 if all(fila["ok"] for fila in filas) else 1


if __name__ == "__main__":
    sys.exit(main())
