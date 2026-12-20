"""Sazón Express: pantalla de pedidos (P04) con Streamlit.

Arriba: interruptores de tema e idioma y el botón A VENDER, que
despierta al bot (sin pulsarlo el teléfono está apagado). Debajo,
con el mismo tamaño: izquierda, teléfono continuo con chat estilo
WhatsApp y canasta visible; derecha, pizarra de precios por
categoría. Debajo de los paneles, fuera del teléfono: Limpiar
carro / Confirmar compra. Al pedir la cuenta
(«eso es todo», «cuánto es») el bot repite la lista, da el total y
pide confirmación; al confirmar entrega la receta. Abajo del todo:
panel de rendimiento plegado y el aviso de precios de referencia.

Este archivo solo pinta y conecta botones; toda la lógica vive en
``src/sazon/ui/logica.py`` y en el núcleo (P01 a P03), probada sin
levantar Streamlit. El total siempre viene de ``resumen``.

Modo demostración: con ``SAZON_MODO_DEMO=1`` el pedido se interpreta
solo con el respaldo sin IA (útil para capturas y pruebas, sin
llamadas reales). Está apagado por defecto.
"""

import base64
import html
import os
import sys
import time
from pathlib import Path

# Ejecutar sin instalar el paquete: ``src/`` entra en la ruta.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st

from sazon import (
    agregar,
    cargar_catalogo,
    confirmar_compra,
    formato_dinero,
    leer_registro,
    redactar_respuesta_detallada,
    registrar_paso,
    registrar_pasos,
    resumen,
    texto_insignia_modelo,
)
from sazon.flujo import TITULOS
from sazon.llm import _leer_dotenv
from sazon.ui import estilos
from sazon.ui.logica import (
    burbujas_confirmacion,
    contar_items,
    contar_modos,
    empezar_venta,
    estado_inicial_conversacion,
    lineas_canasta,
    mensajes_para_pintar,
    normalizar_carrito,
    fila_pizarra,
    idioma_desde_interruptor,
    mensaje_agregado_al_carrito,
    procesar_texto,
    productos_por_categoria,
    rendimiento_filas,
    sugerencias_accionables,
    tema_desde_interruptor,
    tema_oscuro_por_defecto,
    texto,
)

RAIZ = Path(__file__).resolve().parent
DATOS = RAIZ / "data" / "raw"

# --- Contador de usuarios de Merry Shipmas (P06: lugar marcado, apagado) -----
# Cuando exista clave de ingestión, desde aquí se avisará cada visita nueva
# sin texto del cliente ni datos personales. Mientras MS_INGEST_KEY esté
# vacío, no se hace ninguna llamada de red: el contador queda apagado.
def _ms_ingest_key() -> str:
    """Clave de ingestión desde el entorno o `.env`; vacía = contador apagado."""
    return os.environ.get("MS_INGEST_KEY") or _leer_dotenv(RAIZ / ".env").get(
        "MS_INGEST_KEY", ""
    )


def _registrar_usuario_ms() -> bool:
    """Punto de conexión del contador; hoy solo devuelve si estaría activo."""
    return bool(_ms_ingest_key().strip())


st.set_page_config(page_title="Sazón Express", layout="wide")


@st.cache_data
def _cargar_catalogo():
    return cargar_catalogo(DATOS)


catalogo = _cargar_catalogo()


@st.cache_data
def _cargar_fondo_uri() -> str | None:
    """Ilustración de la tienda (``assets/fondo_tienda.*``) como data URI.

    Es el fondo limpio sin celular ni pizarra; el velo lo pone el CSS.
    Si el archivo no está, devuelve ``None`` y manda el degradado crema.
    """
    carpeta = RAIZ / "assets"
    for nombre, mime in (
        ("fondo_tienda.webp", "image/webp"),
        ("fondo_tienda.png", "image/png"),
        ("fondo_tienda.jpg", "image/jpeg"),
    ):
        ruta = carpeta / nombre
        if ruta.exists():
            codificado = base64.b64encode(ruta.read_bytes()).decode("ascii")
            return f"data:{mime};base64,{codificado}"
    return None

# --- Estado de la sesión (idioma y tema se recuerdan) -----------------------

