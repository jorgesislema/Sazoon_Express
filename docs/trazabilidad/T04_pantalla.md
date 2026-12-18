# T04 - Pantalla: chat estilo WhatsApp y pizarra de precios (P04)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P04 de `PROMPTS.md`, con la aclaración del usuario de esta sesión sobre iconos (ver decisión 1)

## 1. Objetivo
Una página con el teléfono de chat a la izquierda y la pizarra de precios a la derecha, en claro/oscuro y español/inglés, sin login.

## 2. Que se hizo
- `app.py`: página Streamlit que solo conecta widgets con la lógica (`set_page_config` ancho, interruptores de tema e idioma, chat, buscador, pizarra, panel de rendimiento plegado y aviso al pie).
- `src/sazon/ui/logica.py`: lógica pura sin Streamlit (`procesar_texto`, `burbujas_confirmacion`, `productos_por_categoria`, `fila_pizarra`, `rendimiento_filas`, textos ES/EN).
- `src/sazon/ui/estilos.py`: CSS del teléfono y de la pizarra por tema, HTML escapado de burbujas y filas.
- `src/sazon/ui/__init__.py`: presentación del paquete.
- `tests/test_ui_logica.py`: 20 pruebas de lógica, textos, pizarra, rendimiento y estilos.
- `requirements.txt`: suma `streamlit>=1.37` (el núcleo sigue solo con biblioteca estándar).
- `docs/capturas/`: 5 capturas reales tomadas con servidor local y Chromium (ver sección 4).
- `README.md` e índice de trazabilidad actualizados.
- Este archivo y la fila T04 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Iconos (aclaración del usuario, 2026-12-18):** iconos en los scripts solo si son necesarios en el frontend. Así queda: ningún `.py` lleva un emoji literal (barrido verificado en esta tarea); la bandera de Ecuador del encabezado se escribe con su secuencia de escape en `src/sazon/ui/estilos.py` y el emoji de cada categoría se renderiza desde el dato `categorias.json`, tal como pide P04. La lógica y el núcleo no contienen ningún icono.
2. **Archivo extra `ui/logica.py`.** P04 nombra `app.py` y `ui/estilos.py`; la lógica se separó en `logica.py` para probarla sin levantar Streamlit, siguiendo la regla de pruebas de la tarea.
3. **Entrada del chat con un formulario** (`st.form` con `clear_on_submit`, nombre actual en Streamlit 1.66; la primera corrida con el nombre anterior falló y se corrigió). El botón de ejemplo "1 lb de arroz, comino y achiote" ejecuta el mismo flujo que enviar un mensaje.
4. **Modo demostración `SAZON_MODO_DEMO=1`**: interpreta solo con el respaldo sin IA (`plazo_segundos=0`), sin llamadas reales. Apagado por defecto; así se tomaron las capturas y el humo con `AppTest`. Las capturas no prueban el modelo real.
5. **Botón extra "Vaciar carrito"** bajo el chat, visible con productos en el carrito. P04 no lo pide; es una ayuda menor de uso en la misma zona del teléfono.
6. **Idioma y tema se recuerdan en la sesión** con las claves de los interruptores (`tema_oscuro`, `idioma_en`). El historial de mensajes ya escritos no se retraduce al cambiar el idioma: queda como se dijo.
7. **Buscador de la pizarra** filtra por palabras en nombre, presentación y categoría (sin tildes ni mayúsculas) en vez de reutilizar `buscar_producto` (que corta a 5 resultados y está pensado para pedidos).
8. **Panel de rendimiento**: al procesar un pedido guarda modelo, latencia, tokens/segundo y modo; al confirmar suma los tiempos por paso de `telemetria_paso` conservando lo anterior. Lo que no existe se lee "no disponible". El modo puede ser `modelo`, `respaldo` o `plantilla`.
9. **Errores de la pizarra** (por ejemplo stock) se muestran con `st.warning` usando los mensajes fijos de P01 y se limpian en la siguiente corrida.
10. **Ortografía:** textos y comentarios nuevos revisados en español, con los equivalentes en inglés de los títulos fijos de P02.

## 4. Pruebas
| Prueba | Comando | Resultado (PASA / FALLA / NO VERIFICADO) |
|---|---|---|
| Suite completa (P01 a P04) | `python -m pytest -q` | PASA (78) |
| Humo de la app con `AppTest` (Streamlit 1.66, modo demo) | guion en `AppTest`: ejemplo y confirmar | PASA: sin excepciones; ejemplo dejó total `$1.85`; confirmar agregó las burbujas del flujo y los pasos de telemetría |
| Capturas 390 px y 1280 px, claro y oscuro | servidor local + Chromium (`streamlit run app.py`) | PASA: 4 capturas de pantalla completa más 1 del teléfono tras confirmar; revisadas visualmente por quien construyó |
| Barrido de iconos en `.py` | guion de búsqueda de rangos emoji | PASA: ningún literal con icono en el código |

