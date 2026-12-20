# T13 - Ajustes pedidos por el usuario tras la re-verificación

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat (vaciar borra la conversación y deshabilita WhatsApp; área de escritura más grande; normalizar y detectar faltas de ortografía). No es un prompt nuevo de `PROMPTS.md`.

## 1. Objetivo
Tres ajustes de uso diario: vaciar de verdad, escribir cómodo y tolerar palabras mal escritas sin romper nada.

## 2. Que se hizo
- `app.py`: "Vaciar carrito" ahora reinicia la conversación completa (carrito vacío, solo la burbuja de bienvenida, sin sugerencias ni rendimiento previo) vía `estado_inicial_conversacion` de la lógica de UI. El botón de WhatsApp se renderiza siempre pero **deshabilitado** cuando no hay productos (y con su estilo apagado), y habilitado con el total cuando hay carrito.
- `app.py` + `src/sazon/ui/estilos.py`: el campo de escritura pasó de `text_input` a área de texto de 110 px de alto (en esta versión de Streamlit el parámetro es `height`, no `rows`: lo destapó el humo con `AppTest`), con colores de texto forzados en ambos temas para que lo escrito se vea entero al entrar.
- `src/sazon/interprete.py`: corrección ortográfica determinista en el respaldo. Si una palabra de 4+ letras no encuentra producto, se busca la palabra del catálogo más parecida (similitud de secuencia >= 0,82 sobre nombres, presentaciones y etiquetas) y se anota la corrección (`original`/`corregida`); la respuesta la muestra ("Entendí «comimo» como comino") tanto en pantalla como en el agente. La normalización previa sin tildes/mayúsculas/puntuación se mantiene.
- `src/sazon/ui/logica.py`: `estado_inicial_conversacion` compartido entre arranque y botón Vaciar; las correcciones viajan en `ResultadoMensaje` y se pintan tras el total.
- `agent/manejador.py`: las correcciones también se anexan a la respuesta del agente.
- `tests/test_intencion.py` (+3): "comimo" y "aroz" se corrigen y avisan; una palabra sin parecido ("zzzqqq") no inventa corrección ni producto.
- `tests/test_ui_logica.py` (+1): el estado inicial tras vaciar es bienvenida sola, carrito 0, sin sugerencias ni rendimiento.
- Este archivo y la fila T13 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Vaciar = reinicio completo**, no solo carrito: la conversación vuelve a la burbuja de bienvenida del idioma actual, se limpian sugerencias accionables y rendimiento. Los chips de ejemplo reaparecen (no hay mensajes del cliente), que es el comportamiento ya documentado en P09.
2. **WhatsApp deshabilitado se ve deshabilitado:** además del `disabled` del widget, el CSS pinta el enlace atenuado (`a[disabled]`; en Streamlit 1.66 el atributo real en el `<a>` es `disabled`, no `aria-disabled` — verificado inspeccionando el DOM). Sin productos el botón muestra `$0.00` atenuado; con productos, verde con el total.
3. **Corrección ortográfica acotada:** solo con similitud >= 0,82 y ganadora única por puntaje (en empate resuelve el orden alfabético del vocabulario); palabras cortas (<4) no se corrigen. No usa el modelo: es determinista y rápida, coherente con reglas-primero de P11. El aviso nombra la palabra original y la corregida, nunca un precio distinto.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Nuevas de ortografía/estado | `python -m pytest tests/test_intencion.py tests/test_ui_logica.py -q` | PASA |
| Suite completa | `python -m pytest -q` | PASA (155, 1 saltada) |
| Humo de app: WhatsApp deshabilitado al inicio y tras vaciar, conversación borrada | guion temporal con `AppTest` (modo demo) | PASA: `disabled=True` inicial y tras vaciar; 1 solo mensaje (bienvenida); habilitado con productos |
| Captura visual del área y del botón apagado | servidor local + Chromium, modo demo | PASA: área de texto alta visible y WhatsApp atenuado en `verificacion/capturas/chips_escritorio_claro.png` |

Salida real de la suite:

```
............s........................................................... [ 92%]
............                                                             [100%]
155 passed, 1 skipped in 3.13s
```

Humo de la app (salida real, recortada):

```
link inicial disabled: True
link con productos disabled: False
tras vaciar mensajes: [{'rol': 'tienda', 'texto': '¡Hola! Soy Sazón Express. ...'}]
link tras vaciar disabled: True
SMOKE_AJUSTES_OK
```

## 5. Que NO se hizo o quedo pendiente
- La corrección ortográfica no cubre errores de tipeo muy alejados (similitud < 0,82) ni palabras de menos de 4 letras; esos casos siguen cayendo al modelo si hay segmento dudoso, o a `no_entendidos`.
- Sin cambios en precios, totales, mayoreo ni datos.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y T12.
2. Corre: `python -m pytest -q` y `streamlit run app.py` (escribe "2 fundas de comimo" y mira el aviso; pulsa Vaciar carrito y mira la conversación).
3. Sigue pendiente la P10 independiente (otra IA) y las aprobaciones de publicación/registro de T07.

