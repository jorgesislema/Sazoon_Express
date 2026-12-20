# T22 - «Tiene orégano molido» responde, y confirmar dos veces no repite todo

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: conversación pegada por el usuario en el chat (empieza «solo llega hasta alli»): tras agregar pimienta, «tiene orégano molido» recibe «Escribe qué necesitas y te lo armo.» en vez de la disponibilidad; luego «tiene orégano» sí responde; tras confirmar y agregar las cuatro sugerencias, la compra se confirma de nuevo y el resumen, la receta y el cierre completos se repiten encima de los anteriores.

## 1. Objetivo
Que la disponibilidad se encuentre aunque la frase no sea exacta («orégano molido» → orégano seco) y que confirmar la misma canasta dos veces no duplique el flujo completo.

## 2. Que se hizo
- Causa de lo del orégano: la rama de disponibilidad buscaba la frase exacta («oregano molido» no coincide con «Orégano seco») y el respaldo por última palabra («molido») encontraba otros productos molidos, así que la rama se quedaba en silencio y caía al genérico.
- `src/sazon/interprete.py`: la rama `tienes/tiene/hay` busca con `candidatos_desde_texto` (por palabras sueltas y corrección, la misma tolerancia que precio y stock); «tiene orégano molido» ahora responde «Sí, tenemos Orégano seco (Funda 20 g).» sin tocar el carrito. Si no hay candidato, sigue el error fijo de siempre (pavo, mote).
- `app.py`: «Confirmar compra» guarda una foto de la canasta confirmada (`compra_confirmada_items`, también al confirmar por chat). Si se confirma otra vez sin cambios, solo agrega la burbuja «Tu compra ya está confirmada por $X. Nuestro repartidor va en camino.»; si la canasta cambió (p. ej. se agregaron sugerencias), confirma de nuevo con el total actualizado. Limpiar/A VENDER reinician la marca.
- `src/sazon/ui/logica.py`: texto `ya_confirmada` en ES/EN.
- Pruebas: «tiene orégano molido» en `test_ui_logica.py` y, en el recorrido AppTest completo, la segunda confirmación sin cambios deja una sola receta en pantalla con el aviso de ya confirmada.
- Este archivo, su fila en el índice y el conteo del README (205).

## 3. Decisiones y suposiciones
1. La segunda confirmación con la misma canasta no es un error del cliente: se responde corta con el total ya confirmado y el repartidor en camino, sin volver a entregar receta ni cierre.
2. Si entre confirmaciones la canasta cambió (sugerencias agregadas), sí se confirma de nuevo con todo el flujo y el total nuevo, como ya pasaba.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (205, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | «tiene orégano molido»; pedido + confirmar dos veces | PASA: «Sí, tenemos Orégano seco (Funda 20 g).»; la receta aparece una sola vez y la segunda confirmación es la burbuja corta de ya confirmada |

Salida real de la suite:

```
205 passed, 1 skipped
```
