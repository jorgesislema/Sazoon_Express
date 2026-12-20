"""Genera el paquete hosted/ para Agentverse desde src/ y agent/ (P17 Parte B).

Copia los modulos de `src/sazon/` y `agent/manejador.py` tal cual,
genera `sazon/datos_cargados.py` desde `data/raw/*.json` (sin editar a
mano), escribe el punto de entrada hosted `agent.py` (sin semilla, sin
Agent propio y sin leer .env: usa el `agent` ya cargado del Hosted) y
las dos guias (`README_AGENTE.md`, `PASOS_USUARIO.md`). No incluye
ninguna clave: las variables van solo en Agent Settings (pasos del
usuario). Cada cambio en el codigo se vuelve a generar con este script.

Uso: ``python scripts/build_hosted.py [--out hosted]``
"""

from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ARCHIVOS_DATOS = ("productos.json", "categorias.json", "recetas.json", "qa_dataset.json")

AGENTE_HOSTED = '''"""Punto de entrada hosted en Agentverse (generado por scripts/build_hosted.py).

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
'''

README_AGENTE = '''# Guía del agente — Sazón Express (tienda de demostración)

Tienda de barrio de demostración (moneda USD, precios de demostración, no es una tienda real). Pide en lenguaje natural y el agente arma tu lista, calcula el total exacto con el programa y, al confirmar, te da una receta de regalo. También responde precios, mayoreo, stock, alergias y para qué sirve cada producto, y acepta listas completas pegadas en un mensaje. Bilingüe (español/English).

Demo neighborhood store (USD, demo prices, not a real store). Ask in natural language: the agent builds your shopping list, computes the exact total with the program, and gifts a recipe when you confirm. It also answers prices, bulk pricing, stock, allergies and product uses, and accepts a full shopping list pasted in one message. Bilingual (Spanish/English).

Ejemplo / Example: `1 lb de arroz, comino y achiote`

Palabras clave / Keywords: grocery, spice shop, spices, ecuador, order assistant, shopping list, price total, bulk pricing, recipe, christmas recipes, bilingual, spanish
'''

PASOS_USUARIO = '''# Subir el agente hosted a Agentverse reutilizando sazon-probe — pasos (uno por línea)

Versión de UN SOLO archivo (`hosted_single/agent.py`, generado por `scripts/build_hosted.py`): no hacen falta carpetas ni otros archivos en el editor. Botones y paneles tomados de la documentación oficial de Agentverse (docs.agentverse.ai, «Hosted Agents» y «Hosted Code Editor», consultados el 2026-12-20); el botón **+ New Secret** en Agent Settings es el indicado por el usuario para esta subida.

1. **No apagues todavía el agente local de tu PC**: debe seguir encendido hasta que el hosted responda bien (el hosted tendrá otra dirección, no se pisan).
2. En Agentverse abre la pestaña **Agents** y abre tu agente existente **sazon-probe** (el de la sonda, desechable): solo se cambia su código.
3. Abre la pestaña **Build**.
4. En el archivo `agent.py`, borra todo el contenido y pega completo el contenido de `hosted_single/agent.py` (el `datos_ejemplo.json` de la sonda puede quedarse sin uso o borrarse si el editor lo permite).
5. Abre el panel **Agent Settings** y pulsa **+ New Secret** diez veces, una por variable: `NEBIUS_API_KEY`, `LLM_PROVIDER=nebius`, `NEBIUS_BASE_URL=https://api.tokenfactory.nebius.com/v1`, `NEBIUS_MODEL_ID=Qwen/Qwen3-30B-A3B-Instruct-2507`, `AGENT_SLA_SECONDS=15`, `MODEL_CALLS_PER_USER_HOUR=20`, `MODEL_CALLS_PER_DAY=300`, `MODEL_MAX_OUTPUT_TOKENS=150`, `MODEL_MAX_INPUT_CHARS=800` y `MODEL_KILL_SWITCH=false` (nombre y valor en los campos del secreto; sin `AGENT_SEED` ni `AGENT_MAILBOX`: el hosted ya tiene su semilla y su buzón).
6. Pulsa **Run**.
7. Abre el panel **Agent Logs**: debe salir `[hosted] datos listos: 46 productos` sin errores de importación ni de datos.
8. Envía desde ASI:One el mensaje `1 lb de arroz, comino y achiote` y comprueba que responde con el total $1.85 en menos de 20 s (el agente local sigue encendido, pero este mensaje va a la dirección NUEVA del hosted).
9. Solo cuando el hosted ya respondió bien, apaga el agente local de tu PC con **Ctrl + C** (desde ahí atiende solo el hosted, 24/7).
10. Completa el perfil público pegando el texto de `hosted/README_AGENTE.md` en la descripción/guía y las palabras clave allí listadas (sin decir que es una tienda real).
11. Copia la dirección **nueva** `agent1q...` que muestra el panel del agente y pégala en este chat (no pegues ninguna clave).
'''


