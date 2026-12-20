"""Estilos CSS de la pantalla (P04 y correcciones de usabilidad).

Todo el CSS y el HTML de burbujas y de la pizarra se arma aquí, en
funciones puras y probables sin levantar la aplicación. Los iconos
de este archivo son solo de presentación del frontend y hacen falta
para la identidad visual pedida: la bandera de Ecuador y el avatar
de la tienda se escriben con secuencias de escape para que el
archivo fuente no lleve los símbolos literales. El emoji de cada
categoría no está en el código: viene del dato ``categorias.json``
y lo pinta ``app.py``.

Correcciones aplicadas (segunda pasada de P04): etiquetas legibles
en modo oscuro, barra superior de desarrollo oculta, fondo cálido
con la ilustración de la tienda y velo, marco de teléfono con
avatar y barra de estado, y pizarra con marco de madera, tipografía
de tiza y cabecera de ofertas.
"""

from __future__ import annotations

import html

# Bandera de Ecuador (U+1F1E8 U+1F1EC) y avatar de tienda (U+1F3EA),
# solo para el encabezado del teléfono en el frontend.
BANDERA_ECUADOR = "\U0001F1EA\U0001F1E8"
AVATAR_TIENDA = "\U0001F3EA"

# Colores por tema: la lógica no conoce estos valores, solo el tema.
_TEMAS = {
    "light": {
        "fondo_app": "linear-gradient(160deg,#fff8e6,#fdeed3 55%,#f9e2bd)",
        "fondo_telefono": "#ece5dd",
        "burbuja_cliente": "#d9fdd3",
        "burbuja_tienda": "#ffffff",
        "texto": "#24301f",
        "borde": "#d8cfc0",
        "etiqueta": "#24301f",
        "velo": "rgba(72,44,8,0.30)",
        "panel": "rgba(255,250,235,0.76)",
        "input_fondo": "#ffffff",
        "input_texto": "#24301f",
        "input_borde": "#cfc3a5",
        "pildora_fondo": "rgba(255,255,255,.86)",
        "pildora_texto": "#24301f",
        "pildora_borde": "rgba(36,48,31,.30)",
    },
    "dark": {
        "fondo_app": "#111b21",
        "fondo_telefono": "#0b141a",
        "burbuja_cliente": "#005c4b",
        "burbuja_tienda": "#202c33",
        "texto": "#e9edef",
        "borde": "#2a3942",
        "etiqueta": "#e9edef",
        "velo": "rgba(0,0,0,0.58)",
        "panel": "rgba(8,14,12,0.74)",
        "input_fondo": "#202c33",
        "input_texto": "#e9edef",
        "input_borde": "#2a3942",
        "pildora_fondo": "rgba(0,0,0,.48)",
        "pildora_texto": "#e9edef",
        "pildora_borde": "rgba(233,237,239,.38)",
    },
}

# La pizarra es siempre de pizarrón oscuro con letras de tiza, en
# ambos temas: así se pidió en P04 y así se ve en las capturas.
PIZARRA_FONDO = "#1f2924"
PIZARRA_TIZA = "#f7f3df"
PIZARRA_DORADO = "#ffd97a"
MARCO_MADERA = "#6b4226"
MARCO_TELEFONO = "#17251f"

# Teléfono y pizarra comparten exactamente este alto (mismo tamaño en
# pantalla): el teléfono es una sola columna continua con marco
# propio y la pizarra desplaza su lista por dentro.
ALTO_PANEL = 660
ALTO_PANEL_PX = f"{ALTO_PANEL}px"

# Alto máximo del panel «Tu canasta» dentro del teléfono (desplaza por
# dentro si hay muchas líneas); ``app.py`` lo usa para repartir el
# alto del historial sin que el teléfono se corte.
ALTO_CANASTA_MAX = 124