Salida real de la suite:

```
.....................................s.................................. [ 91%]
.......                                                                  [100%]
78 passed, 1 skipped in 1.33s
```

Capturas en `docs/capturas/` (tomadas tras pulsar el botón de ejemplo, con el carrito ya armado):

- `P04_celular_390_claro.png` y `P04_celular_390_oscuro.png`: en 390 px el chat va arriba y la pizarra queda debajo (se alcanza haciendo scroll).
- `P04_escritorio_1280_claro.png` y `P04_escritorio_1280_oscuro.png`: ambas zonas lado a lado.
- `P04_confirmacion_telefono.png`: recorte del teléfono tras "Confirmar compra", con resumen, receta de regalo, "De tu cocina" sin precios, venta sugerida y cruzada.

Notas honestas de las capturas: en el Chromium sin interfaz de este entorno, la bandera de Ecuador se ve dibujada como las letras "EC" (falta la fuente de emoji a color); en un navegador común se espera la bandera, pero eso queda NO VERIFICADO en dispositivo del usuario. No se tomaron capturas en inglés: el inglés está probado a nivel de lógica, no visualmente.

Para correr la pantalla: `pip install -r requirements.txt` y `streamlit run app.py`. En modo demostración sin modelo: `$env:SAZON_MODO_DEMO="1"` (PowerShell) y luego el mismo comando.

## 5. Que NO se hizo o quedo pendiente
- **Revisión del usuario pendiente:** P04 pide que el usuario abra las capturas y las apruebe antes de seguir. Quedan a la espera de esa aprobación.
- Sin llamada real al modelo en la pantalla (modo demo en las capturas; sin la variable, la pantalla sí intentaría usar el modelo configurado en `.env`).
- Sin publicación en enlace público (eso es P07) y sin agente (P05).
- Captura visual en inglés y bandera con fuente a color: NO VERIFICADO.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y los anteriores.
2. Corre: `python -m pytest -q` y `streamlit run app.py`; abre las capturas de `docs/capturas/`.
3. Siguiente tarea: P05 (agente para Fetch.ai / ASI:One), según el orden de `PROMPTS.md`. Antes de P05, la persona usuaria aprueba o pide cambios sobre estas capturas.

## 7. Riesgos
- Gasto: ninguno (capturas en modo demo, sin red al proveedor).
- Claves: ninguna en el código ni en las capturas.
- Datos: `data/raw/` no se editó; el emoji de las categorías se lee del dato.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## 8. Correcciones urgentes y mejoras comerciales (segunda pasada, 2026-12-18)

A pedido del usuario tras revisar las primeras capturas. Esta sección actualiza la evidencia: las capturas de la sección 4 quedaron reemplazadas por las de esta pasada, con los mismos nombres.

### Correcciones urgentes aplicadas
1. **Texto invisible en modo oscuro, corregido.** El CSS del tema oscuro ahora pinta de claro las etiquetas de Streamlit (`stWidgetLabel`, títulos `h1-h3`, etiquetas de interruptores, de campos de texto y el pie `stCaption`), oscurece el fondo de los campos de texto con su texto claro, y pone texto oscuro en los botones secundarios y del formulario (blancos en ambos temas). Verificado en las capturas oscuras de escritorio y celular.
2. **Barra superior de desarrollo oculta.** CSS: `header[data-testid="stHeader"]{visibility:hidden}` más `display:none` para la barra de herramientas, el botón Deploy y el widget de estado (runner). Ya no se ven en las capturas.
3. **Pie cortado, corregido en espíritu.** El contenedor principal lleva `padding-bottom:5rem` y el resumen del carrito con los botones quedó junto al teléfono; en las capturas nuevas de escritorio el pie "3 productos en el carrito · Total: $1.85" se lee completo. En celular el botón verde de WhatsApp puede quedar bajo el primer pantallazo: es el scroll normal de la página, no un corte.

