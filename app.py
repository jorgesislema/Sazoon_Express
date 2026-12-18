"""Sazón Express: pantalla de pedidos (P04) con Streamlit.

Izquierda: teléfono con chat estilo WhatsApp. Derecha: pizarra de
precios por categoría. Arriba: interruptores de tema e idioma, que
se recuerdan en la sesión. Abajo: panel de rendimiento plegado.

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
    crear_carrito,
    formato_dinero,
    registrar_paso,
    registrar_pasos,
    resumen,
)
from sazon.flujo import TITULOS
from sazon.interprete import MENSAJE_BIENVENIDA
from sazon.llm import _leer_dotenv
from sazon.ui import estilos
from sazon.ui.logica import (
    burbujas_confirmacion,
    contar_items,
    fila_pizarra,
    idioma_desde_interruptor,
    mensaje_agregado,
    procesar_texto,
    productos_por_categoria,
    rendimiento_filas,
    sugerencias_accionables,
    tema_desde_interruptor,
    tema_oscuro_por_defecto,
    texto,
    url_whatsapp_pedido,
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
    st.session_state.carrito = crear_carrito(catalogo)
if "mensajes" not in st.session_state:
    idioma_inicial = idioma_desde_interruptor(bool(st.session_state.idioma_en))
    st.session_state.mensajes = [
        {"rol": "tienda", "texto": MENSAJE_BIENVENIDA[idioma_inicial]}
    ]
if "rendimiento" not in st.session_state:
    st.session_state.rendimiento = None
if "error_pizarra" not in st.session_state:
    st.session_state.error_pizarra = None
if "sugerencias" not in st.session_state:
    st.session_state.sugerencias = []


def _idioma_actual() -> str:
    return idioma_desde_interruptor(bool(st.session_state.idioma_en))


def _kwargs_interpretar() -> dict:
    """Modo demostración sin modelo, solo si la variable está encendida."""
    if os.getenv("SAZON_MODO_DEMO") == "1":
        return {"plazo_segundos": 0}
    return {}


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
        **_kwargs_interpretar(),
    )
    # Telemetría local (P06): solo paso, tiempo y modo; nunca el texto.
    registrar_paso(
        "interpretar_pedido", (time.perf_counter() - inicio) * 1000, resultado.modo
    )
    st.session_state.carrito = resultado.carrito
    st.session_state.mensajes.append({"rol": "tienda", "texto": resultado.respuesta_tienda})
    metricas = resultado.metricas or {}
    st.session_state.rendimiento = {
        "modelo": metricas.get("modelo"),
        "latencia_ms": metricas.get("latencia_ms"),
        "tokens_por_seg": metricas.get("tokens_por_seg"),
        "modo": resultado.modo,
        "pasos": [],
    }
    st.rerun()


def _confirmar() -> None:
    """Confirma la compra y agrega las burbujas del flujo (P02)."""
    idioma = _idioma_actual()
    datos = confirmar_compra(catalogo, st.session_state.carrito, idioma)
    for burbuja in burbujas_confirmacion(datos, idioma):
        st.session_state.mensajes.append({"rol": "tienda", "texto": burbuja})
    previo = st.session_state.rendimiento or {
        "modelo": None,
        "latencia_ms": None,
        "tokens_por_seg": None,
        "modo": None,
    }
    st.session_state.rendimiento = {**previo, "pasos": datos["telemetria_paso"]}
    registrar_pasos(datos["telemetria_paso"], modo="plantilla")
    # Venta sugerida accionable: botones "+ Agregar" bajo el chat.
    st.session_state.sugerencias = sugerencias_accionables(datos)
    st.rerun()


def _agregar_sugerencia(indice: int) -> None:
    """Agrega una sugerencia al carrito con un clic y avisa en el chat."""
    idioma = _idioma_actual()
    if not (0 <= indice < len(st.session_state.sugerencias)):
        return
    item = st.session_state.sugerencias[indice]
    try:
        st.session_state.carrito = agregar(st.session_state.carrito, item["id"], 1)
    except ValueError as error_contrato:
        # Mensajes fijos y claros de P01, como burbuja de la tienda.
        st.session_state.mensajes.append({"rol": "tienda", "texto": str(error_contrato)})
        st.rerun()
    st.session_state.sugerencias.pop(indice)
    total = resumen(catalogo, st.session_state.carrito)["total"]
    st.session_state.mensajes.append(
        {"rol": "tienda", "texto": mensaje_agregado(item["nombre"], total, idioma)}
    )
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

izquierda, derecha = st.columns([1, 1.15], gap="large")

# --- Izquierda: teléfono con chat estilo WhatsApp ----------------------------

with izquierda:
    st.markdown(
        estilos.cabecera_telefono_html("SaborAndino - Pedidos", texto("en_linea", idioma)),
        unsafe_allow_html=True,
    )
    st.markdown(estilos.cuerpo_telefono_html(st.session_state.mensajes), unsafe_allow_html=True)

    # Venta sugerida accionable en tarjeta crema: un clic suma el faltante.
    if st.session_state.sugerencias:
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

    # Barra inferior del teléfono: texto y Enviar en la misma fila.
    with st.form("formulario_pedido", clear_on_submit=True):
        col_entrada, col_enviar = st.columns([4, 1])
        with col_entrada:
            entrada = st.text_input(
                texto("escribe", idioma),
                placeholder=texto("ejemplo_ph", idioma),
                key="entrada_pedido",
                label_visibility="collapsed",
            )
        with col_enviar:
            enviar = st.form_submit_button(texto("enviar", idioma), use_container_width=True)
    if enviar:
        _enviar(entrada)

    cantidad_en_carrito = contar_items(st.session_state.carrito)
    if cantidad_en_carrito > 0:
        total_actual = resumen(catalogo, st.session_state.carrito)["total"]
        st.caption(
            f"{cantidad_en_carrito} {texto('productos_en_carrito', idioma)}"
            f" · Total: {formato_dinero(total_actual)}"
        )
        if st.button(texto("confirmar", idioma), type="primary", use_container_width=True, key="boton_confirmar"):
            _confirmar()
        # Verde WhatsApp: abre wa.me con el resumen ya redactado.
        st.link_button(
            f"{texto('whatsapp_enviar', idioma)} ({formato_dinero(total_actual)})",
            url_whatsapp_pedido(catalogo, st.session_state.carrito, idioma),
            use_container_width=True,
            key="boton_whatsapp",
        )
        if st.button(
            texto("vaciar", idioma), key="boton_vaciar", help=texto("vaciar_ayuda", idioma)
        ):
            st.session_state.carrito = crear_carrito(catalogo)
            st.rerun()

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
                col_fila, col_boton = st.columns([4, 1])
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
                    if st.button(
                        texto("agregar", idioma),
                        key=f"add_{producto['id']}",
                        help=texto("agregar_ayuda", idioma),
                        use_container_width=True,
                    ):
                        try:
                            st.session_state.carrito = agregar(
                                st.session_state.carrito, producto["id"], 1
                            )
                        except ValueError as error_contrato:
                            # Mensajes fijos y claros de P01.
                            st.session_state.error_pizarra = str(error_contrato)
                        st.rerun()

# --- Panel de rendimiento y aviso al pie --------------------------------------

with st.expander(texto("rendimiento", idioma), expanded=False):
    if st.session_state.rendimiento is None:
        st.caption(texto("sin_datos_rendimiento", idioma))
    else:
        filas = rendimiento_filas(st.session_state.rendimiento, idioma)
        clave_campo, clave_valor = ("Campo", "Valor") if idioma == "es" else ("Field", "Value")
        st.table([{clave_campo: campo, clave_valor: valor} for campo, valor in filas])

st.caption(texto("aviso", idioma))