def css_para_tema(tema: str, fondo_uri: str | None = None) -> str:
    """CSS completo de burbujas y pizarra para el tema dado.

    ``fondo_uri`` puede traer la ilustración de la tienda como imagen
    en ``data:`` (la lee ``app.py``); con velo oscuro o cálido según
    el tema, para que los textos sigan leyéndose encima. Sin imagen,
    el fondo es el degradado crema del tema claro.
    """
    if tema not in _TEMAS:
        raise ValueError("El tema debe ser 'light' o 'dark'.")
    c = _TEMAS[tema]
    fondo = (
        f'background-image:linear-gradient({c["velo"]},{c["velo"]}),url("{fondo_uri}");'
        "background-size:cover;background-position:center;background-attachment:fixed;"
        if fondo_uri
        else f'background-image:repeating-linear-gradient(45deg,rgba(120,72,20,.035) 0 6px,transparent 6px 12px),{c["fondo_app"]};'
    )
    return (
        "<style>"
        "@import url('https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&family=Patrick+Hand&display=swap');"
        # Sin barra superior de desarrollo (Deploy / menú): prototipo fuera.
        'header[data-testid="stHeader"]{visibility:hidden;height:0;}'
        '[data-testid="stToolbar"],[data-testid="stDeployButton"],'
        '[data-testid="stStatusWidget"]{display:none !important;}'
        f'[data-testid="stAppViewContainer"]{{color:{c["texto"]};{fondo}}}'
        f'[data-testid="stMainBlockContainer"]{{padding-bottom:5rem;background:{c["panel"]};border-radius:18px;}}'
        # Etiquetas y títulos legibles en ambos temas (corrección modo oscuro).
        f'[data-testid="stAppViewContainer"] h1,[data-testid="stAppViewContainer"] h2,'
        f'[data-testid="stAppViewContainer"] h3,[data-testid="stWidgetLabel"] p,'
        f'[data-testid="stCheckbox"] label p,[data-testid="stTextInput"] label p,'
        f'[data-testid="stCaptionContainer"] p{{color:{c["etiqueta"]} !important;}}'
        f'[data-testid="stTextInput"] input{{background:{c["input_fondo"]} !important;'
        f'color:{c["input_texto"]} !important;border:1px solid {c["input_borde"]} !important;'
        "height:42px;font-size:1rem !important;}"
        "[data-testid=\"stTextInput\"] input::placeholder{color:#8a917f !important;}"
        # Caja de escritura del teléfono: letra grande y bien visible, con
        # lo que se escribe siempre a la vista (varias líneas visibles).
        f'[data-testid="stTextArea"] textarea{{background:{c["input_fondo"]} !important;'
        f'color:{c["input_texto"]} !important;border:1px solid {c["input_borde"]} !important;'
        "font-size:1rem !important;line-height:1.35 !important;"
        "border-radius:20px !important;padding:.55rem .9rem !important;}}"
        '[data-testid="stTextArea"] textarea::placeholder{color:#8a917f !important;}'
        # Píldoras tras textos sobre la foto (pie del carrito e interruptores):
        # se leen perfecto proyectados, en claro y en oscuro.
        f'[data-testid="stCaptionContainer"] p{{background:{c["pildora_fondo"]};'
        f'color:{c["pildora_texto"]} !important;border-radius:999px;'
        f'border:1px solid {c["pildora_borde"]};box-shadow:0 1px 4px rgba(0,0,0,.18);'
        "padding:.28rem .85rem;display:inline-block;}"
        f'[data-testid="stCheckbox"] p{{background:{c["pildora_fondo"]} !important;'
        f'color:{c["pildora_texto"]} !important;border-radius:999px;'
        f'border:1px solid {c["pildora_borde"]} !important;box-shadow:0 1px 4px rgba(0,0,0,.18);'
        "padding:.28rem .8rem;}"
        # El botón Enviar del formulario va blanco en ambos temas (texto oscuro).
        '[data-testid="stFormSubmitButton"] button{background:#ffffff !important;'
        "border:1px solid #cfc3a5 !important;height:42px;}"
        # Teléfono continuo: la columna entera lleva el marco (ver abajo);
        # encabezado, cuerpo, canasta y formulario van sin borde propio ni
        # huecos entre bloques, para que el teléfono nunca se vea cortado.
        ".sa-wa-header{box-sizing:border-box;background:#075e54;color:#ffffff;"
        "padding:.45rem .9rem .8rem;}"
        ".sa-status{display:flex;justify-content:space-between;align-items:center;"
        "font-size:.68rem;opacity:.9;padding:0 .3rem .35rem;letter-spacing:.08em;}"
        ".sa-notch{width:82px;height:15px;background:#0b141a;border-radius:999px;flex:none;}"
        ".sa-wa-title-row{display:flex;align-items:center;gap:.6rem;}"
        ".sa-back{font-size:1.6rem;line-height:1;opacity:.9;flex:none;}"
        ".sa-wa-icons{margin-left:auto;display:flex;gap:.65rem;align-items:center;"
        "font-size:.95rem;opacity:.95;flex:none;}"
        ".sa-avatar{width:38px;height:38px;border-radius:50%;background:#ffffff;"
        "display:flex;align-items:center;justify-content:center;font-size:1.15rem;flex:none;}"
        ".sa-wa-name{display:block;font-weight:700;line-height:1.2;font-size:1rem;}"
        ".sa-wa-sub{display:block;font-size:.75rem;opacity:.85;line-height:1.3;}"
        ".sa-wa-flag{font-size:1rem;flex:none;}"
        f".sa-wa-body{{box-sizing:border-box;background:{c['fondo_telefono']};"
        "background-image:radial-gradient(rgba(0,0,0,.05) 1px,transparent 1.4px);"
        "background-size:22px 22px;"
        "padding:.8rem;display:flex;flex-direction:column;gap:.5rem;"
        "overflow:visible;}"
        # La columna del teléfono como marco único: mismo alto que la
        # pizarra, esquinas redondeadas y bloques pegados sin huecos.
        'div[data-testid="stColumn"]:has(.sa-wa-header){box-sizing:border-box;'
        f"background:{c['fondo_telefono']};border:6px solid {MARCO_TELEFONO};"
        f"border-radius:34px;height:{ALTO_PANEL_PX};max-height:{ALTO_PANEL_PX};"
        "overflow:hidden;padding:0 !important;}"
        # Solo el bloque superior de la columna: los bloques anidados
        # (tarjeta de sugerencias, filas de botones) conservan su aire.
        'div[data-testid="stColumn"]:has(.sa-wa-header) > [data-testid="stVerticalBlock"]'
        "{gap:0 !important;}"
        'div[data-testid="stColumn"]:has(.sa-wa-header) > [data-testid="stVerticalBlock"]'
        ' > [data-testid="stElementContainer"]'
        "{margin:0 !important;}"
        f".sa-canasta{{box-sizing:border-box;background:{c['fondo_telefono']};"
        f"border-top:1px solid {c['borde']};color:{c['texto']};"
        f"max-height:{ALTO_CANASTA_MAX}px;overflow-y:auto;"
        "padding:.5rem .8rem;font-size:.92rem;line-height:1.35;}"
        ".sa-canasta-titulo{font-weight:700;margin-bottom:.2rem;}"
        ".sa-insignia{font-size:.72rem;text-align:center;opacity:.85;"
        f"color:{c['texto']};min-height:1.4rem;padding:.15rem .5rem;}}"
        ".sa-canasta-total{font-weight:700;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body){scrollbar-width:thin;'
        "scrollbar-color:#1f7a4c transparent;border:none !important;"
        "box-shadow:none !important;background:transparent;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar{width:9px;}'
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar-thumb'
        "{background:#1f7a4c;border-radius:999px;}"
        '[data-testid="stVerticalBlock"]:has(.sa-wa-body)::-webkit-scrollbar-track'
        "{background:transparent;}"
        '[data-testid="stForm"]{box-sizing:border-box;margin:0;'
        f"background:{c['fondo_telefono']};border:none;border-top:1px solid {c['borde']};"
        "padding:.4rem .7rem .4rem;}"
        ".sa-bubble{max-width:82%;padding:.55rem .75rem;border-radius:12px;"
        f"font-size:.95rem;line-height:1.35;color:{c['texto']};"
        "box-shadow:0 1px 2px rgba(0,0,0,.18);white-space:normal;}"
        f".sa-client{{align-self:flex-end;background:{c['burbuja_cliente']};"
        "border-bottom-right-radius:2px;}"
        f".sa-store{{align-self:flex-start;background:{c['burbuja_tienda']};"
        "border-bottom-left-radius:2px;}"
        # Pizarra de madera con tipografía de tiza.
        ".sa-board-title{box-sizing:border-box;background:transparent;"
        f"color:{PIZARRA_TIZA};border-radius:12px;"
        "padding:.4rem .9rem .1rem;text-align:center;"
        "font-family:'Kalam','Patrick Hand',cursive;font-size:1.65rem;font-weight:700;"
        "letter-spacing:.06em;line-height:1.1;}"
        f".sa-board-sub{{background:transparent;color:{PIZARRA_DORADO};text-align:center;"
        "font-family:'Patrick Hand','Kalam',cursive;font-size:1rem;letter-spacing:.12em;"
        "padding:0 .9rem .7rem;}"
        # La columna derecha entera es la pizarra física: título, buscador y
        # categorías dentro del mismo marco de madera continuo.
        'div[data-testid="stColumn"]:has(.sa-board-title){box-sizing:border-box;'
        f"background:{PIZARRA_FONDO};border:8px solid {MARCO_MADERA};border-radius:18px;"
        f"padding:1rem 1rem 1.1rem;height:{ALTO_PANEL_PX};max-height:{ALTO_PANEL_PX};"
        "overflow-y:auto;"
        "scrollbar-width:thin;scrollbar-color:#8a5a33 transparent;}"
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar{width:11px;}'
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar-thumb'
        f"{{background:{MARCO_MADERA};border-radius:999px;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title)::-webkit-scrollbar-track'
        "{background:transparent;}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stWidgetLabel"] p'
        f"{{color:{PIZARRA_TIZA} !important;font-family:'Patrick Hand','Kalam',cursive;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stTextInput"] input'
        f"{{background:#16211a !important;color:{PIZARRA_TIZA} !important;"
        f"border:1px solid {PIZARRA_DORADO} !important;}}"
        'div[data-testid="stColumn"]:has(.sa-board-title) [data-testid="stTextInput"] input::placeholder'
        "{color:#9db3a4 !important;}"
        '[data-testid="stExpander"]:has(.sa-board-row){background:#16211a;'
        "border:none;border-radius:12px;margin-bottom:.65rem;}"
        f'[data-testid="stExpander"]:has(.sa-board-row) summary{{background:transparent;'
        f"color:{PIZARRA_TIZA};border-radius:10px 10px 0 0;}}"
        f'[data-testid="stExpander"]:has(.sa-board-row) summary p{{color:{PIZARRA_TIZA} !important;'
        "font-family:'Patrick Hand','Kalam',cursive;font-size:1.05rem;}"
        # Botones secundarios y de formulario (blancos en ambos temas): texto oscuro siempre.
        '[data-testid="stBaseButton-secondary"] p,[data-testid="stBaseButton-secondary"] span,'
        '[data-testid="stFormSubmitButton"] p,[data-testid="stFormSubmitButton"] span'
        '{color:#24301f !important;}'
        f".sa-board-row{{background:{PIZARRA_FONDO};color:{PIZARRA_TIZA};"
        "display:flex;align-items:baseline;gap:.6rem;padding:.45rem .9rem;"
        "border-bottom:1px dotted rgba(247,243,223,.45);font-size:1.02rem;"
        "font-family:'Patrick Hand','Kalam',cursive;}"
        f".sa-board-row .sa-dots{{flex:1;border-bottom:2px dotted {PIZARRA_DORADO};"
        "opacity:.75;min-width:1.2rem;}"
        ".sa-board-row small{opacity:.8;}"
        ".sa-board-row .sa-mini{font-size:1rem;margin-right:.35rem;}"
        f".sa-board-row .sa-mayoreo{{color:{PIZARRA_DORADO};font-size:.88rem;display:block;}}"
        f".sa-board-row b{{color:{PIZARRA_TIZA};}}"
        # Tarjeta de venta sugerida: crema casi opaca, texto siempre oscuro.
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo)'
        "{background:rgba(255,255,255,.88);border:1px solid #e7dbc0;border-radius:12px;"
        "padding:12px;box-sizing:border-box;}"
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) li'
        "{color:#24301f !important;}"
        ".sa-sugerida-titulo{color:#24301f;font-weight:700;margin-bottom:.4rem;}"
        # El contenedor del chat también envuelve a la tarjeta sugerida:
        # se le quita el fondo crema para que no pinte todo el historial.
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-wa-body)'
        "{background:transparent !important;border:none !important;"
        "padding:0 !important;box-shadow:none !important;}"
        # Botón secundario discreto por defecto (Limpiar carro):
        # transparente, borde fino y texto rojo suave; no compite con pagar.
        'button[data-testid="stBaseButton-secondary"]{background:transparent !important;'
        "border:1px solid #b7a583 !important;box-shadow:none !important;min-height:0;}"
        'button[data-testid="stBaseButton-secondary"] p{color:#a35a5a !important;font-weight:600;}'
        # "+ Agregar" de pizarra y de sugerencias: verde esmeralda, letra blanca.
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"],'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"]'
        "{background:#1f7a4c !important;border-color:#1f7a4c !important;}"
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"] p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"] p{color:#ffffff !important;font-weight:700;}'
        # El rótulo «+ Agregar» / «✓ Agregado» se lee entero, sin truncarse.
        'div[data-testid="stColumn"]:has(.sa-board-title) button[data-testid="stBaseButton-secondary"] p,'
        '[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(.sa-sugerida-titulo) '
        'button[data-testid="stBaseButton-secondary"] p{font-size:.88rem !important;white-space:nowrap;}'
        "</style>"
    )