## 7. Riesgos
- Gasto: ninguno (sin llamadas reales en esta tarea).
- Datos: `data/raw/` sin tocar; `tests/` local por `.gitignore` como siempre.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## Segunda vuelta: chips abajo y barras deslizantes internas

Pedido posterior del usuario sobre la captura: sacar los dos botones de ejemplo de adentro del teléfono (pantalla limpia) y poder leer la lista y el chat con barra deslizante sin bajar la página.

- **Chips debajo del teléfono**, no entre la bienvenida y el campo: se renderizan después del formulario, fuera del marco del teléfono, y desaparecen tras el primer mensaje del cliente. La constante `MOSTRAR_EJEMPLOS` sigue siendo el único interruptor.
- **Chat con scroll interno:** el cuerpo del teléfono tiene alto máximo de 340 px con `overflow-y:auto` y barra verde; los mensajes nuevos se leen moviendo esa barra, sin desplazar la página.
- **Pizarra con scroll interno:** la columna del marco de madera tiene `max-height: calc(100vh - 190px)` con `overflow-y:auto` y barra color madera; en escritorio medido: alto visible 844 px sobre un contenido de 3458 px, desplazable (verificado en Chromium fijando `scrollTop`, captura `verificacion/capturas/scroll_interno_escritorio.png`).
- **Defecto cazado en esa captura y corregido:** en oscuro, las viñetas de la venta sugerida salían casi blancas sobre la tarjeta crema porque son `<li>`, no `<p>`; el CSS ahora cubre ambos en la tarjeta de sugerencias.
- Pruebas: aserciones CSS nuevas en `tests/test_ui_logica.py` (sin funciones nuevas; la suite sigue en **155 passed, 1 skipped**) y verificación visual de las capturas de chips y del scroll interno ya citadas.

## Tercera vuelta: bienvenida bilingüe y proporciones exactas del teléfono

Pedido del usuario con captura en inglés (la bienvenida quedaba en español) y medidas concretas de teléfono:

- **La bienvenida cambia con el idioma:** se guarda con clave `bienvenida` y `mensajes_para_pintar` (en `ui/logica.py`) la repinta siempre en el idioma actual; el resto del historial no se retraduce. Prueba: `test_la_bienvenida_cambia_con_el_idioma`.
- **Teléfono de 375 px con alto fijo por piezas:** encabezado (~95 px con barra de estado 9:41 + muesca, chevrón, avatar e iconos), historial en `st.container(height=430)` con scroll interno nativo de Streamlit (el cuerpo solo rellena el fondo con puntos tipo WhatsApp, `height:430px`), y barra inferior anclada. Las sugerencias accionables se renderizan **dentro** de ese contenedor, así el input nunca se mueve cuando aparecen.
- **Columnas `[1, 1.45]`:** el teléfono mantiene su silueta (375 px centrados en su columna) y la pizarra gana ancho; su alto máximo subió a `calc(100vh - 140px)`.
- **Vuelta al input de una línea:** el área de texto de la vuelta anterior se reemplazó por `st.text_input` de 42 px con Enviar alineado a la derecha (columnas `[3, 1.2]` por el truncamiento visto en pantalla). Lo que se escribe se ve entero en la fila (una línea; el texto largo se desplaza dentro del campo).
- Defecto cazado en la primera captura de esta vuelta y corregido: sin altura fija en el cuerpo, el contenedor de 430 px dejaba ver la foto en el hueco central; con `height:430px` en el cuerpo el fondo rellena parejo.
- Suite tras esta vuelta: **157 passed, 1 skipped**; capturas `verificacion/capturas/chips_*.png` y `pantalla_*.png` re-tomadas y revisadas (welcome en inglés visible en `pantalla_1280_claro_en.png`).

## Tercera vuelta: bienvenida bilingüe, teléfono normal y pizarra más larga

Pedido posterior del usuario con captura en inglés donde la bienvenida quedaba en español:

- **La bienvenida cambia con el idioma.** La burbuja inicial se guarda con clave `bienvenida` y `mensajes_para_pintar` la repinta siempre en el idioma actual (`MENSAJE_BIENVENIDA`); el resto del historial no se retraduce. Verificado en la captura `pantalla_1280_claro_en.png` ("Hi! I'm Sazón Express…") y en `test_la_bienvenida_cambia_con_el_idioma`.
- **Teléfono con aspecto de teléfono normal:** más alto y angosto (392 px), barra de estado con hora y muesca central, chevrón de regreso, avatar con subtítulo en línea y glifos de llamada/menú junto a la bandera. El área de texto bajó a 74 px para no dominar la pantalla; el cuerpo del chat creció (300–420 px con scroll interno).
- **Pizarra más larga:** alto máximo `calc(100vh - 140px)` (antes 190 px), manteniendo el scroll interno verificado.
- Suite tras esta vuelta: **156 passed, 1 skipped**; capturas `verificacion/capturas/pantalla_*.png` re-tomadas (chips antes del primer mensaje: True en las 8).
