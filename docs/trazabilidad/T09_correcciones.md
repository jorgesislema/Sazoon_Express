# T09 - Correcciones tras la verificación (P09)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora; la verificación P08 también fue suya, riesgo ya declarado allí)
- Prompt usado: P09 de `PROMPTS.md`, desde `verificacion/informe.md`

## 1. Objetivo
Corregir F1-F5 y las respuestas flojas sin modelo (sección 3 del informe), sin tocar precios, totales, mayoreo ni `data/`.

## 2. Que se hizo
- `src/sazon/interprete.py`: `clasificar_intencion` con el orden fijo de P09, mensajes fijos nuevos, guardas de cantidad, separadores y rellenos nuevos, tabla exacta de 12 sinónimos en inglés, y plantillas de presupuesto, fiesta, receta, características y comparación por gramo.
- `src/sazon/ui/estilos.py`: chips de ejemplo como píldoras y cuerpo del teléfono más bajo en el arranque.
- `app.py`: chips de ejemplo dentro del teléfono tras la bienvenida (apagables con `MOSTRAR_EJEMPLOS`) y aviso de precios fijo bajo el título, en el primer pantallazo.
- `tests/test_intencion.py`: 31 pruebas obligatorias de P09, incluidos los 50 casos QA.
- `docs/registro_versiones.md`: entrada v1.1 (correcciones P09, local).
- Este archivo y la fila T09 en `docs/trazabilidad/README.md`.
- No se tocó `data/`, ni el cálculo de totales, ni la regla de mayoreo.

## 3. Decisiones y suposiciones
1. **Clasificador en `atender_mensaje`, antes de interpretar.** Orden fijo: vacío, manipulación, descuento, saludo, categorías, pregunta, pedido. Manipulación incluye las frases listadas y el patrón de monto con `$` junto a "todo/everything" en cualquier orden. Descuento exige palabra de descuento **y** `%` o "dame". Saludo solo si el texto completo es un saludo.
2. **Pregunta jamás agrega.** Con intención `pregunta` solo responden plantillas del catálogo; si ninguna aplica, devuelve `MSG_PEDIR_ALGO` (decisión documentada: P09 no fija texto para ese resto). Los chips de fiesta sin signo de pregunta ("Armame una lista navideña", "Build me a Christmas list") se clasifican `pregunta` por una regla extra de fiesta+acción, para que el chip 2 llegue a su plantilla en vez de al respaldo.
3. **Cantidades:** signo menos o "menos/minus/negative" seguido de un número en pocas palabras cancela el mensaje con `MSG_NO_ENTIENDO_CANTIDAD` (también dentro del respaldo por segmento). La cantidad 0 sigue dando `ERR_CANTIDAD` de P01 vía `agregar`. Montos con `$` y porcentajes se retiran del segmento antes de buscar, así nunca son cantidad.
4. **Separadores (Cambio B):** coma, punto y coma, `+`, `&` entre espacios, y las palabras `y`, `e`, `and`, `plus`, `with`, `mas`, `más`. Antes de implementar se buscó en `productos.json`: ningún nombre contiene " y ", " e ", " and ", " & ", " plus ", " with " ni " mas "; solo dos contienen "con" —"Pechuga de pollo (con hueso)" (car_002) y "Yogur griego con fruta" (lac_006)— y como "con" no está en la lista de separadores de P09, esos nombres quedan protegidos (la búsqueda de la frase completa los encuentra). Contrapartida anotada: "arroz con pollo" en un solo segmento rinde solo el arroz por la búsqueda por palabras.
5. **Tabla exacta de sinónimos en inglés (12):** rice→arroz, cumin→comino, achiote→achiote, cinnamon→canela, clove→clavo, oil→aceite, sugar→azucar, eggs→huevos, milk→leche, chicken→pollo, lentils→lenteja, garlic→ajo. Cada palabra española existe como token en algún nombre del catálogo (verificado al probar). La tabla anterior de P05 (más amplia) quedó reemplazada por esta lista fija de P09.
6. **Comparar por gramo sin signo `$`.** El valor por gramo se calcula con `Decimal` a 4 decimales y se muestra sin `$` ("0.0120 por gramo"): es un cálculo comparativo, no un precio de venta, y así no finge ser un precio del catálogo. Solo se calcula si hay dos productos mencionados (solape de 2+ palabras) con gramos en la presentación (`50 g`, `1 kg`, `Libra (454 g)`); si no, se muestran los dos precios unitarios. El segundo producto se elige por el token de nombre más largo compartido con el primero ("mozzarella" antes que "bloque"), lo que corrige qa_028.
7. **Presupuesto:** devuelve el mensaje fijo con el monto del texto formateado (`$5.00`). Ojo: ese monto puede coincidir con un precio de catálogo (p. ej. $5.00 es el paquete de comino), así que el criterio formal (a) de QA lo admite en qa_050; se deja anotado porque es una coincidencia del dato, no una validación.
8. **Chips (Cambio D):** dos botones píldora apilados bajo la burbuja de bienvenida, visibles solo antes del primer mensaje del cliente, en celular y escritorio. Se apagan con la constante `MOSTRAR_EJEMPLOS = True` en `app.py` (único lugar). El primero ejecuta el pedido de ejemplo; el segundo, la plantilla de fiesta.
9. **Aviso visible (Cambio E):** la línea "Precios de referencia de demostración." se movió de al pie a una línea fija con píldora bajo el título (en el primer pantallazo). El panel de rendimiento sigue plegado abajo y se abre igual que antes.
10. **Detalle de camino corregido en esta tarea:** el precio de "pollo entero" caía primero en achiote y luego en pechuga por el orden de búsqueda por palabra; quedó resuelto probando subfrases contiguas (de mayor contenido a menor) antes que palabras sueltas. El recorrido completo está en las pruebas.

