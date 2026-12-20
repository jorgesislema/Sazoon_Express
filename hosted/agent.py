"""Punto de entrada hosted en Agentverse (generado por scripts/build_hosted.py).

Usa el `agent` ya cargado por el Hosted (Agent(...) seria solo un
envoltorio y su configuracion se ignora). Sin semilla, sin mailbox
propio y sin leer .env: las variables vienen del entorno (Agent
Settings). Los datos van como modulos Python (sazon/datos_cargados.py)
y este arranque los escribe como .json en data/raw/ para reutilizar
`cargar_catalogo` tal cual.
"""

import asyncio
import hashlib
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from sazon.datos_cargados import (
    CATEGORIAS_JSON,
    PRODUCTOS_JSON,
    QA_DATASET_JSON,
    RECETAS_JSON,
)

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

from manejador import procesar_mensaje
from sazon.carrito import Carrito
from sazon.datos import cargar_catalogo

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