if "tema_oscuro" not in st.session_state:
    # Oscuro por defecto: luce en pantalla grande y evita reflejos.
    # Pon APP_THEME_DEFAULT=light en el entorno para arrancar en claro.
    st.session_state.tema_oscuro = tema_oscuro_por_defecto(os.getenv("APP_THEME_DEFAULT"))
if "idioma_en" not in st.session_state:
    st.session_state.idioma_en = os.getenv("APP_LANG_DEFAULT") == "en"
if "carrito" not in st.session_state:
    # El bot no empieza hasta pulsar A VENDER: conversación vacía.
    _inicial = estado_inicial_conversacion(
        catalogo, idioma_desde_interruptor(bool(st.session_state.idioma_en))
    )
    st.session_state.carrito = _inicial["carrito"]
    st.session_state.mensajes = _inicial["mensajes"]
    st.session_state.rendimiento = _inicial["rendimiento"]
    st.session_state.sugerencias = _inicial["sugerencias"]
    st.session_state.vendedor_activo = _inicial["vendedor_activo"]
    st.session_state.esperando_confirmacion = _inicial["esperando_confirmacion"]
    st.session_state.producto_pendiente = _inicial["producto_pendiente"]
if "producto_pendiente" not in st.session_state:
    st.session_state.producto_pendiente = None
    st.session_state.aviso_pendiente = None
if "compra_confirmada_items" not in st.session_state:
    st.session_state.compra_confirmada_items = None
if "aviso_pendiente" not in st.session_state:
    st.session_state.aviso_pendiente = None
if "ultimo_producto_id" not in st.session_state:
    st.session_state.ultimo_producto_id = None
if "usuario_modelo" not in st.session_state:
    import uuid as _uuid

    st.session_state.usuario_modelo = "pantalla-" + _uuid.uuid4().hex[:12]
# Una sesión restaurada (p. ej. tras recargar el código con la pestaña
# abierta) puede traer un carrito de otra clase o serializado: se
# normaliza a un Carrito vigente para que la página nunca se caiga.
st.session_state.carrito = normalizar_carrito(catalogo, st.session_state.carrito)
if "error_pizarra" not in st.session_state:
    st.session_state.error_pizarra = None


def _idioma_actual() -> str:
    return idioma_desde_interruptor(bool(st.session_state.idioma_en))


def _kwargs_interpretar() -> dict:
    """Modo demostración sin modelo, solo si la variable está encendida."""
    if os.getenv("SAZON_MODO_DEMO") == "1":
        return {"plazo_segundos": 0}
    return {}


def _empezar_venta() -> None:
    """Botón A VENDER: despierta al bot y muestra la bienvenida en el teléfono."""
    if st.session_state.vendedor_activo:
        return
    nuevo = empezar_venta(catalogo, _idioma_actual())
    st.session_state.carrito = nuevo["carrito"]
    st.session_state.mensajes = nuevo["mensajes"]
    st.session_state.sugerencias = nuevo["sugerencias"]
    st.session_state.rendimiento = nuevo["rendimiento"]
    st.session_state.vendedor_activo = True
    st.session_state.esperando_confirmacion = False
    st.session_state.error_pizarra = None
    st.session_state.producto_pendiente = None
    st.session_state.aviso_pendiente = None
    st.session_state.compra_confirmada_items = None
    st.session_state.ultimo_producto_id = None
    st.rerun()