### Mejoras visuales y de conversión aplicadas
4. **Fondo de tienda global.** Se generó una ilustración limpia de tienda de barrio (solo estantes, frascos, sacos y mostrador; sin celular, sin pizarra, sin textos ni personas) en `assets/fondo_tienda.webp` (1.1 MB). `app.py` la lee una sola vez (`st.cache_data`) y la pasa como `data:` al CSS, con velo cálido en claro y velo oscuro en modo oscuro. Sin el archivo, manda el degradado crema.
5. **Marco de teléfono.** Encabezado, cuerpo y barra inferior comparten borde grueso oscuro (`#17251f`) con esquinas redondeadas de 34 px arriba y abajo; el encabezado lleva barra de estado decorativa (5G y barras de señal, texto CSS) y avatar de tienda junto a "SaborAndino - Pedidos" con el subtítulo "En línea · Ecuador". Avatar y bandera van por escape en `estilos.py`: ningún literal de icono en el código fuente.
6. **Barra de envío dentro del teléfono.** El campo de texto y el botón Enviar van en la misma fila del formulario inferior (`st.columns` dentro de `st.form`), pegados al historial. Se eliminó el botón gris suelto de ejemplo que duplicaba el texto: el ejemplo queda como texto de ayuda del campo. En pantallas angostas las columnas se apilan (el botón va debajo del campo), como se ve en la captura de 390 px.
7. **Pizarra de madera y cabecera de ofertas.** Título grande "OFERTAS DEL DÍA" con subtítulo "SaborAndino · Ecuador" (en inglés: "DEALS OF THE DAY"), tipografía de tiza desde Google Fonts (Kalam y Patrick Hand, con respaldo cursivo si no carga la fuente), marco de madera de 6-8 px (`#6b4226`) sobre el título y sobre cada categoría desplegable, fondo verde pizarra `#1f2924`. El buscador queda entre el título y las categorías, sobre el fondo de la página (no dentro del marco): Streamlit no permite envolver widgets ya renderizados en un div propio.
8. **Mini icono por producto.** Cada fila lleva a la izquierda el emoji de su categoría, leído del dato (🌶️, 🌾, 🥩, 🧀), sin iconos nuevos escritos en el código. No hay fotos por producto porque el catálogo no trae imágenes.
9. **Venta sugerida accionable.** Tras confirmar, debajo de las burbujas aparecen las filas de la venta sugerida (o de especias populares) con su botón "+ Agregar" en la misma fila. Un clic suma el producto al carrito con las reglas de P01 y deja la burbuja "Agregado: … Total: $…". Las filas quedan entre el cuerpo del chat y la barra inferior, fuera del marco continuo del teléfono: es la limitación de no poder meter widgets de Streamlit dentro del HTML de una burbuja.
10. **Botón verde de WhatsApp.** Con productos en el carrito, bajo "Confirmar compra" va el enlace verde "Enviar pedido por WhatsApp ($X.XX)" a `wa.me` con el resumen ya redactado por la plantilla verificada de P03 (líneas, receta y total del programa). Sin número configurado, WhatsApp deja elegir el contacto; la función acepta un número opcional (solo dígitos) para cuando exista número de la tienda.

### Pruebas de esta pasada
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (83, 1 saltada) |
| Humo `AppTest` v2: escribir, enviar, confirmar, enlace WhatsApp presente, agregar sugerencia | guion temporal con `AppTest` | PASA: sugerencia agregada con burbuja "Agregado: Aceite vegetal. Total: $3.70" |
| Capturas nuevas (390/1280, claro/oscuro, confirmación y sugerencias) | servidor local + Chromium, modo demo | PASA: revisadas una a una; se corrigió además el título de categoría invisible y el texto de "Enviar" en oscuro, y se retocaron |

Salida real de la suite en esta pasada:

```
.....................................s.................................. [ 85%]
............                                                             [100%]
83 passed, 1 skipped in 1.20s
```

Capturas vigentes en `docs/capturas/`: `P04_celular_390_claro.png`, `P04_celular_390_oscuro.png`, `P04_escritorio_1280_claro.png`, `P04_escritorio_1280_oscuro.png`, `P04_confirmacion_telefono.png` (recorte del teléfono tras confirmar) y `P04_confirmacion_sugerencias.png` (zona baja con filas de venta sugerida y botones "+ Agregar").

### Pendiente honesto de esta pasada
- La revisión y aprobación del usuario sigue pendiente sobre estas capturas nuevas.
- La bandera de Ecuador se sigue viendo como "EC" en el Chromium de capturas por la fuente emoji del entorno (en navegador común se espera la bandera; NO VERIFICADO en dispositivo del usuario).
- El enlace de WhatsApp no lleva número de destino porque la tienda no lo ha dado; el botón abre `wa.me` a elegir contacto.
- La fuente de tiza se carga de Google Fonts: sin internet manda la cursiva del sistema (NO VERIFICADO sin conexión).
- El fondo va incrustado en cada corrida como `data:` (1.1 MB): en la publicación (P07) conviene servirlo como archivo estático si el hosting lo permite.

## 9. Tercera pasada: pizarra continua, contraste y botones (2026-12-18)

