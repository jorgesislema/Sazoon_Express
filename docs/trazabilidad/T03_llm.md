# T03 - Modelo gratuito: entender el pedido y redactar (P03)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P03 de `PROMPTS.md`

## 1. Objetivo
Que el cliente escriba en lenguaje normal y el sistema arme el carrito: el modelo solo interpreta y redacta, con respaldo sin IA ante cualquier fallo.

## 2. Que se hizo
- `src/sazon/llm.py`: cliente chat-completions con la biblioteca estándar (`urllib`), configuración solo desde el entorno o `.env`, métricas reales de la respuesta (`texto`, `modelo`, `latencia_ms`, `tokens_por_seg`, `tokens_entrada`, `tokens_salida`).
- `src/sazon/interprete.py`: `interpretar_pedido` (JSON del modelo validado contra el catálogo, o respaldo sin IA), `responder_plantilla`, `atender_mensaje`, `armar_carrito`, `redactar_respuesta` con verificación del total y `redactar_plantilla` sin IA.
- `src/sazon/datos.py`: `normalizar` ahora también retira la puntuación, para que "comino?" busque igual que "comino" (lo destaparon las pruebas de P03; la suite de P01 y P02 sigue en verde).
- `src/sazon/__init__.py`: nuevas exportaciones.
- `tests/test_llm.py`: 25 pruebas con falsos y 1 real apagada (`@live`).
- `pytest.ini`: registra la marca `live`.
- `README.md`: conteo actualizado (58 pruebas) y estado P03.
- Este archivo y la fila T03 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Sin dependencias nuevas.** El cliente usa `urllib` de la biblioteca estándar y el `.env` se lee con un parser mínimo propio (líneas `CLAVE=valor`); no hizo falta `python-dotenv` ni `requests`. `requirements.txt` sigue pidiendo solo `pytest`.
2. **Métricas honestas.** Los tokens se leen de `usage` (`prompt_tokens`/`completion_tokens`, con los alias `input_tokens`/`output_tokens` de otros proveedores). Si no vienen, quedan en `None`; `tokens_por_seg` solo se calcula si hay tokens de salida y latencia mayor que cero. Nunca se inventa un número.
3. **Forma de salida de `interpretar_pedido`.** P03 pide "lista de ítems y lista de no_entendidos" y marcar `modo`; se devuelve un diccionario `{"items", "no_entendidos", "modo", "metricas"}`. Los ids que el modelo invente se descartan a `no_entendidos` sin entrar al carrito (hay prueba con `pavo_falso`).
4. **Respaldo sin IA.** Divide por comas, "y", "con" y "+"; toma el primer número (dígito o palabra: un, dos, tres...) como cantidad, descarta unidades ("lb", "funda") y busca con `buscar_producto`, primero la frase y luego palabra por palabra. Supuesto: ante "arroz" a secas gana viv_001 (grano largo), el primero por nombre. Lo no encontrado queda en `no_entendidos` con el texto del segmento.
5. **Plazo duro de 15 segundos.** `interpretar_pedido` y `redactar_respuesta_detallada` descuentan el tiempo corrido y pasan al modelo el mínimo entre su timeout (12 s por defecto) y lo que queda; con el plazo agotado ni se llama. La llamada real usa `urlopen(timeout=...)`, así el corte también ocurre en la red.
6. **Captura amplia a propósito.** Cualquier fallo del modelo (red, timeout, JSON roto, forma inválida, sin configuración) cae al respaldo o a la plantilla. El respaldo corre fuera del bloque protegido: si el respaldo fallara, el error se vería, no se escondería.
7. **Verificación de la redacción reforzada.** P03 exige que el texto contenga el TOTAL exacto del sistema. Además, todo monto con `$` del texto debe ser un monto que el programa ya calculó (total, subtotales, precios de venta sugerida o populares); si aparece un monto desconocido, el texto se rechaza y se muestra la plantilla fija. Esto también impide poner precio a "De tu cocina".
8. **Plantillas sin IA (consultas claras).** Cubren saludo, categorías, precio o costo de un producto, stock, alérgenos y "¿tienes X?" cuando X no existe (devuelve `ERR_PRODUCTO`). No cubren comparar, características ni presupuesto: esas consultas van al modelo o al respaldo y se evaluarán en P06.
9. **Alérgenos solo según el dato.** La plantilla responde con el campo `alergenos` del producto. Para el caldo (esp_009: `gluten`, `soya`) dice que registra gluten y jamás "sin gluten". Para la consulta genérica de gluten dice "en nuestros datos no registran gluten" y remite siempre a la etiqueta, sin prometer inocuidad.
10. **Ejemplos few-shot elegidos** (primer caso por tipo en `qa_dataset.json`): precio `qa_005`, mayoreo_trampa `qa_026`, no_existe `qa_042`, confirmacion `qa_038`, alergia `qa_046`. Se usan en el prompt de redacción como ejemplos de comportamiento y en el de interpretación solo el de no_existe, reducido a `{"items": [], "no_entendidos": ["tienes pavo"]}`. Los montos de los ejemplos nunca se copian: el prompt manda usar solo los datos dados y la verificación rechaza cualquier monto desconocido. Si el JSON no está, el sistema funciona sin ejemplos.
11. **Sin secretos en errores ni registros.** Los errores nombran las variables que faltan, nunca sus valores; los errores HTTP no incluyen el cuerpo de la respuesta del proveedor. Nada del texto del cliente se escribe a bitácoras (en P03 aún no hay bitácoras; eso es P06).
12. **Ortografía e iconos:** código comentado en español con tildes revisadas y cero emojis ni símbolos de icono en los `.py` (verificado por guion, igual que en T01 y T02).