def _enviar(texto_cliente: str) -> None:
    """Agrega el mensaje del cliente, lo procesa y rerun."""
    texto_cliente = texto_cliente.strip()
    if not texto_cliente:
        return
    st.session_state.mensajes.append({"rol": "cliente", "texto": texto_cliente})
    inicio = time.perf_counter()
    resultado = procesar_texto(
        texto_cliente,
        catalogo,
        st.session_state.carrito,
        _idioma_actual(),
        esperando_confirmacion=bool(st.session_state.esperando_confirmacion),
        producto_pendiente_id=st.session_state.get("producto_pendiente"),
        aviso_pendiente=st.session_state.get("aviso_pendiente"),
        n_turno=sum(1 for m in st.session_state.mensajes if m.get("rol") == "cliente"),
        ultimo_producto_id=st.session_state.get("ultimo_producto_id"),
        usuario_modelo=st.session_state.get("usuario_modelo"),
        **_kwargs_interpretar(),
    )
    # Telemetría local (P06+P11): paso, tiempo, modo y tokens; nunca el texto.
    metricas_previas = resultado.metricas or {}
    registrar_paso(
        "interpretar_pedido",
        (time.perf_counter() - inicio) * 1000,
        resultado.modo,
        ms_modelo=metricas_previas.get("latencia_ms"),
        tokens_entrada=metricas_previas.get("tokens_entrada"),
        tokens_salida=metricas_previas.get("tokens_salida"),
    )
    st.session_state.carrito = resultado.carrito
    st.session_state.esperando_confirmacion = resultado.esperando_confirmacion
    st.session_state.producto_pendiente = resultado.sugerencia_pendiente_id
    st.session_state.aviso_pendiente = resultado.aviso_pendiente
    if resultado.items_agregados:
        st.session_state.ultimo_producto_id = resultado.items_agregados[-1]["producto_id"]
    elif resultado.sugerencia_pendiente_id:
        st.session_state.ultimo_producto_id = resultado.sugerencia_pendiente_id
    detalle_frase = None
    if resultado.burbujas:
        if resultado.datos_confirmacion is not None:
            detalle_frase = _detalle_frase_apertura(
                resultado.datos_confirmacion, _idioma_actual()
            )
            if detalle_frase is not None:
                resultado.burbujas.insert(
                    0, str(detalle_frase["texto"]).split("\n\n")[0].strip()
                )
        for burbuja in resultado.burbujas:
            st.session_state.mensajes.append({"rol": "tienda", "texto": burbuja})
        if resultado.datos_confirmacion is not None:
            st.session_state.sugerencias = sugerencias_accionables(
                resultado.datos_confirmacion
            )
            st.session_state.compra_confirmada_items = _items_actuales()
    else:
        st.session_state.mensajes.append({"rol": "tienda", "texto": resultado.respuesta_tienda})
    metricas = resultado.metricas or {}
    pasos = []
    if resultado.datos_confirmacion is not None:
        pasos = resultado.datos_confirmacion["telemetria_paso"]
        registrar_pasos(pasos, modo="plantilla")
    st.session_state.rendimiento = {
        "modelo": metricas.get("modelo"),
        "latencia_ms": metricas.get("latencia_ms"),
        "tokens_por_seg": metricas.get("tokens_por_seg"),
        "modo": resultado.modo,
        "pasos": pasos,
    }
    if detalle_frase is not None:
        metricas_frase = detalle_frase.get("metricas") or {}
        st.session_state.rendimiento = {
            **st.session_state.rendimiento,
            "modelo": metricas_frase.get("modelo"),
            "latencia_ms": metricas_frase.get("latencia_ms"),
            "tokens_por_seg": metricas_frase.get("tokens_por_seg"),
            "modo": "modelo",
        }
    st.rerun()


def _items_actuales() -> dict:
    """Ítems vigentes del carrito de la sesión (para detectar cambios)."""
    carrito = st.session_state.carrito
    items = getattr(carrito, "items", None)
    return dict(items) if isinstance(items, dict) else dict(carrito or {})


def _detalle_frase_apertura(datos: dict, idioma: str) -> dict | None:
    """Frase amable del modelo al confirmar (P12 B3), o ``None`` si no aplica.

    Solo con redacción por modelo configurada (Nebius con clave o
    LLM_REDACT_WITH_MODEL) y fuera del modo demo; el detalle ya viene
    verificado (sin montos, dígitos ni emojis) y con respaldo a plantilla.
    """
    if os.getenv("SAZON_MODO_DEMO") == "1":
        return None
    try:
        detalle = redactar_respuesta_detallada(
            datos,
            idioma,
            plazo_segundos=6,
            catalogo=catalogo,
            usuario_modelo=st.session_state.get("usuario_modelo"),
        )
    except Exception:
        return None
    if detalle.get("modo") != "modelo":
        return None
    metricas_frase = detalle.get("metricas") or {}
    registrar_paso(
        "frase_confirmacion",
        metricas_frase.get("latencia_ms") or 0,
        "modelo",
        ms_modelo=metricas_frase.get("latencia_ms"),
        tokens_entrada=metricas_frase.get("tokens_entrada"),
        tokens_salida=metricas_frase.get("tokens_salida"),
    )
    frase = str(detalle.get("texto", "")).split("\n\n")[0].strip()
    return detalle if frase else None


