# T11 - Velocidad: reglas primero, modelo de ayuda (P11)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora de P01-P09)
- Prompt usado: P11 de `PROMPTS.md` (actualización desde P09 leída en esta tarea; P10 no se ejecutó porque exige otra IA distinta, ver sección 6)

## 1. Objetivo
Que el 100 % de los mensajes responda en menos de 15 000 ms con y sin modelo, con mediana con modelo menor a 6 000 ms, sin cambiar totales.

## 2. Que se hizo
- `src/sazon/interprete.py`: flujo **reglas primero** en `interpretar_pedido`. `_analizar_reglas` separa por segmentos y clasifica cada uno: `alta` (un producto claro), `similar` (parecidos que resuelve la regla del más barato con aviso, Cambio 6) o `dudoso` (ninguno claro). Solo los dudosos van al modelo, en una única llamada con hasta 8 candidatos por segmento y validación contra esa lista.
- `src/sazon/llm.py`: `ConfigLLM` con `model_parse`/`model_light`/`redact_with_model`; `llamar_modelo` acepta `modelo`, `max_tokens` y `reasoning_effort`; timeout por defecto 6 s y plazo total por mensaje 12 s.
- Redacción por plantilla por defecto (Cambio 4): con `LLM_REDACT_WITH_MODEL=true` el modelo solo escribe la frase de apertura (máx. 25 palabras, `max_tokens=60`) y se descarta si trae `$`, dígitos, emoji, más de 25 palabras o un producto fuera del carrito (con catálogo pasado).
- `src/sazon/telemetria.py`: modos `reglas` sumado a los válidos y campos opcionales `ms_modelo`, `tokens_entrada`, `tokens_salida`.
- `src/sazon/ui/logica.py`: avisos de similares en la respuesta, aclaración `MSG_NO_ENTIENDO_CANTIDAD` cuando el modelo falla a mitad, y `contar_modos` para el panel.
- `app.py` y `agent/agent.py`: registran telemetría extendida; el panel muestra los mensajes por modo desde el registro local; el agente acota su presupuesto interno a 12 s.
- `agent/manejador.py`: plazo por defecto de 12 s y avisos de similares en su respuesta.
- `.env.example`: `LLM_TIMEOUT_SECONDS=6`, `LLM_MODEL_PARSE=` (vacío) y `LLM_REDACT_WITH_MODEL=false`. Ojo: el `.env` real de la tienda aún dice 12 hasta que se cambie ahí.
- `tests/test_velocidad.py`: 14 pruebas obligatorias de P11, todas con modelo falso.

## 3. Decisiones y suposiciones
1. **Confianza por segmento.** `alta`: la búsqueda devuelve un candidato sin parecidos. `similar`: el primer candidato y otros comparten un token de nombre de 4+ letras (achiote, comino, arroz...); lo resuelve el programa eligiendo el de menor `precio_unitario` y mostrando el aviso con el siguiente más barato. `dudoso`: ningún candidato. Con todo `alta/similar` no se llama al modelo (`modo="reglas"`); con algún dudoso hay una sola llamada (`modo="modelo"`) y si falla manda lo de reglas (`modo="respaldo"`).
2. **El modelo solo decide entre los candidatos enviados.** El prompt nuevo lleva solo los segmentos dudosos con hasta 8 candidatos (`id`, `nombre`, `presentacion`; sin precios ni descripciones) y la forma exacta del JSON. La validación descarta cualquier id fuera de esa lista aunque exista en el catálogo. Estimación de tokens en pruebas: caracteres/4 del prompt completo < 350 en el caso dudoso probado.
3. **Razonamiento: apagarlo por completo NO ENCONTRADO para este modelo.** La documentación oficial de SenseNova consultada (platform.sensenova.cn, modelo `sensenova-6.8-flash`) indica que el modo de pensamiento viene activado y **no se puede cerrar** (`thinking.type` solo admite `enabled`), pero sí se puede bajar su intensidad con `reasoning_effort`, cuyo mínimo documentado para este modelo es `minimal`. Se envía `reasoning_effort="minimal"` solo en las llamadas de interpretar y de la frase de apertura; no se inventó ningún otro ajuste.
4. **Una llamada por mensaje en el chat.** Interpretar es la única llamada posible del flujo de chat (la respuesta se arma con plantillas/avisos). La frase de apertura de `redactar_respuesta` es una API separada y también hace como máximo una llamada; en el flujo de pantalla/agente no se usa.
5. **Timeouts:** llamada al modelo acotada por `LLM_TIMEOUT_SECONDS` (defecto nuevo 6 en código y en `.env.example`; el `.env` real aún tiene 12 hasta cambiarlo ahí) y presupuesto total del mensaje de 12 s en `interpretar_pedido`, `redactar_respuesta_detallada` y el manejador del agente. El guardián externo de Fetch.ai sigue en 15 s como segunda barrera.
6. **Redactar por defecto sin modelo** (Cambio 4): `redactar_respuesta_detallada` devuelve la plantilla sin llamar salvo `LLM_REDACT_WITH_MODEL=true`; la frase se descarta si trae `$`, cualquier dígito, un emoji, más de 25 palabras o el nombre completo de un producto fuera del carrito (esto último solo cuando se pasa el catálogo; sin catálogo esa subcomprobación se omite y queda anotado).
7. **Conteo de modos del panel:** `contar_modos` solo suma los pasos `interpretar_pedido`/`procesar_mensaje` del registro (las corridas de scripts y pruebas no inflan el panel) y la fila se muestra como `reglas: N · modelo: N · respaldo: N` (+ plantilla si hubo).
8. **Arreglo colateral de búsqueda:** la variante singular ("cominos" → "comino") entró en la búsqueda por palabra del respaldo, destapada por las pruebas al pasar a reglas primero (antes el modelo tapaba el hueco).