## 4. Pruebas
| Prueba | Comando | Resultado (PASA / FALLA / NO VERIFICADO) |
|---|---|---|
| Suite completa con falsos (sin red) | `python -m pytest -q` | PASA (58) |
| Prueba real del modelo (`@live`) | `python -m pytest -q` (apagada) | NO VERIFICADO: se salta (`s`) salvo `LLM_LIVE=1` con aprobación y configuración; ver sección 5 |

Salida real del comando:

```
.....................................s.....................              [100%]
58 passed, 1 skipped in 1.78s
```

La `s` es `test_live_una_sola_llamada_real`, apagada a propósito. Casos cubiertos con falsos: respuesta válida con tokens, respuesta sin tokens (quedan `None`), sin configuración (no llama), timeout del proveedor, respuesta sin `choices`, JSON roto, producto inventado por el modelo, cantidades en palabra, plazo agotado sin llamar al modelo, redacción sin el total exacto (rechazada), redacción con monto inventado `$999.99` (rechazada), modelo caído, plantillas de precio/mayoreo/stock/saludo/categorías/alergia y ejemplos few-shot. Todo el humo adicional se hizo con transportes falsos: ninguna prueba salió a la red.

## 5. Que NO se hizo o quedo pendiente
- **Corrida real NO VERIFICADA.** Existe un archivo `.env` en el repo (detectado sin leer sus valores); no se leyó para esta tarea y no se hizo ninguna llamada real. Para correrla hace falta la aprobación del usuario y `LLM_LIVE=1`.
- Sin pantalla (P04), sin agente (P05) y sin bitácoras ni evaluación de los 50 casos (P06).
- La comparación de productos y las preguntas de características o presupuesto no tienen plantilla todavía.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y los de T01 y T02.
2. Corre: `python -m pytest -q` (deben pasar 58 y saltarse 1).
3. Siguiente tarea: P04 (pantalla Streamlit). Antes de P04 hay una pregunta abierta en T01 sobre mostrar el emoji de las categorías en la pizarra frente a la instrucción "sin iconos en el código".
4. La prueba real `@live` solo con aprobación del usuario: `LLM_LIVE=1 python -m pytest -q -m live`.

## 7. Riesgos
- Gasto: ninguno hasta ahora; la llamada real, cuando el usuario la apruebe, consume una sola respuesta del proveedor gratuito.
- Claves: ningún valor se imprimió en esta tarea; las pruebas usan una credencial falsa de mentira.
- Datos: `data/raw/` no se editó; `qa_dataset.json` solo se leyó.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.

## 8. Adenda: compatibilidad de nombres y una llamada real (2026-12-18)

La persona usuaria puso en `.env` una **segunda cuenta de SenseNova**, con el modelo guardado como `LLM_MODEL` (y un `LLM_MODEL_LIGHT` adicional), en vez del nombre canónico `LLM_MODEL_ID` de P03. Sin tocar ningún valor:

- `obtener_config` ahora acepta alias con prioridad canónica: `LLM_MODEL_ID` > `LLM_MODEL` > `LLM_MODEL_LIGHT` (prueba en `tests/test_llm.py::test_obtener_config_acepta_alias_del_modelo`). Un solo `LLM_API_KEY` y un solo `LLM_BASE_URL` aparecen en el archivo; el host efectivo es `token.sensenova.ai` y el modelo resuelto, `sensenova-6.8-flash`.
- Se hizo **una sola llamada real** de prueba (equivalente a la prueba `@live`, ejecutada a mano una vez, sin repetir): mensaje "Di solo la palabra: hola" → texto `hola`, modelo `sensenova-6.8-flash`, latencia 2277,243 ms, 37 tokens de entrada, 34 de salida, 14,93 tokens/seg. Ninguna clave se imprimió.
- Sigue NO VERIFICADO: interpretar un pedido completo y redactar en vivo con este proveedor (requeriría más llamadas, con aprobación). La prueba `@live` de la suite sigue apagada por defecto.
- **Interpretar y redactar en vivo (mismo día, con aprobación expresa):** dos llamadas más con la segunda cuenta.
  - Interpretar "1 lb de arroz, comino y achiote" → `modo=modelo`, ítems `viv_001`, `esp_001`, `esp_007` (el modelo eligió achiote líquido, $1.50, en vez de la pepa $0.65 del respaldo), total del programa **$2.70**, latencia **11 726 ms** (37→1086 tokens de entrada por la lista del catálogo en el prompt; 981 de salida). Queda cerca del timeout de 12 s: si el proveedor baja de velocidad, el diseño cae al respaldo sin IA, pero el margen es fino.
  - Redactar la confirmación de ese carrito → `modo=modelo` (pasó la verificación de total exacto y montos conocidos), latencia **6573 ms**, 901 tokens de entrada y 487 de salida. El texto incluyó un emoji decorativo del modelo (salida en tiempo de ejecución, no del código) y la cruzada de P02 sin cambiar números.
  - Con esto, el camino en vivo queda probado una vez de punta a punta; la prueba `@live` automática sigue apagada por defecto.