def _confirmar() -> None:
    """Confirma la compra y agrega las burbujas del flujo (P02).

    Si la misma canasta ya fue confirmada, no repite el resumen, la
    receta ni el cierre: solo avisa que ya está confirmada (con su
    total). Si la canasta cambió (p. ej. se agregaron sugerencias),
    confirma de nuevo con el total actualizado.
    """
    idioma = _idioma_actual()
    if st.session_state.get("compra_confirmada_items") == _items_actuales() and (
        _items_actuales()
    ):
        total = resumen(catalogo, st.session_state.carrito)["total"]
        st.session_state.mensajes.append(
            {
                "rol": "tienda",
                "texto": texto("ya_confirmada", idioma).format(total=formato_dinero(total)),
            }
        )
        st.session_state.esperando_confirmacion = False
        st.rerun()
    datos = confirmar_compra(catalogo, st.session_state.carrito, idioma)
    burbujas = burbujas_confirmacion(datos, idioma)
    detalle_frase = _detalle_frase_apertura(datos, idioma)
    if detalle_frase is not None:
        burbujas.insert(0, str(detalle_frase["texto"]).split("\n\n")[0].strip())
    for burbuja in burbujas:
        st.session_state.mensajes.append({"rol": "tienda", "texto": burbuja})
    previo = st.session_state.rendimiento or {
        "modelo": None,
        "latencia_ms": None,
        "tokens_por_seg": None,
        "modo": None,
    }
    st.session_state.rendimiento = {**previo, "pasos": datos["telemetria_paso"]}
    if detalle_frase is not None:
        metricas_frase = detalle_frase.get("metricas") or {}
        st.session_state.rendimiento = {
            **st.session_state.rendimiento,
            "modelo": metricas_frase.get("modelo"),
            "latencia_ms": metricas_frase.get("latencia_ms"),
            "tokens_por_seg": metricas_frase.get("tokens_por_seg"),
            "modo": "modelo",
        }
    registrar_pasos(datos["telemetria_paso"], modo="plantilla")
    st.session_state.esperando_confirmacion = False
    st.session_state.producto_pendiente = None
    st.session_state.aviso_pendiente = None
    st.session_state.compra_confirmada_items = _items_actuales()
    # Venta sugerida accionable: botones "+ Agregar" bajo el chat.
    st.session_state.sugerencias = sugerencias_accionables(datos)
    st.rerun()


def _vaciar_conversacion() -> None:
    """Limpiar carro: vacía canasta y conversación, pero el bot SIGUE despierto.

    Al limpiar queda la bienvenida y se puede seguir agregando de
    inmediato: los botones «+ Agregar» no se bloquea
    (``vendedor_activo`` permanece encendido).
    """
    nuevo = empezar_venta(catalogo, _idioma_actual())
    st.session_state.carrito = nuevo["carrito"]
    st.session_state.mensajes = nuevo["mensajes"]
    st.session_state.sugerencias = nuevo["sugerencias"]
    st.session_state.rendimiento = nuevo["rendimiento"]
    st.session_state.vendedor_activo = True
    st.session_state.esperando_confirmacion = False
    st.session_state.error_pizarra = None
    st.session_state.producto_pendiente = None
    st.session_state.aviso_pendiente = None
    st.session_state.compra_confirmada_items = None
    st.session_state.ultimo_producto_id = None
    st.rerun()


def _asegurar_bot_activo() -> None:
    """Despierta al bot sin rerun (para que un clic en «+ Agregar» sí agregue).

    Si el cliente toca un botón Agregar sin haber pulsado A VENDER,
    el botón funciona igual: se enciende el bot, aparece la
    bienvenida y el producto entra en la misma corrida.
    """
    if st.session_state.vendedor_activo:
        return
    st.session_state.vendedor_activo = True
    st.session_state.esperando_confirmacion = False
    if not st.session_state.mensajes:
        st.session_state.mensajes = empezar_venta(catalogo, _idioma_actual())["mensajes"]


