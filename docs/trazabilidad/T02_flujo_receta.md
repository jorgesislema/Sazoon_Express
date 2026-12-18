# T02 - Receta y flujo de compra (P02)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P02 de `PROMPTS.md`

## 1. Objetivo
Armar la respuesta final de compra con la receta de regalo, "De tu cocina" sin precio, venta sugerida y sugerencia cruzada, sin IA y sin pantalla.

## 2. Que se hizo
- `src/sazon/recetas.py`: `elegir_receta`, `ingredientes_faltantes`, `sugerencia_cruzada` con el desempate fijo de P02.
- `src/sazon/flujo.py`: `confirmar_compra`, mensajes fijos `MSG_SIN_RECETA` y `MSG_CARRITO_VACIO` en español e inglés, títulos por idioma y telemetría por paso.
- `src/sazon/__init__.py`: nuevas exportaciones.
- `tests/test_flujo.py`: 12 pruebas del flujo.
- `README.md`: actualizado (estado P01+P02, 33 pruebas, estructura nueva).
- Este archivo y la fila T02 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Forma de `elegir_receta`:** P02 pide "receta elegida o None, con el puntaje", sin fijar el tipo. Se devuelve un diccionario `{"receta": ..., "puntaje": int, "proporcion": float}`; con puntaje 0, `receta` es `None`. El registro devuelto es el del catálogo y no debe modificarse.
2. **Sugerencia cruzada:** se toma la primera receta de `combina_con` que exista. P02 pide "UNA", sin criterio de elección; el orden del JSON se asume criterio editorial de la tienda. Para rec_001 eso da rec_002.
3. **Productos populares cuando no hay receta:** P02 no define "populares". Criterio fijo aplicado: especias ordenadas por cuántas recetas las referencian (campo `recetas`), de mayor a menor, empate por id. Con los datos actuales salen esp_004 (ajo en polvo, 10 recetas) y esp_001 (comino molido, 8 recetas). Van en la clave extra `sugerencias_populares`.
4. **Claves extra en `confirmar_compra`:** además de las ocho claves fijadas por P02, el resultado trae `mensaje` (texto fijo en carrito vacío o sin receta; si no, `None`), `titulos` del idioma y `sugerencias_populares`. Se documenta en el código para P03 y P04.
5. **Telemetría:** `telemetria_paso` es una lista de `{"nombre", "milisegundos"}` medida con `time.perf_counter()` por paso (`resumen`, `elegir_receta`, `ingredientes_faltantes`, `sugerencia_cruzada`). Sin texto del cliente.
6. **Ids reales de la prueba principal:** viv_001 (arroz), esp_006 (achiote en pepa, el ingrediente de rec_001; no esp_007) y esp_001 (comino). Suman 3 de 5 ingredientes de rec_001 y ninguna otra receta los supera. Para el caso sin receta se usa esp_014 (cúrcuma), que no es ingrediente de ninguna receta del catálogo.
7. **Recorte de pasos a 5:** ninguna receta real supera los 5 pasos, así que el recorte se prueba con un catálogo sintético de 7 pasos dentro de las pruebas.
8. **Ortografía e iconos:** igual que en T01, código comentado en español con tildes revisadas y sin emojis ni iconos en los archivos `.py` (verificado por guion).

## 4. Pruebas
| Prueba | Comando | Resultado (PASA / FALLA / NO VERIFICADO) |
|---|---|---|
| Suite completa (P01 + P02) | `python -m pytest -q` | PASA |
| Ejemplo de humo del flujo | guion con viv_001 + esp_006 + esp_001 | PASA (ver abajo) |

Salida real de la suite:

```
.................................                                        [100%]
33 passed in 1.71s
```

Salida real del ejemplo de humo:

```
total $1.85 | receta rec_001 | cruzada rec_002
faltantes [('viv_005', '$1.85'), ('esp_009', '$0.15')]
de_tu_cocina ['sal', '4 tazas de agua', 'cebolla larga (opcional)']
telemetria [{'nombre': 'resumen', 'milisegundos': 0.035}, {'nombre': 'elegir_receta', 'milisegundos': 0.04}, {'nombre': 'ingredientes_faltantes', 'milisegundos': 0.005}, {'nombre': 'sugerencia_cruzada', 'milisegundos': 0.002}]
```

## 5. Que NO se hizo o quedo pendiente
- Sin redacción con modelo ni plantilla (P03): `confirmar_compra` devuelve datos, no texto amable.
- Sin pantalla (P04) y sin agente (P05).
- El texto en inglés de los pasos de receta no se traduce: si una receta no trae nombre en inglés, se muestra el de español, como manda P02.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y `T01_nucleo_datos.md`.
2. Corre: `python -m pytest -q`
3. Siguiente tarea: P03 (modelo gratuito con respaldo sin IA). La llamada real al proveedor necesita clave en `.env` y aprobación del usuario; las pruebas de P03 se hacen con modelo falso.

## 7. Riesgos
- Gasto: ninguno (sin llamadas de red ni cuentas).
- Claves: ninguna escrita en código ni en bitácoras.
- Datos: los JSON de `data/raw/` no se editaron.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.
