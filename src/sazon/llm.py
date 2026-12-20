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