def _agregar_producto(producto_id: str, nombre: str, *, error_en_chat: bool = True) -> bool:
    """Agrega un producto con un clic: burbuja corta con producto, precio y total.

    Cada clic suma una unidad (el botón nunca se bloquea). En la
    pantalla del teléfono se ve solo lo recién agregado (el panel
    «Tu canasta» muestra la lista completa que va sumando).
    Devuelve False si no entró: el error de P01 va como burbuja
    (sugerencias) o sobre la pizarra (``error_en_chat=False``).
    """
    _asegurar_bot_activo()
    idioma = _idioma_actual()
    try:
        st.session_state.carrito = agregar(st.session_state.carrito, producto_id, 1)
    except ValueError as error_contrato:
        # Mensajes fijos y claros de P01.
        if error_en_chat:
            st.session_state.mensajes.append({"rol": "tienda", "texto": str(error_contrato)})
        else:
            st.session_state.error_pizarra = str(error_contrato)
        return False
    st.session_state.esperando_confirmacion = False
    st.session_state.producto_pendiente = None
    st.session_state.aviso_pendiente = None
    st.session_state.ultimo_producto_id = producto_id
    if not st.session_state.rendimiento:
        # Insignia visible también al agregar con botón (sin mensaje de chat).
        st.session_state.rendimiento = {
            "modelo": None,
            "latencia_ms": None,
            "tokens_por_seg": None,
            "modo": "reglas",
            "pasos": [],
        }
    st.session_state.mensajes.append(
        {
            "rol": "tienda",
            "texto": mensaje_agregado_al_carrito(
                catalogo, st.session_state.carrito, nombre, idioma, producto_id
            ),
        }
    )
    return True


def _agregar_sugerencia(indice: int) -> None:
    """Agrega una sugerencia al carrito con un clic y avisa en el chat."""
    if not (0 <= indice < len(st.session_state.sugerencias)):
        return
    item = st.session_state.sugerencias[indice]
    if not _agregar_producto(item["id"], item["nombre"]):
        st.rerun()
    st.session_state.sugerencias.pop(indice)
    st.rerun()


# --- Controles superiores: tema e idioma ------------------------------------

_oscuro = tema_desde_interruptor(bool(st.session_state.tema_oscuro))
_idioma = _idioma_actual()
col_titulo, col_oscuro, col_idioma = st.columns([2, 1, 1])
with col_titulo:
    st.subheader("Sazón Express")
with col_oscuro:
    oscuro = st.toggle(texto("modo_oscuro", _idioma), key="tema_oscuro")
with col_idioma:
    en_ingles = st.toggle(texto("english", _idioma), key="idioma_en")

idioma = idioma_desde_interruptor(bool(en_ingles))
tema = tema_desde_interruptor(bool(oscuro))
st.markdown(estilos.css_para_tema(tema, _cargar_fondo_uri()), unsafe_allow_html=True)

# El aviso de precios ya no va sobre la pizarra (va al pie); en su sitio
# queda el botón A VENDER, que despierta al bot y muestra la bienvenida.
_activo = bool(st.session_state.vendedor_activo)
_, col_vender, _ = st.columns([1, 1.6, 1])
with col_vender:
    if _activo:
        # Ya vendiendo: el botón queda visible con su rótulo (despierto no
        # se apaga, para que el texto no se pierda en tema oscuro).
        st.button(
            texto("a_vender_activo", idioma),
            key="boton_a_vender",
            type="primary",
            use_container_width=True,
        )
    elif st.button(
        texto("a_vender", idioma), key="boton_a_vender", type="primary", use_container_width=True
    ):
        _empezar_venta()

izquierda, derecha = st.columns([1, 1], gap="large")

# --- Izquierda: teléfono continuo estilo WhatsApp (mismo alto que la pizarra) --

cantidad_en_carrito = contar_items(st.session_state.carrito)
lineas_actuales, total_actual = lineas_canasta(catalogo, st.session_state.carrito)
# Reparto del alto fijo del panel: cabecera + historial + canasta +
# caja de escritura. Los botones Limpiar/Confirmar van FUERA del
# teléfono, debajo de los paneles. El historial absorbe lo que sobra.
if _activo:
    _alto_canasta = min(
        estilos.ALTO_CANASTA_MAX, 48 + 23 * max(1, len(lineas_actuales))
    )
else:
    _alto_canasta = 0
alto_chat = max(180, estilos.ALTO_PANEL - 84 - 86 - 24 - _alto_canasta - 20)

