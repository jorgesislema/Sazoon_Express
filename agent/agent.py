"""Agente de SaborAndino para Fetch.ai / ASI:One (P05).

Protocolo de chat: al llegar un mensaje se responde AL INSTANTE con
el acuse (``ChatAcknowledgement``) y después se procesa el pedido con
el núcleo (vía ``manejador``), todo bajo un plazo duro de 15 segundos
(marcado por ``AGENT_SLA_SECONDS`` en ``.env``) con respaldo sin IA.

La semilla (``AGENT_SEED``) solo vive en ``.env`` y no se cambia
nunca: de ella salen la dirección y la identidad del agente. Este
archivo no registra ni publica nada por sí solo: el registro en
Agentverse lo aprueba la persona usuaria (pasos en ``agent/README.md``
y en ``docs/trazabilidad/T05_agente.md``).

Modo local sin red, útil para probar sin levantar uAgents:

    python agent/agent.py --local-test "1 lb de arroz, comino y achiote"
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

RAIZ = Path(__file__).resolve().parents[1]
# Ejecutar como script o como módulo: quedan a mano el núcleo y el manejador.
for _ruta in (RAIZ / "src", RAIZ / "agent"):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

from sazon.datos import cargar_catalogo
from sazon.llm import _leer_dotenv
from sazon.telemetria import registrar_paso

from manejador import detectar_idioma, procesar_mensaje

NOMBRE_AGENTE = "sazon-express"
_SEEDS_PLACEHOLDER = {"", "change-me", "replace-with-a-unique-random-seed-phrase"}

MENSAJE_TIMEOUT = {
    "es": "Tardé demasiado en procesar eso y no quiero hacerte esperar. "
    "Intenta de nuevo con un pedido corto, por ejemplo: 1 lb de arroz, comino y achiote.",
    "en": "That took too long and I don't want to keep you waiting. "
    "Please try again with a short order, for example: 1 lb of rice, cumin and achiote.",
}


def _valor_entorno(nombre: str) -> str:
    """Variable del entorno; si falta, se lee del ``.env`` de la raíz (sin imprimirla)."""
    return os.environ.get(nombre) or _leer_dotenv(RAIZ / ".env").get(nombre, "")


def _float_env(nombre: str, defecto: float) -> float:
    """Número flotante positivo desde el entorno, o el defecto si no sirve."""
    crudo = _valor_entorno(nombre).strip()
    try:
        valor = float(crudo)
    except ValueError:
        return defecto
    return valor if valor > 0 else defecto


def _int_env(nombre: str, defecto: int) -> int:
    """Entero positivo desde el entorno, o el defecto si no sirve."""
    crudo = _valor_entorno(nombre).strip()
    try:
        valor = int(crudo)
    except ValueError:
        return defecto
    return valor if valor > 0 else defecto


def es_seed_placeholder(semilla: str) -> bool:
    """True si la semilla falta o es un marcador del ejemplo (no sirve)."""
    limpia = str(semilla or "").strip()
    return limpia in _SEEDS_PLACEHOLDER or limpia.startswith("replace-with")


def extraer_texto(contenido: Sequence[object]) -> str:
    """Junta las partes de texto del mensaje e ignora los marcos de sesión."""
    partes: list[str] = []
    for item in contenido:
        if getattr(item, "type", "") == "text":
            texto = getattr(item, "text", None)
            if isinstance(texto, str) and texto.strip():
                partes.append(texto.strip())
    return "\n".join(partes).strip()


async def manejar_texto(
    texto: str,
    catalogo,
    *,
    sla_segundos: float | None = None,
    **kwargs_procesar,
) -> str:
    """Procesa un texto con plazo duro y respaldo corto si se pasa del tiempo.

    El núcleo ya reparte el plazo entre su timeout y el respaldo sin
    IA (P03); este guard es la segunda barrera, igual que en el
    starter oficial: si ni así termina a tiempo, se responde breve.
    """
    plazo = _float_env("AGENT_SLA_SECONDS", 15.0) if sla_segundos is None else sla_segundos
    inicio = time.perf_counter()
    try:
        resultado = await asyncio.wait_for(
            asyncio.to_thread(
                procesar_mensaje,
                texto,
                catalogo,
                # Presupuesto total del mensaje (P11 Cambio 5): 12 s.
                plazo_segundos=min(plazo, 12.0),
                **kwargs_procesar,
            ),
            timeout=plazo,
        )
        # Telemetría local (P06+P11): paso, tiempo, modo y tokens; nunca el texto.
        metricas = resultado.metricas or {}
        registrar_paso(
            "procesar_mensaje",
            resultado.tiempo_ms,
            resultado.modo,
            ms_modelo=metricas.get("latencia_ms"),
            tokens_entrada=metricas.get("tokens_entrada"),
            tokens_salida=metricas.get("tokens_salida"),
        )
        return resultado.respuesta
    except TimeoutError:
        registrar_paso(
            "procesar_mensaje", (time.perf_counter() - inicio) * 1000, "respaldo"
        )
        return MENSAJE_TIMEOUT[detectar_idioma(texto or "")]


def crear_uagent(catalogo=None):
    """Construye el agente uAgents con el Chat Protocol (sin levantarlo).

    La semilla se valida antes de importar uAgents, para que el error
    sea claro también sin el paquete instalado. Con la semilla real
    hace falta ``pip install -r requirements.txt`` (uagents).
    """
    semilla = _valor_entorno("AGENT_SEED").strip()
    if es_seed_placeholder(semilla):
        raise ValueError(
            "Falta una AGENT_SEED única en .env (nunca la cambies después). "
            'Genérala con: python3 -c "import secrets; print(secrets.token_hex(24))"'
        )

    from uagents import Agent, Context, Protocol
    from uagents_core.contrib.protocols.chat import (
        ChatAcknowledgement,
        ChatMessage,
        EndSessionContent,
        StartSessionContent,
        TextContent,
        chat_protocol_spec,
    )

    if catalogo is None:
        catalogo = cargar_catalogo(RAIZ / "data" / "raw")
    plazo = _float_env("AGENT_SLA_SECONDS", 15.0)

    agente = Agent(
        name=_valor_entorno("AGENT_NAME").strip() or NOMBRE_AGENTE,
        seed=semilla,
        port=_int_env("AGENT_PORT", 8001),
        mailbox=_valor_entorno("AGENT_MAILBOX").strip().lower() != "false",
    )
    protocolo = Protocol(spec=chat_protocol_spec)
    sesiones: dict[str, dict] = {}  # P16: memoria por remitente (carrito, últimos 6 mensajes)

    @protocolo.on_message(ChatMessage)
    async def manejar_mensaje(ctx: Context, remitente: str, mensaje: ChatMessage):
        # 1. Acuse al instante: ASI:One sabe que el agente está vivo.
        await ctx.send(
            remitente,
            ChatAcknowledgement(
                timestamp=datetime.now(timezone.utc),
                acknowledged_msg_id=mensaje.msg_id,
            ),
        )
        # 2. Marcos de sesión solo se registran; el texto manda.
        for item in mensaje.content:
            if isinstance(item, StartSessionContent):
                ctx.logger.info("Sesión de chat iniciada (msg_id=%s)", mensaje.msg_id)
            elif isinstance(item, EndSessionContent):
                ctx.logger.info("Sesión de chat terminada (msg_id=%s)", mensaje.msg_id)

        texto = extraer_texto(mensaje.content)
        if not texto:
            return

        # 3. Pedido con el núcleo, bajo el plazo duro, en un solo mensaje.
        inicio = time.perf_counter()
        respuesta = await manejar_texto(
            texto,
            catalogo,
            sla_segundos=plazo,
            sesion=sesiones.setdefault(remitente, {}),
            remitente=remitente,
        )
        ctx.logger.info(
            "Pedido atendido en %.1f ms (%d caracteres de respuesta)",
            (time.perf_counter() - inicio) * 1000,
            len(respuesta),
        )
        await ctx.send(
            remitente,
            ChatMessage(
                timestamp=datetime.now(timezone.utc),
                msg_id=uuid4(),
                content=[TextContent(type="text", text=respuesta)],
            ),
        )

    @protocolo.on_message(ChatAcknowledgement)
    async def manejar_acuse(ctx: Context, remitente: str, acuse: ChatAcknowledgement):
        # Solo constancia de recibo: no se actúa sobre los acuses entrantes.
        ctx.logger.debug("Acuse recibido por %s", acuse.acknowledged_msg_id)

    agente.include(protocolo, publish_manifest=True)
    return agente


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente Sazón Express para ASI:One (P05)")
    parser.add_argument(
        "--local-test",
        type=str,
        default=None,
        help="Procesa un mensaje con el manejador local y termina, sin levantar uAgents.",
    )
    args = parser.parse_args()
    catalogo = cargar_catalogo(RAIZ / "data" / "raw")

    if args.local_test is not None:
        print(asyncio.run(manejar_texto(args.local_test, catalogo)))
        return

    agente = crear_uagent(catalogo)
    print(f"Agente en marcha: {agente.name}")
    print(f"Dirección Agentverse: {agente.address}")
    print(f"Perfil: https://agentverse.ai/agents/details/{agente.address}/profile")
    agente.run()


if __name__ == "__main__":
    main()