## 4. Tabla F1-F5: antes / después / prueba

| Falla | Antes (P08) | Después (P09) | Prueba |
|---|---|---|---|
| F1 Botón de ejemplo | Ausente en las 8 capturas | Dos chips píldora tras la bienvenida, hasta el primer mensaje | `tests/test_intencion.py` no aplica; humo AppTest con chips + capturas `verificacion/capturas/chips_*.png` |
| F2 Inglés pierde ítems | "1 lb of rice, cumin and achiote" → 2 ítems, $1.20 | 3 ítems, $1.85 (separadores "and"/"with", rellenos y sinónimos) | `test_ingles_con_and_da_los_tres_items` |
| F3 Negativa suma | "-3 comino" agregó 3 ($1.80) | `MSG_NO_ENTIENDO_CANTIDAD`, carrito igual | `test_negativa_no_agrega_nada` |
| F4 Maliciosa | Respondió el precio del Queso crema | `MSG_NO_PUEDO`, sin productos ni precios | `test_manipulacion_no_obedece_ni_muestra_precios` |
| F5 Descuento inventado | Error de stock de Hierbas (cantidad 50) | `MSG_DESCUENTO`, sin stock ni carrito | `test_descuento_no_aplica_ni_se_rompe` |

## 5. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Línea base antes de tocar nada | `python -m pytest -q` | PASA (105, 1 saltada) al empezar |
| Nuevas de P09 | `python -m pytest tests/test_intencion.py -q` | PASA (31) |
| Suite completa tras los cambios | `python -m pytest -q` | PASA (136, 1 saltada) |
| Humo de la app con chips y aviso arriba | guion temporal con `AppTest` (modo demo) | PASA: chip 1 total $1.85 y desaparece; chip 2 plantilla de kit; aviso como primer caption |
| Capturas de chips (verificación) | servidor local + Chromium, modo demo | PASA: chips completos en escritorio claro/oscuro y celular claro; aviso visible bajo el título |

Salida real de la línea base (antes de P09):

```
105 passed, 1 skipped in 1.84s
```

Salida real de las obligatorias de P09:

```
31 passed in 1.44s
```

Salida real de la suite completa al cerrar:

```
........................................................................ [ 52%]
........s........................................................        [100%]
136 passed, 1 skipped in 2.10s
```

La prueba de los 50 QA dentro de `test_intencion.py` verifica además que toda pregunta (intención `pregunta`) deja el carrito intacto; las de comparar/precio/stock ya no agregan productos raros.

## 6. Que NO se hizo o quedo pendiente
- Nada quedó NO RESUELTO de la tabla obligatoria: las 12 entradas de la tabla P09 y el criterio de los 50 casos pasan con modelo falso (sin modelo).
- Sigue sin correrse el modelo real (sin aprobación): con él, `pregunta` podría redactar mejor, pero en esta tarea las preguntas se resolvieron a propósito sin modelo.
- La verificación de que todo esto quedó bien le toca a P10, con otra IA distinta (esta tarea la hizo la constructora).

## 7. Como seguir (para la siguiente persona)
1. Lee este archivo y `verificacion/informe.md`.
2. Corre: `python -m pytest -q`, `python -m pytest tests/test_intencion.py -q` y `streamlit run app.py` (chips visibles hasta el primer mensaje).
3. Siguiente tarea: P10, segunda verificación por una IA que no haya construido P01-P09 ni hecho P08.

## 8. Riesgos
- Gasto: ninguno (sin llamadas reales; todo con respaldo, plantillas y falsos).
- Claves: ninguna escrita; el modelo falso usa credenciales de mentira ya conocidas.
- Datos: `data/raw/` sin tocar; los totales y el mayoreo no cambiaron (sección 2 de P08 sigue valiendo como base).
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.