with izquierda:
    st.markdown(
        estilos.cabecera_telefono_html("SaborAndino - Pedidos", texto("en_linea", idioma)),
        unsafe_allow_html=True,
    )
    # Historial con scroll interno: el input de abajo nunca se mueve.
    with st.container(height=alto_chat, border=False):
        if _activo:
            mensajes_a_pintar = mensajes_para_pintar(st.session_state.mensajes, idioma)
        else:
            mensajes_a_pintar = [
                {"rol": "tienda", "texto": texto("presiona_a_vender", idioma)}
            ]
        st.markdown(
            estilos.cuerpo_telefono_html(mensajes_a_pintar),
            unsafe_allow_html=True,
        )

        # Venta sugerida accionable en tarjeta crema, dentro del historial.
        if _activo and st.session_state.sugerencias:
            with st.container(border=True):
                st.markdown(
                    '<div class="sa-sugerida-titulo">'
                    f"{html.escape(TITULOS[idioma]['venta_sugerida'])}:</div>",
                    unsafe_allow_html=True,
                )
                for indice, item_sugerido in enumerate(list(st.session_state.sugerencias)):
                    col_sugerencia, col_boton_sugerencia = st.columns([3, 1.6])
                    with col_sugerencia:
                        st.markdown(
                            f"- {item_sugerido['nombre']} ({item_sugerido['presentacion']}):"
                            f" **{formato_dinero(item_sugerido['precio_unitario'])}**"
                        )
                    with col_boton_sugerencia:
                        if st.button(
                            texto("agregar", idioma),
                            key=f"sug_{item_sugerido['id']}_{indice}",
                            help=texto("agregar_ayuda", idioma),
                            use_container_width=True,
                        ):
                            _agregar_sugerencia(indice)

    # El historial baja solo hasta el último mensaje (receta incluida):
    # sin esto, las burbujas nuevas quedan bajo el pliegue del teléfono.
    # El comentario con el nº de mensajes hace único al iframe en cada
    # render: si el contenido no cambiara, el script no se reejecutaría.
    st.iframe(
        "<script>"
        f"/* mensajes:{len(st.session_state.mensajes)} */"
        "const hacerScroll = () => { try {"
        "  const nodos = [...window.parent.document.querySelectorAll("
        "    '[data-testid=\"stVerticalBlock\"]:has(.sa-wa-body)')];"
        "  const nodo = nodos.find((n) =>"
        "    n.scrollHeight > n.clientHeight + 40 &&"
        "    ['auto', 'scroll', 'overlay'].includes(getComputedStyle(n).overflowY));"
        "  if (nodo) nodo.scrollTop = nodo.scrollHeight;"
        "} catch (e) {} };"
        "[0, 100, 300, 600, 1000].forEach((ms) => setTimeout(hacerScroll, ms));"
        "</script>",
        height=1,
    )

    # Canasta visible dentro del teléfono: al dar «+ Agregar» se ve en
    # pantalla qué productos van sumando y el total, siempre al día.
    if _activo:
        st.markdown(
            estilos.canasta_html(
                texto("canasta_titulo", idioma),
                lineas_actuales,
                f"Total: {formato_dinero(total_actual)}" if lineas_actuales else "",
                texto("canasta_vacia", idioma),
            ),
            unsafe_allow_html=True,
        )

    # Caja de escritura como en el teléfono: área visible donde se ve
    # lo que se escribe (varias líneas, letra grande), Enviar a la derecha.
    # Sin pulsar A VENDER el bot aún no trabaja: entrada y envío apagados.
    with st.form("formulario_pedido", clear_on_submit=True):
        col_entrada, col_enviar = st.columns([3, 1.2])
        with col_entrada:
            entrada = st.text_area(
                texto("escribe", idioma),
                placeholder=texto("ejemplo_ph", idioma),
                key="entrada_pedido",
                label_visibility="collapsed",
                height=62,
                disabled=not _activo,
            )
        with col_enviar:
            enviar = st.form_submit_button(
                texto("enviar", idioma), use_container_width=True, disabled=not _activo
            )
    if enviar:
        _enviar(entrada or "")

    # Insignia del modelo junto a la respuesta (P12 B4): valores reales
    # de la llamada o «reglas (sin modelo)»; en demo se marca SIMULADO.
    _rend = st.session_state.rendimiento
    _insignia = (
        texto_insignia_modelo(
            _rend,
            modo=(_rend or {}).get("modo"),
            idioma=idioma,
            simulado=os.getenv("SAZON_MODO_DEMO") == "1",
        )
        if _rend
        else ""
    )
    st.markdown(
        f'<div class="sa-insignia">{html.escape(_insignia)}</div>', unsafe_allow_html=True
    )

