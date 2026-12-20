# T16 - Botones de agregar siempre activos

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat («los botones de agregar no sirven componlos»), tras T15.

## 1. Objetivo
Que ningún botón «+ Agregar» quede bloqueado ni sin efecto.

## 2. Que se hizo
- Causa encontrada en T15: el botón de la pizarra quedaba «✓ Agregado» y **deshabilitado** tras el primer clic (y deshabilitado antes de pulsar A VENDER), así que los clics siguientes no hacían nada.
- `app.py`: el botón de la pizarra es siempre «+ Agregar» habilitado y cada clic suma una unidad (la burbuja corta y el panel «Tu canasta» muestran la suma). Se quitó el estado «✓ Agregado» deshabilitado.
- `app.py`: nuevo `_asegurar_bot_activo` — si se toca «+ Agregar» sin pulsar A VENDER, el botón funciona igual en esa misma corrida (enciende el bot, muestra la bienvenida y agrega).
- Las sugerencias del teléfono conservan su comportamiento (agregan y su fila desaparece), verificado en Chrome.
- `tests/test_ui_logica.py`: el botón permanece «+ Agregar» habilitado tras agregar y el segundo clic suma la segunda unidad (AppTest).
- Este archivo y su fila en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. Se revierte la decisión de T15 de consumir el botón en un clic: manda el pedido más reciente del usuario («no sirven») sobre la interpretación anterior de «lo vuelve a hacer».
2. Agregar antes de A VENDER enciende el bot automáticamente en vez de ignorar el clic.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Lógica de UI y pantalla AppTest | `python -m pytest tests/test_ui_logica.py -q` | PASA (59) |
| Suite completa | `python -m pytest -q` | PASA (186, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | clic en «+ Agregar» sin A VENDER; segundo clic; clic en sugerencia del teléfono | PASA: 1er clic agrega comino $0.60 y despierta el bot; 2º clic suma la 2ª unidad ($1.20, botón siempre «+ Agregar» habilitado); la sugerencia agrega arroz y su fila sale de la tarjeta |

Salida real de la suite:

```
186 passed, 1 skipped
```