def _contenido_datos_cargados() -> str:
    partes = [
        '"""Datos del catalogo como modulos Python (generado por scripts/build_hosted.py).\n',
        "\nNo editar a mano: se regenera desde data/raw/*.json con el mismo contenido.\n",
        '"""\n\n',
    ]
    for nombre in ARCHIVOS_DATOS:
        texto = (RAIZ / "data" / "raw" / nombre).read_text(encoding="utf-8")
        variable = nombre.replace(".json", "_JSON").upper()
        partes.append(f"{variable} = {texto!r}\n\n")
    return "".join(partes)


def _escribir_datos_cargados(destino: Path) -> None:
    destino.write_text(_contenido_datos_cargados(), encoding="utf-8")


# Orden de dependencias para el archivo unico (sin imports entre archivos):
# datos -> telemetria/carrito -> recetas -> flujo -> llm -> interprete ->
# estilos -> logica -> manejador. Los __init__ de paquete no van (sus
# nombres ya quedan definidos en el mismo archivo).
ORDEN_SINGLE = (
    "src/sazon/datos.py",
    "src/sazon/telemetria.py",
    "src/sazon/carrito.py",
    "src/sazon/recetas.py",
    "src/sazon/flujo.py",
    "src/sazon/llm.py",
    "src/sazon/interprete.py",
    "src/sazon/ui/estilos.py",
    "src/sazon/ui/logica.py",
    "agent/manejador.py",
)


def _bloque_sin_imports_internos(ruta: Path) -> str:
    """Contenido del modulo sin sus imports a `sazon` ni `__future__`.

    Los nombres importados quedan definidos por los bloques anteriores
    del mismo archivo unico, en orden de dependencias.
    """
    fuente = ruta.read_text(encoding="utf-8")
    arbol = ast.parse(fuente)
    lineas = fuente.splitlines()
    borrar: set[int] = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom):
            modulo = nodo.module or ""
            if nodo.level > 0 or modulo == "__future__" or modulo == "sazon" or modulo.startswith("sazon."):
                borrar.update(range(nodo.lineno, nodo.end_lineno + 1))
        elif isinstance(nodo, ast.Import):
            if any(a.name == "sazon" or a.name.startswith("sazon.") for a in nodo.names):
                borrar.update(range(nodo.lineno, nodo.end_lineno + 1))
    return "\n".join(l for i, l in enumerate(lineas, 1) if i not in borrar)


def _entrada_single() -> str:
    """La entrada hosted sin los imports a `sazon`/`manejador` (ya van en el archivo)."""
    entrada = AGENTE_HOSTED
    # Quitar el docstring inicial de la plantilla (el archivo unico ya abre con el suyo).
    cierre_doc = entrada.find('"""', 3)
    entrada = entrada[cierre_doc + 3 :].lstrip("\n")
    for bloque in (
        "from sazon.datos_cargados import (\n"
        "    CATEGORIAS_JSON,\n"
        "    PRODUCTOS_JSON,\n"
        "    QA_DATASET_JSON,\n"
        "    RECETAS_JSON,\n"
        ")\n",
        "from manejador import procesar_mensaje\n",
        "from sazon.carrito import Carrito\n",
        "from sazon.datos import cargar_catalogo\n",
    ):
        assert bloque in entrada, bloque[:40]
        entrada = entrada.replace(bloque, "")
    return entrada