## 4. Tabla antes / después

| | Antes (real, T03 adenda) | Después (simulado, modelo falso) |
|---|---|---|
| Interpretar "1 lb de arroz, comino y achiote" | 11 726 ms, 1086 tokens de entrada, achiote líquido elegido por el modelo, total $2.70 | `modo=reglas`, 0 llamadas, total **$1.85**, aviso del achiote líquido ($1.50) |
| Redactar la confirmación | 6 573 ms con el modelo redactando todo | Plantilla sin llamar por defecto; con activación, solo la frase de apertura (`max_tokens=60`) |
| Suma por mensaje con modelo | 11 726 + 6 573 = **18 299 ms** (sobre el tope de 15 s) | En el camino de reglas: milisegundos de un dígito en el humo (simulado); en dudosos, una llamada acotada a 6 s como máximo |
| Timeout simulado de 7 s | — | Se cancela a los 6 s, `modo=respaldo`, respuesta < 12 s |

Los números de la columna "después" son **simulados** (modelo falso) y no son mediciones reales de velocidad del proveedor.

## 5. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Línea base antes de P11 | `python -m pytest -q` | PASA (137, 1 saltada) |
| Obligatorias P11 | `python -m pytest tests/test_velocidad.py -q` | PASA (14) |
| Suite completa | `python -m pytest -q` | PASA (151, 1 saltada) |
| Humo actualizado | `python scripts/prueba_humo.py` | PASA (tabla abajo) |
| QA sin modelo | `python scripts/evaluar_qa.py` | PASA (50/50 criterio formal, 50/50 sin modelo) |
| Medición real con modelo liviano | guion de medición (§7) | PASA con hallazgo: demo 0 llamadas (reglas); dudoso 5/5 con `max_tokens=400` tras fallar 3/5 con 150 |

Salida real de la línea base y del cierre:

```
137 passed, 1 skipped in 1.92s
151 passed, 1 skipped in 2.54s
```

Salida real del humo (tiempos simulados, varían por corrida):

```
Sazón Express — prueba de humo (modelo falso, sin red al proveedor)
#   Pedido                                 Modo        Tiempo ms  Total    Receta
1   1 lb de arroz, comino y achiote        reglas            5.2  $1.85    rec_001
2   ¿cuánto cuesta el comino?              plantilla         1.5  —        —
3   quiero pavo                            modelo            3.9  —        —
4   2 fundas de comino, tres huevos        reglas            3.0  $13.20   rec_015
5   hola                                   plantilla         0.0  —        —
```

Conteo de modos en esta corrida de humo: reglas 2, plantilla 2, modelo 1 (el caso `quiero pavo`, que sí fue a dudoso con el falso). En la evaluación QA: sin modelo 50/50.

