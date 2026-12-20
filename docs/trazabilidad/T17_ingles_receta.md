# T17 - Respuesta completa en inglés (receta traducida en los datos)

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pregunta del usuario en el chat («cuando se escoge en inglés la respuesta sigue en español, es decir la receta; ¿se puede mejorar eso o pedir al agente de IA que si se pide inglés traduzca la respuesta al inglés?»).

## 1. Objetivo
Con el interruptor en English, todo lo que responde el bot sale en inglés, incluida la receta — sin pedirle la traducción a un modelo en vivo.

## 2. Que se hizo
- Diagnóstico previo (salida real en inglés): los títulos y frases fijas ya salían en inglés, pero el nombre, los pasos y los «De tu cocina» de la receta salían en español (venían tal cual de `recetas.json`), el error «No encontré ese producto…» quedaba en español, y preguntas como «how much is cumin?», «I have $5 budget» o «I am allergic to gluten» no encontraban su plantilla en inglés.
- `data/raw/recetas.json`: las 16 recetas traen ahora `nombre_en`, `pasos_en` y `extras_en` (traducción conservando cantidades, tiempos y temperaturas: una prueba exige la misma secuencia de dígitos que el español).
- `src/sazon/flujo.py`: con `idioma="en"`, `confirmar_compra` presenta la receta y la cruzada con sus campos `*_en`; en español no cambia nada. Como la pantalla y el agente arman su texto desde `confirmar_compra`, ambos quedan en inglés sin código extra.
- `src/sazon/datos.py`: `mensaje_error_localizado` traduce los mensajes fijos de error P01 (producto, cantidad, stock con su número) según el idioma.
- `src/sazon/ui/logica.py`: los errores de P01 y el «no encontré» se localizan en la respuesta de la pantalla.
- `src/sazon/interprete.py`: alergias y presupuesto con `$` se clasifican como pregunta también sin signo de pregunta («I am allergic to gluten», «I have $5 budget»); la plantilla de precio reconoce «how much»/«price»/«cost», y las de precio y stock traducen la palabra buscada del inglés al catálogo (cumin→comino…); la receta recomendada usa `nombre_en` en inglés.
- `agent/manejador.py`: `detectar_idioma` reconoce el saludo corto en inglés («hello») y los errores se localizan; el agente responde la receta traducida cuando el cliente escribe en inglés o se le pasa `idioma="en"`.
- Pruebas nuevas en `test_flujo.py` (traducción completa y dígitos intactos; receta ES intacta), `test_ui_logica.py` (preguntas, alergia, presupuesto, stock y error en inglés; burbujas con receta traducida) y `test_agente.py` (saludo y pedido en inglés con receta traducida).
- Este archivo, su fila en el índice y el conteo del README (192).

## 3. Decisiones y suposiciones
1. **Sin IA en vivo para traducir:** un modelo podría cambiar una cantidad o una temperatura al redactar, y en modo demo no hay modelo. La traducción vive en los datos, es determinista y está probada dígito a dígito.
2. **Los nombres de producto siguen como en el catálogo** («Comino molido», «Arroz blanco»): son nombres propios del dato; lo traducido es todo el texto que el bot redacta (flujos, receta, errores y respuestas fijas). Las descripciones de producto del catálogo siguen en español (dato de referencia), como la receta lo estaba antes de T17.
3. El agente en inglés depende de su detección de idioma (≥2 palabras típicas o saludo corto) o del parámetro `idioma` explícito; la pantalla usa su interruptor.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Flujo, lógica de UI, agente e intención | `python -m pytest tests/test_flujo.py tests/test_ui_logica.py tests/test_agente.py tests/test_intencion.py -q` | PASA (123) |
| Suite completa | `python -m pytest -q` | PASA (192, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | interruptor English → START SELLING → agregar → «that's all» → «yes, I confirm» | PASA: «Your free recipe» con pasos en inglés, «From your kitchen» traducido, «I wish you happy holidays!»; sin pasos en español en el chat |

Salida real de la suite:

```
192 passed, 1 skipped
```