# --- Derecha: pizarra de precios ---------------------------------------------

with derecha:
    st.markdown(
        estilos.titulo_pizarra_html(
            texto("ofertas_titulo", idioma), texto("ofertas_subtitulo", idioma)
        ),
        unsafe_allow_html=True,
    )
    if st.session_state.error_pizarra:
        st.warning(st.session_state.error_pizarra)
        st.session_state.error_pizarra = None

    busqueda = st.text_input(
        texto("buscar", idioma),
        placeholder=texto("ejemplo_ph", idioma),
        key="busqueda_pizarra",
    )

    for grupo in productos_por_categoria(catalogo, busqueda):
        categoria = grupo["categoria"]
        # El emoji viene del dato de la categoría (frontend, P04).
        with st.expander(f"{categoria.get('emoji', '')} {categoria.get('nombre', categoria['id'])}", expanded=True):
            for producto in grupo["productos"]:
                fila = fila_pizarra(producto, categoria.get("emoji", ""))
                # Botón ancho de sobra: con la pizarra del alto del teléfono
                # «+ Agregar» no se trunca.
                col_fila, col_boton = st.columns([3, 1.6])
                with col_fila:
                    st.markdown(
                        estilos.fila_pizarra_html(
                            fila["nombre"],
                            fila["presentacion"],
                            fila["precio_texto"],
                            fila["mayoreo_texto"],
                            fila["emoji"],
                        ),
                        unsafe_allow_html=True,
                    )
                with col_boton:
                    # Cada clic suma una unidad: el botón queda siempre
                    # activo como «+ Agregar» (sin bloquearse tras el
                    # primer clic ni antes de pulsar A VENDER).
                    if st.button(
                        texto("agregar", idioma),
                        key=f"add_{producto['id']}",
                        help=texto("agregar_ayuda", idioma),
                        use_container_width=True,
                    ):
                        # Al agregar, la burbuja en el teléfono muestra la
                        # canasta que va sumando (ver ``_agregar_producto``);
                        # el error de P01 queda visible sobre la pizarra.
                        _agregar_producto(
                            producto["id"],
                            producto.get("nombre", producto["id"]),
                            error_en_chat=False,
                        )
                        st.rerun()

# --- Botones de compra FUERA del teléfono, debajo del panel izquierdo --------
# Limpiar carro (con el icono del carrito de compras) y Confirmar compra
# ya no van dentro del teléfono. Limpiar deja el bot despierto: se puede
# seguir agregando de inmediato, sin volver a pulsar A VENDER.
col_acciones, _col_vacia = st.columns([1, 1])
with col_acciones:
    col_limpiar, col_confirmar = st.columns([1, 1])
    with col_limpiar:
        if st.button(
            f"\U0001F6D2 {texto('vaciar', idioma)}",
            key="boton_vaciar",
            help=texto("vaciar_ayuda", idioma),
            use_container_width=True,
            disabled=not _activo or cantidad_en_carrito == 0,
        ):
            _vaciar_conversacion()
    with col_confirmar:
        # Siempre visible con su rótulo; sin compra que confirmar, no hace nada.
        if st.button(
            texto("confirmar", idioma),
            type="primary",
            use_container_width=True,
            key="boton_confirmar",
        ) and _activo and cantidad_en_carrito > 0:
            _confirmar()

# --- Panel de rendimiento, aviso de precios al pie (fuera de la pizarra) ------

with st.expander(texto("rendimiento", idioma), expanded=False):
    if st.session_state.rendimiento is None:
        st.caption(texto("sin_datos_rendimiento", idioma))
    else:
        try:
            conteos = contar_modos(leer_registro())
        except ValueError:
            conteos = None
        filas = rendimiento_filas(st.session_state.rendimiento, idioma, conteos)
        clave_campo, clave_valor = ("Campo", "Valor") if idioma == "es" else ("Field", "Value")
        st.table([{clave_campo: campo, clave_valor: valor} for campo, valor in filas])

# Aviso de precios de referencia: al pie de la pantalla, fuera de la pizarra.
st.caption(texto("aviso", idioma))
