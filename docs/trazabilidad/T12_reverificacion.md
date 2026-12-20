# T12 - Re-verificación tras correcciones (corrida pedida por el usuario)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 — la misma que construyó P01-P09/P11 y verificó en P08
- Prompt usado: pedido directo del usuario ("corre las pruebas con el verificador para ver si el chat funciona… si cumplen con el qa data set"), ejecutando de nuevo el guion de P08 tras P09+P11. **No es la P10**: aquella exige otra IA distinta y sigue pendiente (ver sección 5).

## 1. Objetivo
Repetir las pruebas del verificador sobre el chat ya corregido y comprobar los 50 casos QA por las dos entradas (pantalla y agente), sin arreglar nada.

## 2. Que se hizo
- `verificacion/verificar.py`: re-corredo completo (secciones 1-6 y 9) sobre el código actual; salida fresca en esta tarea.
- Pasada adicional por el agente: los 50 QA por `agent.manejador.procesar_mensaje` (plazo 0) contra el mismo criterio formal, con recálculo propio de precios.
- `verificacion/capturas.py`: ajustado para registrar la presencia de los chips **antes** del primer mensaje; re-corridas las 8 capturas en `verificacion/capturas/` (sobrescriben las de P08) y revisadas visualmente las clave (escritorio ES/EN y celular claro ES/EN).
- `verificacion/informe_3.md`: informe nuevo con tabla de 9 secciones, tabla QA por tipo (pantalla y agente), comparación contra el informe P08 y lista de observaciones abiertas.
- Este archivo y la fila T12 en `docs/trazabilidad/README.md`.
- No se tocó `src/`, `app.py`, `agent/` ni `data/` (solo `verificacion/` y esta trazabilidad).

## 3. Decisiones y suposiciones
1. **Misma IA = riesgo declarado, no independencia.** Esta corrida no cumple la premisa de P10 (otra IA que no haya construido ni verificado antes). Se documenta como re-verificación del constructor, y la P10 independiente sigue pendiente para otra IA o exención expresa.
2. **Cero llamadas reales nuevas:** el criterio QA se corrió sin modelo (plazo 0) por ambas entradas; los tiempos reales con el liviano son los ya medidos en T11. Nada de gasto en esta tarea.
3. **La sección 5 se juzga contra lo esperado, no solo contra "no romperse":** con el clasificador de P09, negativa/manipulación/descuento dan su mensaje fijo sin agregar; por eso ahora pasa donde antes fallaba.
4. **La sección 7 se juzga con chips+aviso:** chips presentes antes del primer mensaje en las 8 capturas (DOM) y aviso visible arriba en el primer pantallazo; el panel sigue plegado y solo se verificó su presencia en DOM, no abierto en captura.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Arnés completo (S1-S6, S9) | `python verificacion/verificar.py` | S1 PASA, S2 PASA, S3 PASA formal, S4 PASA, S5 PASA, S6 PASA, S9 PASA |
| QA por el agente (50) | `procesar_mensaje` con plazo 0 por caso | PASA formal 50/50 (plantilla 41, reglas 6, respaldo 3) |
| Capturas 8 combos | `python verificacion/capturas.py` | PASA: chips antes True en las 8, aviso y panel presentes en DOM, layout correcto |
| Agente ASI:One en vivo | — | NO VERIFICADO: agente sin registrar |
| Suite `pytest` | (no re-corrida aquí) | Sin cambios de código esta tarea; la última corrida fue 151 passed en T11 |

Salidas reales clave (completas en `verificacion/informe_3.md`):

```
S3 conteo: sin_modelo=50 con_modelo=0 fallas=0
S6 sin modelo (20): min=0.02 mediana=2.55 max=19.8 <15s=True
VEREDICTOS: {'s1_catalogo': 'PASA', 's2_precios': 'PASA', 's3_qa': 'PASA', 's4_flujo': 'PASA', 's5_dificiles': 'PASA', 's6_tiempos': 'PASA', 's9_seguridad': 'PASA'}
AGENTE QA total: 50 /50 | modos: {'respaldo': 3, 'plantilla': 41, 'reglas': 6}
```

Nota de método: una primera evaluación del agente dio 42/50 por un defecto del chequeo (la regex tomaba "Nombre (Presentación)" como nombre inventado, con falsos positivos además por paréntesis anidados); corregido el chequeo a prefijo de nombre real, el resultado es 50/50. Queda anotado para no esconder el tropiezo del verificador.

## 5. Que NO se hizo o quedo pendiente
- **P10 independiente pendiente:** otra IA debe repetir P08 desde cero (sin leer el informe hasta el final) y entregar `informe_2.md` + `T10_verificacion_2.md`. Esta corrida no la sustituye.
- Agente ASI:One: NO VERIFICADO: agente sin registrar.
- Modelo real en los 50 QA: no corrido (solo las mediciones contadas de T03/T11).
- Observaciones abiertas (sin falla de criterio): bienvenida que no se retraduce al cambiar de idioma, avisos de similares verbosos en pedidos de tres similares, y preguntas fuera de plantilla que reciben `MSG_PEDIR_ALGO`.

## 6. Como seguir (para la siguiente persona)
1. Lee `verificacion/informe_3.md` y este archivo.
2. Corre: `python verificacion/verificar.py` y `python verificacion/capturas.py`.
3. Veredicto de esta corrida: **LISTO CON RIESGOS** (misma IA verificadora; agente sin registrar; modelo real solo en corridas contadas).
4. La persona usuaria abre las capturas nuevas y el informe antes de aprobar; la P10 independiente sigue siendo el paso de verificación que falta.

## 7. Riesgos
- Independencia: la misma IA que construyó verificó otra vez; declarado en el informe y aquí.
- Gasto: ninguno (sin llamadas reales en esta corrida; el servidor local de capturas corrió en modo demo).
- Claves: ninguna impresa; la búsqueda de seguridad compara valores sin mostrarlos.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## Adenda: corrida con el modelo habilitado (pedida por el usuario tras T12)

El usuario preguntó por qué las pruebas corrían sin modelo si ya había dado la cuenta y aprobaciones. La respuesta corta: las aprobaciones previas se aplicaron acotadas por tarea (1 humo + 2 interpretar/redactar en T03, 10 de medición en T11) y el arnés de P08 corre con plazo 0 por diseño. Aclarado eso, se corrieron los **50 QA por el agente con el modelo liviano habilitado** (sin plazo 0):

- Resultado formal **50/50** por tipo (mismo criterio (a)/(b)/(c), recálculo propio).
- Modos: plantilla 41, reglas 6, **modelo 3** — solo qa_001 (2964 ms, latencia 2950 ms), qa_002 (2561 ms, latencia 2540 ms) y qa_041 (3334 ms, latencia 3326 ms) llamaron al modelo, con 253-256 tokens de entrada. El resto lo resolvieron reglas/plantillas sin llamar, por el diseño de velocidad de P11.
- Tiempos por caso: mín ~0 ms, mediana 1,3 ms, máx 3334 ms (todos < 15 s).
- Sigue sin ser la P10 independiente (misma IA) y el agente sigue sin registrar.