## 6. Que NO se hizo o quedo pendiente
- **Medición real ejecutada tras aprobación** (la persona usuaria aprobó correr las llamadas necesarias; sección 7). Queda sin medir: un dudoso "de verdad" del habla real —el ejemplo de la spec, "quiero algo para el arroz amarillo", lo resuelven las reglas sin modelo, así que el lote dudoso usó `comino y zzzqqq` (un segmento claro + uno imposible)— y la redacción en vivo con el liviano (la frase de apertura no se midió en esta tarea).
- **P10 no se ejecutó:** exige una IA que no haya construido P01-P09 ni hecho P08; esta IA hizo ambas cosas, así que queda para otra IA o exención declarada por el usuario.
- El `.env` real aún trae `LLM_TIMEOUT_SECONDS=12`: para aplicar el tope de 6 s hay que cambiarlo ahí (el ejemplo ya trae 6 y el defecto de código también es 6 si la variable falta).
- Hallazgo de seguridad tangencial: se vació un valor con forma de clave que había en `.env.example` (bloque `SPARK_*`) antes de que entrara a git; verificado que ningún commit lo contenía. Si esa clave alguna vez se compartió fuera del archivo, conviene rotarla.

## 7. Como seguir (para la siguiente persona)
1. Lee este archivo, la adenda de T03 y T09.
2. Corre: `python -m pytest -q` y `python scripts/prueba_humo.py`.
3. Con aprobación escrita ("approved"), correr la medición real de P11 (máx. 10 llamadas) y anotar mínimo/mediana/máximo por modelo; si el liviano falla 2 de 5, recomendar quedarse con reglas.
4. P10 queda para una IA distinta, con capturas antes de aprobar.

## 8. Riesgos
- Gasto: ninguno en dinero (proveedor gratuito); la medición real de la sección 9 hizo 10 llamadas al modelo liviano con aprobación de la persona usuaria.
- Latencia real: el camino de reglas es instantáneo, pero los dudosos dependen del proveedor; con `reasoning_effort=minimal` el modelo igual piensa (no se puede apagar en este modelo).
- Claves: ninguna escrita; el valor retirado del ejemplo no se reproduce aquí.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## 9. Medición real con el modelo liviano (aprobada por el usuario)

Configuración efectiva al medir: timeout por llamada **6 s** (recién corregido en el `.env` real, que traía 12), modelo de parseo `sensenova-6.8-flash-lite` (vía `LLM_MODEL_LIGHT`, sin `LLM_MODEL_PARSE`). Total de llamadas al modelo en la medición: **10** (5 + 5 del lote dudoso; el lote demo no llamó a ningún modelo).

**Lote A — demo "1 lb de arroz, comino y achiote" x5 (reglas primero):** 0 llamadas en las 5 corridas; tiempos de pared 3,9 / 4,4 / 3,9 / 3,9 / 3,9 ms (mín 3,9 · mediana 3,9 · máx 5,2 ms), ítems `viv_001, esp_001, esp_006` estables. Contra los 11 726 ms reales de antes interpretando lo mismo con el catálogo completo: el camino común ya no pasa por el modelo.

**Lote B — dudoso "comino y zzzqqq" x5 con `max_tokens=150` (como pedía la primera versión de P11):** solo **2/5** terminaron en `modo=modelo`; las otras 3 cayeron a `respaldo` en ~2,7 s. Ambas respuestas válidas salieron con `tokens_salida=150` exactos: el tope lo cortaba el razonamiento (la documentación oficial advierte que el thinking comparte la cuota de `max_tokens`), dejando el JSON truncado.

**Lote B2 — mismo dudoso x5 con `max_tokens=400` (desviación justificada arriba):** **5/5 `modo=modelo`** (latencia del modelo: mín 2417,8 · mediana 2576,5 · máx 4100,1 ms; tokens de entrada **256** en las 5, bajo la meta de 350; salida 101 tokens en 4 corridas y 284 en una). El ítem `zzzqqq` quedó en `no_entendidos` y el comino de reglas se conservó en las 10 corridas dudosas.

Lectura honesta: con el tope corregido, el liviano entiende el dudoso y responde muy por debajo de los 6 s (mediana 2,6 s < meta de 6 000 ms); sin esa corrección fallaba 3 de 5 por truncado, no por incomprensión. Queda probado también que el timeout de 6 s no se alcanzó en ninguna llamada (máx. 4100 ms).

Suite tras subir el tope a 400 y ajustar la prueba del prompt: `151 passed, 1 skipped`.