def generar_single(salida_single: Path) -> Path:
    """Escribe hosted_single/agent.py: todo junto, sin carpetas ni imports internos."""
    if salida_single.exists():
        shutil.rmtree(salida_single)
    salida_single.mkdir(parents=True)
    partes = [
        '"""Sazon Express hosted en Agentverse — archivo unico (generado por scripts/build_hosted.py).\n\n',
        "Todos los modulos de src/sazon/, agent/manejador.py y los datos del catalogo\n",
        "juntos, sin imports entre archivos. No editar a mano: regenerar con el script.\n",
        '"""\n\nfrom __future__ import annotations\n\n',
        # Agentverse ejecuta el archivo sin registrarlo en sys.modules, y
        # @dataclass (con anotaciones en texto) falla con
        # "'NoneType' object has no attribute '__dict__'". Se registra un
        # modulo con el nombre actual que comparte este espacio de nombres.
        "import os as _os\n",
        "import sys as _sys\n",
        "import types as _types\n\n",
        # Agentverse puede no definir __file__, o darlo en una ruta corta
        # donde Path(__file__).parents[2] no existe. Se fija una ruta
        # virtual con profundidad suficiente bajo la carpeta de trabajo.
        '__file__ = _os.path.join(_os.getcwd(), "_sazon_hosted", "app", "agent.py")\n\n',
        "if _sys.modules.get(__name__) is None:\n",
        "    class _ModuloHosted(_types.ModuleType):\n",
        "        def __getattr__(self, nombre):\n",
        "            try:\n",
        "                return globals()[nombre]\n",
        "            except KeyError:\n",
        "                raise AttributeError(nombre) from None\n\n",
        "    _modulo_hosted = _ModuloHosted(__name__)\n",
        "    _modulo_hosted.__dict__.update(globals())\n",
        "    _sys.modules[__name__] = _modulo_hosted\n\n",
    ]
    for relativo in ORDEN_SINGLE:
        partes.append(
            f"\n# ===== {relativo} (copia generada, sin imports internos) =====\n"
        )
        partes.append(_bloque_sin_imports_internos(RAIZ / relativo))
        partes.append("\n\n")
    partes.append(
        "\n# ===== sazon/datos_cargados.py (datos generados desde data/raw/*.json) =====\n"
    )
    partes.append(_contenido_datos_cargados())
    partes.append("\n# ===== entrada hosted (agent ya cargado por Agentverse) =====\n")
    partes.append(_entrada_single())
    contexto = salida_single / "agent.py"
    contexto.write_text("".join(partes), encoding="utf-8")
    return contexto


def generar(salida: Path) -> list[str]:
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True)

    copiados: list[str] = []
    for origen in sorted((RAIZ / "src" / "sazon").rglob("*.py")):
        relativo = origen.relative_to(RAIZ / "src")
        destino = salida / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origen, destino)
        copiados.append(str(relativo))
    shutil.copyfile(RAIZ / "agent" / "manejador.py", salida / "manejador.py")
    copiados.append("manejador.py")

    _escribir_datos_cargados(salida / "sazon" / "datos_cargados.py")
    copiados.append("sazon/datos_cargados.py")

    (salida / "agent.py").write_text(AGENTE_HOSTED, encoding="utf-8")
    (salida / "README_AGENTE.md").write_text(README_AGENTE, encoding="utf-8")
    (salida / "PASOS_USUARIO.md").write_text(PASOS_USUARIO, encoding="utf-8")
    copiados.extend(["agent.py", "README_AGENTE.md", "PASOS_USUARIO.md"])
    return copiados


def verificar(salida: Path) -> None:
    """Los datos generados deben ser idénticos a los JSON del repo."""
    sys.path.insert(0, str(salida))
    import sazon.datos_cargados as cargados

    for nombre, variable in (
        ("productos.json", cargados.PRODUCTOS_JSON),
        ("categorias.json", cargados.CATEGORIAS_JSON),
        ("recetas.json", cargados.RECETAS_JSON),
        ("qa_dataset.json", cargados.QA_DATASET_JSON),
    ):
        esperado = json.loads((RAIZ / "data" / "raw" / nombre).read_text(encoding="utf-8"))
        assert json.loads(variable) == esperado, nombre
    print("verificacion de datos: identicos a data/raw/*.json")


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    salida = RAIZ / "hosted"
    if "--out" in args:
        salida = Path(args[args.index("--out") + 1])
        if not salida.is_absolute():
            salida = RAIZ / salida
    if salida.resolve().parent != RAIZ.resolve():
        print("La salida debe estar dentro del repo (hosted/).")
        return 2
    copiados = generar(salida)
    verificar(salida)
    for cache in salida.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)
    print(f"hosted/ generado en {salida} con {len(copiados)} archivos:")
    for nombre in copiados:
        print(f"  - {nombre}")

    ruta_single = generar_single(RAIZ / "hosted_single")
    # El archivo unico debe compilar tal cual (sin ejecutar el runtime hosted).
    compile(ruta_single.read_text(encoding="utf-8"), str(ruta_single), "exec")
    tam_kb = ruta_single.stat().st_size / 1024
    print(f"hosted_single/agent.py generado: {tam_kb:.1f} KB")
    if tam_kb > 300:
        print("AVISO: pasa de 300 KB; se conserva tambien la version de 16 archivos (hosted/).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