Ajustes pedidos tras la segunda revisión de capturas. Las capturas de las secciones anteriores quedaron reemplazadas por estas.

1. **Buscador dentro del marco de la pizarra.** Streamlit no permite envolver widgets ya creados en un `div` propio, así que la columna derecha completa es la pizarra: CSS `div[data-testid="stColumn"]:has(.sa-board-title)` con fondo verde pizarra, borde de madera de 8 px y radio de 18 px. Adentro van el título "OFERTAS DEL DÍA", el buscador (con etiqueta en tiza y campo oscuro con borde dorado) y las categorías desplegables, ya sin doble marco (el título y los acordeones perdieron su borde propio). En las capturas de escritorio se ve como una sola pieza continua.
2. **Contraste de la venta sugerida.** La sección se renderiza en un `st.container(border=True)` cuya caja (el `stLayoutWrapper` dentro de la columna, verificado inspeccionando el DOM real) recibe fondo `rgba(255,255,255,.88)`, radio de 12 px y texto oscuro siempre. Se detectó y corrigió en esta pasada que el título de la tarjeta salía como texto literal por falta de `unsafe_allow_html=True`.
3. **Botones "+ Agregar" verdes.** Los de la pizarra y los de la venta sugerida van en verde esmeralda `#1f7a4c` con letra blanca en negrita. Técnica: regla base discreta para todo botón secundario y reglas más específicas por contexto (columna de la pizarra y tarjeta de sugerencias) que ganan por especificidad. El botón Enviar del formulario no cambia (su `data-testid` es distinto y quedó verificado en el volcado del DOM). Las filas de sugerencia ensancharon su columna de botón (`[3, 1.6]`) porque con `[4, 1]` el texto salía cortado.
4. **"Vaciar carrito" discreto.** Ya no es un bloque blanco ancho: sin `use_container_width` (tamaño compacto a la izquierda), fondo transparente, borde fino `#b7a583` y texto rojo suave. Queda visualmente por debajo de "Confirmar compra" y del botón verde de WhatsApp, como se ve en las capturas.

Pruebas de esta pasada:

| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (84, 1 saltada) |
| Humo `AppTest` (escribir, enviar, confirmar, sugerencia) | guion temporal | PASA, sin cambios de comportamiento |
| Capturas nuevas de escritorio y celular | servidor local + Chromium, modo demo | PASA: marco continuo con buscador, tarjeta crema legible con botones verdes completos y "Vaciar carrito" discreto; revisadas una a una |

Salida real de la suite:

```
.....................................s.................................. [ 84%]
.............                                                            [100%]
84 passed, 1 skipped in 1.31s
```

Pendiente honesto: en celular la pizarra queda bajo el primer pantallazo (scroll normal, el marco es el mismo); la aprobación final de estas capturas sigue siendo del usuario antes de P05.

## 10. Pulido final para escenario: píldoras de contraste y oscuro por defecto (2026-12-18)

1. **Modo oscuro por defecto.** La pantalla arranca en oscuro (pensada para proyección): la función pura `tema_oscuro_por_defecto` en `ui/logica.py` devuelve oscuro salvo que `APP_THEME_DEFAULT=light` explícito; `.env.example` quedó en `dark`. El interruptor sigue permitiendo pasar a claro en la sesión.
2. **Píldoras tras textos sobre la foto.** El pie "N productos en el carrito · Total: $…" y las etiquetas de los interruptores llevan píldora semitransparente (blanca `.86` con borde en claro; negra `.48` con borde claro en oscuro) para leerse proyectados. Detalle verificado inspeccionando el DOM real de Streamlit 1.66: el pie vive en `stCaptionContainer` y los interruptores en contenedores `stCheckbox` (no `stToggle`), además de darles borde y sombra porque la píldora blanca sola se fundía con el fondo claro.
3. **Botón Enviar legible en oscuro.** Fondo blanco forzado en el botón del formulario (`stFormSubmitButton`): antes quedaba oscuro sobre oscuro al arrancar en el tema por defecto, y se corrigió en esta pasada.

Pruebas: suite completa `85 passed, 1 skipped` (salida real abajo), humo `AppTest` sin cambios de comportamiento, y capturas nuevas revisadas: la primera de cada par ahora es la oscura (arranque por defecto) y en la clara se ven las píldoras del pie y de ambos interruptores.

```
.....................................s.................................. [ 83%]
..............                                                           [100%]
85 passed, 1 skipped in 1.25s
```

Pendiente honesto: la aprobación final de capturas sigue siendo del usuario; en hosting (P07) el tema por defecto se puede fijar también con `APP_THEME_DEFAULT=light` si el evento prefiere claro.
