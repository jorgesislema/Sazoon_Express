# T14 - Botón A VENDER, canasta visible y flujo de cuenta (pedido del usuario)

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat (mover el aviso de precios de referencia de la pizarra y poner en su sitio el botón A VENDER que despierta al bot; ver lo que suma al dar «+ Agregar»; «eso es todo / cuánto es / la cuenta» repite lista, da el precio, pide confirmación y entrega la receta con felices fiestas; teléfono continuo sin cortes; quitar botones de ejemplo y de WhatsApp; «Limpiar carro» con icono de carrito; pizarra del mismo tamaño que el teléfono).

## 1. Objetivo
La venta arranca con un botón, la canasta se ve sumar en pantalla y el cierre de compra es conversado (cuenta → confirmación → receta), con teléfono y pizarra continuos y del mismo tamaño.

## 2. Que se hizo
- `src/sazon/interprete.py`: bienvenida nueva («¡Hola! Soy Sazón Express, tu asistente y tendero… te armo tu canasta de compras, ¡solo por temporada! Por tu compra obtienes tu receta.», con su versión en inglés).
- `src/sazon/ui/logica.py`: textos nuevos (`a_vender`, `a_vender_activo`, `canasta_titulo`, `felices_fiestas`, `confirmas_pedido`…) y fuera `ejemplo`/`ejemplo2`/`whatsapp_enviar`; `estado_inicial_conversacion(..., vendedor_activo=False)` nace sin bienvenida (el bot no trabaja hasta A VENDER) y `empezar_venta` la despierta; `es_solicitud_cuenta` («eso es todo», «cuánto es» completo o con «el total», «la cuenta», «that's all»…) y `es_confirmacion`/`es_negacion` con estado `esperando_confirmacion` en `ResultadoMensaje` (nuevos campos `burbujas` y `datos_confirmacion`); `texto_canasta`/`mensaje_cuenta`/`mensaje_agregado_al_carrito` desde `resumen`; la burbuja final de `burbujas_confirmacion` es «¡Te deseo felices fiestas!». La función `url_whatsapp_pedido` se conserva (el botón ya no se pinta).
- `app.py`: el aviso de precios baja al pie (fuera de la pizarra) y en su sitio queda el botón A VENDER centrado; columnas [1, 1]; teléfono como columna-marco único (cabecera + historial + canasta + formulario + fila Limpiar/Confirmar dentro del mismo borde, sin huecos ni cortes); panel «Tu canasta» siempre visible tras empezar; «+ Agregar» de pizarra y de sugerencias deja burbuja con la canasta que suma; chips de ejemplo y botón de WhatsApp eliminados; «🛒 Limpiar carro» limpia canasta y conversación y vuelve a esperar A VENDER; el historial baja solo hasta el último mensaje (`st.iframe` con script único por nº de mensajes, porque el contenido idéntico no se reejecuta); listo.
- `src/sazon/ui/estilos.py`: `ALTO_PANEL = 660` compartido por teléfono y pizarra (columnas iguales: medido 528×660 en captura 1280 px); piezas del teléfono sin borde propio (el marco lo pone la columna); `.sa-canasta` con alto máximo y scroll propio; el envoltorio del chat ya no hereda el fondo crema de la tarjeta de sugerencias; fuera CSS de chips y de WhatsApp.
- `tests/test_ui_logica.py`: actualizadas las pruebas de layout/estado/CSS y agregadas las del flujo completo (detección de frases de cuenta sin robar preguntas de precio, cuenta con lista y total, confirmación solo tras la cuenta, receta + felices fiestas, canasta que suma) y una de pantalla con `AppTest` (A VENDER → agregar ×3 → «eso es todo» → «sí, confirmo» → receta).
- Este archivo y la fila T14 en `docs/trazabilidad/README.md`; README con el conteo nuevo (186).

## 3. Decisiones y suposiciones
1. **El bot nace apagado:** sin pulsar A VENDER no hay bienvenida, la entrada está deshabilitada y «+ Agregar» no suma. «Limpiar carro» vuelve a ese estado (se pulsa A VENDER para otra venta), igual que el «Vaciar carrito» de T13 reiniciaba la conversación.
2. **Confirmación con estado:** un «sí» suelto a mitad de compra no dispara la receta; solo tras pedir la cuenta (`esperando_confirmacion`). El botón «Confirmar compra» sigue siendo el atajo directo a la receta.
3. **«Cuánto es» acotado:** como frase completa o con «el total», para no robar «¿cuánto cuesta el comino?» (probado).
4. **Mismo tamaño = mismo alto y columnas iguales** (660 px y [1, 1]); el alto del historial se reparte en `app.py` (cabecera + canasta + formulario + botones) para que nada se corte, verificado midiendo el DOM en Chrome.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Lógica de UI y pantalla AppTest | `python -m pytest tests/test_ui_logica.py -q` | PASA (59) |
| Suite completa | `python -m pytest -q` | PASA (186, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | flujo A VENDER → «+ Agregar» → «eso es todo» → «sí, confirmo» | PASA: teléfono y pizarra 528×660, aviso fuera de la pizarra, «Limpiar carro» dentro del teléfono, canasta sumando en burbuja y panel, cuenta con total, receta y «¡Te deseo felices fiestas!» visibles al bajar sola la conversación; capturas temporales fuera del repo |

Salida real de la suite:

```
186 passed, 1 skipped
```
