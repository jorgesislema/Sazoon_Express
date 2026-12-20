# T06 - Telemetría y pruebas finales (P06)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P06 de `PROMPTS.md`

## 1. Objetivo
Que un juez vea que funciona y cuánto tarda: registro local de tiempos, prueba de humo de punta a punta y evaluación de los 50 casos QA con criterio explícito.

## 2. Que se hizo
- `src/sazon/telemetria.py`: registro local JSONL (`logs/telemetria.jsonl`, en `.gitignore`) con solo `hora`, `paso`, `milisegundos` y `modo`; lectura validada del registro.
- `scripts/prueba_humo.py`: 5 pedidos de ejemplo de punta a punta por el agente local con modelo falso (transporte inyectado), con tabla de tiempos.
- `scripts/evaluar_qa.py`: corre los 50 casos de `qa_dataset.json` solo con plantillas/respaldo y reporta por tipo con el criterio de P06.
- Integración del registro en la pantalla (`app.py`: paso de interpretación y pasos de confirmación) y en el agente (`agent/agent.py`: `procesar_mensaje`, también el corte por timeout).
- Marcador del contador de Merry Shipmas en `app.py` (comentario + ayudante de clave), apagado mientras `MS_INGEST_KEY` esté vacío.
- `tests/test_telemetria.py`: 8 pruebas (registro seguro, humo y criterio QA).
- Este archivo y la fila T06 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **La API no acepta texto del cliente.** `registrar_paso` solo recibe nombre de paso, milisegundos y modo; por construcción es imposible guardar el pedido o datos personales. El archivo tiene exactamente esos cuatro campos por línea y una prueba lo verifica.
2. **Dónde se escribe.** Cada punto de entrada registra lo suyo (pantalla, agente y scripts) y el núcleo no escribe por sí solo, para que las pruebas de lógica sean puras. `medir_paso` nunca rompe al llamador si el disco falla; las rutas explícitas sí reportan errores. La carpeta se puede mover con `SAZON_LOGS_DIR`.
3. **Modos del registro:** `modelo`, `respaldo` y `plantilla` (las tres salidas reales del sistema desde P03). Los pasos internos de confirmar la compra se registran como `plantilla` porque son cálculo determinista sin IA.
4. **Humo con transporte falso, no atajo.** Los casos inyectan un transporte con la forma real de respuesta del proveedor, así pasan por `llamar_modelo` (métricas incluidas) sin salir a la red. El quinto caso ejercita el JSON roto que cae al respaldo.
5. **Criterio QA aplicado tal cual P06:** (a) todo monto `$` de la respuesta está entre los precios del catálogo (unitarios y de paquete) o entre los subtotales/total que el programa calculó para ese caso; (b) la respuesta no contiene ningún fragmento de `no_debe` (comparación sin distinguir mayúsculas). Una respuesta vacía también falla.
6. **Los 50 casos pasan el criterio formal (a)/(b) respondiendo sin modelo**, pero eso no es equivalencia semántica con `respuesta_esperada`: con solo respaldo, los tipos comparar, presupuesto, características y fiesta se interpretan como pedidos y la respuesta puede no responder lo preguntado. Ejemplos reales de esta corrida: qa_027 ("qué me conviene más, comino de 50 g o de 200 g") agregó 50 cominos por interpretar "50" como cantidad; qa_050 (presupuesto $5) armó un solo ítem; qa_015 ("¿para qué sirve el achiote?") agregó carne de res. Quedan como hallazgo honesto: esas preguntas las debería atender el modelo real (no corrido) o plantillas nuevas, fuera del alcance de P06. El detalle está en la salida de exploración de esta tarea, no en el conteo.
7. **Contador de Merry Shipmas:** queda el lugar marcado con comentario y la lectura de clave (`_ms_ingest_key`, `_registrar_usuario_ms` sin uso todavía). No se llama a ningún endpoint porque P06 solo pide dejar el lugar; activarlo es de P07, cuando exista el proyecto y su clave.
8. **Sin iconos en scripts y ortografía:** cumplido igual que en las tareas anteriores (código y textos nuevos en español, sin emojis literales en los `.py`).

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa | `python -m pytest -q` | PASA (105, 1 saltada) |
| Prueba de humo P06 | `python scripts/prueba_humo.py` | PASA: 5 casos, tabla abajo |
| Evaluación QA P06 | `python scripts/evaluar_qa.py` | PASA: 50/50 por el criterio (a)/(b), todos sin modelo |

Salida real de la suite:

```
.................................................s...................... [ 73%]
..........................                                               [100%]
105 passed, 1 skipped in 1.55s
```

Salida real de `prueba_humo.py` (los tiempos varían en cada corrida):

```
Sazón Express — prueba de humo (modelo falso, sin red al proveedor)
#   Pedido                                 Modo        Tiempo ms  Total    Receta
1   1 lb de arroz, comino y achiote        modelo            2.4  $1.85    rec_001
2   ¿cuánto cuesta el comino?              plantilla         1.4  —        —
3   quiero pavo                            modelo            1.9  —        —
4   2 fundas de comino, tres huevos        respaldo          8.4  $13.20   rec_015
5   hola                                   plantilla         0.0  —        —
```

Salida real de `evaluar_qa.py`:

```
Evaluación QA — criterio P06: (a) precios del catálogo o calculados, (b) nada de no_debe
Método: solo plantillas y respaldo sin IA (sin modelo real, costo cero)
Tipo                 Pasan
saludo                2/2
categorias            2/2
precio               10/10
caracteristicas       6/6
mayoreo               5/5
mayoreo_trampa        1/1
comparar              2/2
comparar_trampa       1/1
receta                4/4
fiesta                3/3
fiesta_kit            1/1
confirmacion          2/2
confirmacion_mayoreo  2/2
no_existe             4/4
alergia               3/3
stock                 1/1
presupuesto           1/1

Total: 50/50 pasan el criterio P06 | respondidos sin modelo: 50/50 | tiempo total: 361.8 ms
Nota: pasar es cumplir (a) y (b); no garantiza igualdad semántica con respuesta_esperada.
```

Tras correr los scripts, `logs/telemetria.jsonl` quedó con líneas de ambos (humo más 50 de QA) y las pruebas de la suite también registran las suyas; el archivo crece localmente y está en `.gitignore`.

## 5. Que NO se hizo o quedo pendiente
- **Corrida con el modelo real NO VERIFICADA** (sin cambios desde T03): ni el humo ni la evaluación la tocaron; requieren aprobación expresa.
- Las respuestas semánticamente torcidas de comparar/presupuesto/características/fiesta con solo respaldo (decisión 6) quedan como mejora posterior, no como bloqueante del criterio P06.
- Contador de Merry Shipmas: solo el lugar marcado; sin envío real (P07).
- Registro y publicación del agente: siguen esperando aprobación (T05).

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y los anteriores.
2. Corre: `python -m pytest -q`, `python scripts/prueba_humo.py` y `python scripts/evaluar_qa.py`; mira `logs/telemetria.jsonl`.
3. Siguiente tarea: P07 (publicación y cierre). Antes, la persona usuaria aprueba capturas (T04), el registro del agente (T05) y cualquier corrida real del modelo.

## 7. Riesgos
- Gasto: ninguno (modelos falsos y respaldo en todo P06).
- Privacidad: el registro no guarda texto del cliente por diseño; aun así `logs/` no va a git.
- Datos: `qa_dataset.json` solo se leyó; el catálogo no se editó.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.