def burbuja_html(rol: str, texto: str) -> str:
    """HTML escapado de una burbuja: cliente a la derecha, tienda a la izquierda."""
    if rol not in ("cliente", "tienda"):
        raise ValueError("El rol de la burbuja debe ser 'cliente' o 'tienda'.")
    clase = "sa-client" if rol == "cliente" else "sa-store"
    contenido = html.escape(str(texto)).replace("\n", "<br>")
    return f'<div class="sa-bubble {clase}">{contenido}</div>'


def cuerpo_telefono_html(mensajes: list[dict]) -> str:
    """El cuerpo del teléfono con todas las burbujas en un solo bloque.

    Va en un solo ``st.markdown`` para que el flex column ordene
    cliente a la derecha y tienda a la izquierda.
    """
    burbujas = "".join(burbuja_html(m["rol"], m["texto"]) for m in mensajes)
    return f'<div class="sa-wa-body">{burbujas}</div>'


def canasta_html(titulo: str, lineas: list[str], total_texto: str = "", vacia_texto: str = "") -> str:
    """Panel «Tu canasta» dentro del teléfono: líneas que van sumando y total.

    Sin líneas muestra ``vacia_texto``; con líneas, cada una escapada y
    el total en negrita al final. El alto lo capa ``.sa-canasta``.
    """
    if lineas:
        cuerpo = "".join(f"<div>{html.escape(linea)}</div>" for linea in lineas)
        total = (
            f'<div class="sa-canasta-total">{html.escape(total_texto)}</div>' if total_texto else ""
        )
    else:
        cuerpo = f"<div>{html.escape(vacia_texto)}</div>"
        total = ""
    return (
        '<div class="sa-canasta">'
        f'<div class="sa-canasta-titulo">{html.escape(titulo)}:</div>'
        f"{cuerpo}{total}"
        "</div>"
    )


