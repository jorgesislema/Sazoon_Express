# T21 - Cierre tras confirmar: total, repartidor, gracias, felices fiestas, regresa y receta

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat («después que el cliente lo confirma, da el valor total, te dice que nuestro repartidor va en camino, da el agradecimiento, desea felices fiestas, dice regresa cuando quieras y no olvides tu receta»).

## 1. Objetivo
Que al confirmar la compra el bot cierre en ese orden: valor total, repartidor en camino, agradecimiento, felices fiestas, «regresa cuando quieras» y el recordatorio de la receta.

## 2. Que se hizo
- `src/sazon/flujo.py`: nuevo `burbujas_cierre_venta(datos, idioma)` con los textos fijos del cierre en ES/EN (`CIERRE_VENTA`): repartidor en camino, gracias, felices fiestas, regresa cuando quieras y «No olvides tu receta: {nombre}.» (solo si el flujo entregó receta, con su nombre ya localizado). Exportado en `sazon/__init__.py`.
- `src/sazon/ui/logica.py`: `burbujas_confirmacion` anexa el cierre completo tras la receta (el total ya va en la burbuja de resumen que abre la confirmación) y, en compras sin receta, el cierre sin recordatorio. Con el carrito vacío no hay cierre.
- `src/sazon/interprete.py`: `redactar_plantilla` anexa el mismo cierre cuando hay compra (líneas de resumen), para que el agente responda igual que la pantalla; el carrito vacío conserva su texto exacto actual.
- Pruebas: orden exacto del cierre ES/EN y sin-receta en `test_flujo.py`/`test_ui_logica.py` (las aserciones de «última burbuja» pasan al recordatorio de la receta).
- Este archivo, su fila en el índice y el conteo del README (204).

## 3. Decisiones y suposiciones
1. El valor total se da en la burbuja de resumen que abre la respuesta a la confirmación (ya existía) y el panel «Tu canasta» lo sigue mostrando; el cierre no repite montos.
2. Sin receta (compra confirmada sin receta exacta) el cierre va sin la frase de la receta; con el carrito vacío no hay cierre alguno.
3. Los textos viven en `flujo.py` (no en la UI) para que pantalla y agente compartan la misma despedida byte a byte.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (204, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | pedido → «eso es todo» → «sí, confirmo» | PASA: orden en el DOM Total → repartidor → gracias → felices fiestas → regresa → no olvides tu receta, con las burbujas del cierre visibles al bajar sola la conversación |

Salida real de la suite:

```
204 passed, 1 skipped
```
