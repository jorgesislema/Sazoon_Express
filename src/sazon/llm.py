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

from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_DEFAULT_SEGUNDOS = 12
# Límite duro por mensaje completo (interpretar o redactar): 15 segundos.
PLAZO_MAXIMO_SEGUNDOS = 15.0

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

    api_key: str = ""
    base_url: str = ""
    model_id: str = ""
    timeout_seconds: int = TIMEOUT_DEFAULT_SEGUNDOS

    def faltantes(self) -> list[str]:
        """Nombres de las variables que faltan (sin incluir valores)."""
        valores = {
            "LLM_API_KEY": self.api_key,
            "LLM_BASE_URL": self.base_url,
            "LLM_MODEL_ID": self.model_id,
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

    return ConfigLLM(
        api_key=valor("LLM_API_KEY"),
        base_url=valor("LLM_BASE_URL"),
        model_id=valor("LLM_MODEL_ID"),
        timeout_seconds=timeout,
    )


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
    """
    config = config if config is not None else obtener_config()
    faltan = config.faltantes()
    if faltan:
        raise ErrorConfiguracionLLM(
            "Falta configuración del modelo: " + ", ".join(faltan) + ". Revisa tu archivo .env."
        )
    if not mensajes:
        raise ValueError("La lista de mensajes no puede estar vacía.")

    timeout_efectivo = float(timeout) if timeout is not None else float(config.timeout_seconds)
    if timeout_efectivo <= 0:
        raise ValueError("El tiempo límite debe ser mayor que cero.")

    payload = {"model": config.model_id, "messages": mensajes, "temperature": 0}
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
        "modelo": respuesta.get("model") or config.model_id,
        "latencia_ms": latencia_ms,
        "tokens_por_seg": tokens_por_seg,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
    }