def cabecera_telefono_html(titulo: str, subtitulo: str = "") -> str:
    """Encabezado del teléfono: barra de estado, avatar, nombre y bandera."""
    subtitulo_html = (
        f'<div class="sa-wa-sub">{html.escape(subtitulo)}</div>' if subtitulo else ""
    )
    return (
        '<div class="sa-wa-header">'
        '<div class="sa-status"><span>9:41</span><span class="sa-notch"></span>'
        "<span>5G ▂▄▆█</span></div>"
        '<div class="sa-wa-title-row">'
        '<span class="sa-back">‹</span>'
        f'<span class="sa-avatar">{AVATAR_TIENDA}</span>'
        f'<span><span class="sa-wa-name">{html.escape(titulo)}</span>{subtitulo_html}</span>'
        '<span class="sa-wa-icons"><span>☎</span><span>⋮</span></span>'
        f'<span class="sa-wa-flag">{BANDERA_ECUADOR}</span>'
        "</div>"
        "</div>"
    )


def fila_pizarra_html(
    nombre: str,
    presentacion: str,
    precio_texto: str,
    mayoreo_texto: str | None,
    emoji_categoria: str = "",
) -> str:
    """Una fila de la pizarra: icono de categoría, nombre, puntos de tiza y precio."""
    mayoreo = (
        f'<span class="sa-mayoreo">{html.escape(mayoreo_texto)}</span>' if mayoreo_texto else ""
    )
    mini_icono = (
        f'<span class="sa-mini">{html.escape(emoji_categoria)}</span>' if emoji_categoria else ""
    )
    return (
        '<div class="sa-board-row">'
        f"<span>{mini_icono}{html.escape(nombre)} <small>({html.escape(presentacion)})</small>{mayoreo}</span>"
        '<span class="sa-dots"></span>'
        f"<b>{html.escape(precio_texto)}</b>"
        "</div>"
    )


def titulo_pizarra_html(titulo: str, subtitulo: str = "") -> str:
    """Cabecera de la pizarra: título de ofertas y subtítulo, en marco de madera."""
    subtitulo_html = (
        f'<div class="sa-board-sub">{html.escape(subtitulo)}</div>' if subtitulo else ""
    )
    return (
        f'<div class="sa-board-title">{html.escape(titulo)}</div>{subtitulo_html}'
    )
