"""Sonda de capacidades para un Hosted Agent de Agentverse (P17 Parte A).

Pegar este archivo como `agent.py` en un Hosted Agent de PRUEBA (agente
aparte, desechable; no es el agente de Sazon Express). Al arrancar y con
cada mensaje imprime en los logs, sin secretos:

a. Si puede abrir un .json subido junto al codigo (datos_ejemplo.json).
b. Si `requests` y `urllib.request` salen a internet (https://example.com).
c. Si `os.environ` lee PROBE_VAR puesta en Agent Settings.
d. Si importa los modulos de la biblioteca estandar que usa el proyecto.
e. Cuanto tarda en arrancar y en responder a un mensaje por ASI:One.
f. Extra: si puede escribir un archivo en disco.
"""

import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from uuid import uuid4

_INICIO = time.time()

# En hosted, `Agent(...)` es solo un envoltorio del agente ya cargado:
# la configuracion propia se ignora (docs oficiales de Agentverse).
from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)

agent = Agent()
protocolo = Protocol(spec=chat_protocol_spec)


def _probar_json() -> str:
    for ruta in ("datos_ejemplo.json", "hosted_probe/datos_ejemplo.json", "./datos_ejemplo.json"):
        try:
            with open(ruta, encoding="utf-8") as archivo:
                datos = json.load(archivo)
            return f"json OK ({ruta}): valor={datos.get('valor')!r}"
        except Exception as error:  # se reporta tal cual, sin secretos
            ultimo = f"json FALLA ({ruta}): {type(error).__name__}: {error}"
    return ultimo


def _probar_red() -> list[str]:
    lineas = []
    try:
        import requests

        respuesta = requests.get("https://example.com", timeout=5)
        lineas.append(f"requests OK: HTTP {respuesta.status_code}")
    except Exception as error:
        lineas.append(f"requests FALLA: {type(error).__name__}: {error}")
    try:
        solicitud = urllib.request.Request(
            "https://example.com", headers={"User-Agent": "sazon-probe/1.0"}
        )
        with urllib.request.urlopen(solicitud, timeout=5) as respuesta:
            cuerpo = respuesta.read(60).decode("utf-8", errors="ignore")
            lineas.append(f"urllib OK: HTTP {respuesta.status} {cuerpo[:40]!r}")
    except Exception as error:
        lineas.append(f"urllib FALLA: {type(error).__name__}: {error}")
    return lineas


def _probar_entorno() -> str:
    return f"entorno PROBE_VAR={os.environ.get('PROBE_VAR')!r}"


def _probar_imports() -> str:
    modulos = [
        "decimal", "difflib", "unicodedata", "dataclasses", "json",
        "re", "hashlib", "datetime", "pathlib",
    ]
    resultados = []
    for nombre in modulos:
        try:
            __import__(nombre)
            resultados.append(f"{nombre}=OK")
        except Exception as error:
            resultados.append(f"{nombre}=FALLA({type(error).__name__})")
    return "imports " + ", ".join(resultados)


def _probar_escritura() -> str:
    try:
        with open("probe_write.txt", "w", encoding="utf-8") as archivo:
            archivo.write("hola")
        return "escritura OK (probe_write.txt)"
    except Exception as error:
        return f"escritura FALLA: {type(error).__name__}: {error}"


def _resumen() -> str:
    lineas = [
        f"[PROBE] arranque_segundos={round(time.time() - _INICIO, 3)}",
        f"[PROBE] {_probar_json()}",
        f"[PROBE] {_probar_entorno()}",
        f"[PROBE] {_probar_imports()}",
        f"[PROBE] {_probar_escritura()}",
    ]
    lineas.extend(f"[PROBE] {linea}" for linea in _probar_red())
    return "\n".join(lineas)


print(_resumen(), flush=True)


@protocolo.on_message(ChatMessage)
async def responder(ctx: Context, remitente: str, mensaje: ChatMessage):
    inicio = time.perf_counter()
    await ctx.send(
        remitente,
        ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc),
            acknowledged_msg_id=mensaje.msg_id,
        ),
    )
    texto = _resumen()
    texto = f"{texto}\n[PROBE] respuesta_ms={round((time.perf_counter() - inicio) * 1000, 1)}"
    print(texto, flush=True)
    await ctx.send(
        remitente,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid4(),
            content=[TextContent(type="text", text=texto)],
        ),
    )


@protocolo.on_message(ChatAcknowledgement)
async def manejar_acuse(ctx: Context, remitente: str, acuse: ChatAcknowledgement):
    ctx.logger.debug("Acuse recibido por %s", acuse.acknowledged_msg_id)


agent.include(protocolo, publish_manifest=True)
