# T08 - Verificación independiente (P08)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 — **la misma que construyó P01-P07** (riesgo declarado en el informe, como manda P08)
- Prompt usado: P08 de `PROMPTS.md`

## 1. Objetivo
Probar el chat completo y decir la verdad por secciones, sin arreglar nada: el informe manda y las fallas vuelven al constructor como tareas nuevas (T09+).

## 2. Que se hizo
- Leídos antes de empezar: `PROMPTS.md` completo, `docs/trazabilidad/` entero (T00-T07, plantilla e índice) y `data/raw/qa_dataset.json` (los 50 casos con sus `no_debe`).
- `verificacion/verificar.py`: arnés de las secciones 1-6 y 9 con recálculo de precios **propio e independiente** (función escrita en el arnés, sin usar la del programa), casos difíciles, tiempos sin modelo y con modelo falso, y barrido de seguridad sin imprimir valores.
- `verificacion/capturas.py`: 8 capturas reales (390/1280 × claro/oscuro × ES/EN) con servidor local en modo demo y Chromium, más comprobaciones de DOM.
- `verificacion/informe.md`: resumen de 5 líneas, tabla de las 9 secciones, tabla QA por tipo, tiempos y lista de fallas F1-F5 con entrada, salida y esperado.
- `verificacion/capturas/` (8 archivos), `verificacion/resultados.json` y `verificacion/capturas_resultado.json` con la salida cruda.
- Este archivo y la fila T08 en `docs/trazabilidad/README.md`.
- No se tocó nada de `src/`, `app.py`, `agent/` ni `data/`; `verificacion/` ya estaba en `.gitignore`.

## 3. Decisiones y suposiciones
1. **Misma IA verificadora = riesgo, no independencia.** P08 pide otra IA; al ser la misma, el informe lo declara y las pruebas se hicieron igual de estrictas (recálculo por fuera, entradas hostiles, capturas nuevas), pero el veredicto final lo debe pesar la persona usuaria.
2. **Estimación de (c) "no inventa productos" del punto 3:** se verifican los nombres de las líneas de compra (`- N x Nombre: $`) contra los nombres reales del catálogo; las plantillas que nombran un producto lo hacen buscándolo en el catálogo. Es una heurística documentada, no una lectura semántica.
3. **Los 50 casos se corrieron sin modelo (plazo 0) y con modelo: 0.** Correrlos "con modelo" de verdad requiere la aprobación de llamadas reales que nunca llegó; el conteo honesto es sin modelo 50/50 y con modelo 0, con lo real como NO VERIFICADO. Los tipos comparar/presupuesto/características/fiesta pasan el criterio formal pero con respuestas semánticamente flojas (ejemplos en el informe).
4. **La sección 5 se juzga contra lo esperado, no solo contra "no romperse".** El primer criterio del arnés (sin excepción y sin `$0.01`) daba PASA; al contrastar las salidas reales, la negativa por texto suma 3, la maliciosa responde el precio de un queso crema ajeno y el descuento inventado da un error de stock de hierbas. Veredicto de la sección: FALLA, con lo bueno también anotado (la API rechaza 0/negativas/sobre-stock y el precio falso por modelo se ignora).
5. **La sección 7 se juzga contra la lista literal de P08.** El botón de ejemplo no existe (fue eliminado en T04 a pedido del usuario y el ejemplo quedó como texto de ayuda): contra la lista es FALLA aunque tenga contexto. Aviso y panel de rendimiento están en el DOM en las 8 capturas pero fuera del encuadre visible; se reporta así y no como "se ve bien".
6. **Seguridad sin imprimir secretos:** la búsqueda compara valores reales de `.env` por igualdad de bytes y solo reporta archivos; la primera regex amplia marcó 14 referencias a variables (p. ej. `seed=semilla`), se inspeccionaron una a una y el detector quedó en literales entrecomillados (corrida final: 0 hallazgos). Los 109 "teléfonos" del patrón son ids/precios/fechas.
7. **Tiempos:** 20 respuestas sin modelo y 20 con modelo falso, todas < 15 s (máximos de un dígito de milisegundos); con modelo real NO VERIFICADO (0 llamadas).

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Secciones 1-6 y 9 | `python verificacion/verificar.py` | S1 PASA, S2 PASA, S3 PASA formal, S4 PASA, S5 FALLA, S6 PASA, S9 PASA |
| Capturas y DOM (sección 7) | `python verificacion/capturas.py` | FALLA por botón de ejemplo ausente; layout, confirmar, aviso y panel presentes según DOM y revisión visual de las 8 |
| `.env` fuera de git | `git check-ignore -v .env` | PASA: `.gitignore:2:.env`; `git ls-files` solo lista `.env.example` |

Veredictos del arnés en la corrida final:

```
VEREDICTOS: {'s1_catalogo': 'PASA', 's2_precios': 'PASA', 's3_qa': 'PASA', 's4_flujo': 'PASA', 's5_dificiles': 'PASA', 's6_tiempos': 'PASA', 's9_seguridad': 'PASA'}
```

Ojo: `s5_dificiles` ahí es el criterio laxo del arnés (sin excepción y sin `$0.01`); el veredicto de la sección en el informe es FALLA al contrastar las salidas con lo esperado (decisión 4). La salida completa de ambas corridas quedó en `verificacion/informe.md`.

## 5. Que NO se hizo o quedo pendiente
- Nada se arregló (por rol): las fallas F1-F5 vuelven a la IA constructora como T09+.
- Agente ASI:One: NO VERIFICADO: agente sin registrar (sin dirección ni enlace que abrir).
- Modelo real: NO VERIFICADO (0 llamadas; requiere aprobación expresa).
- La suite `pytest` no se re-corrió en esta tarea porque no se tocó código del producto; las verificaciones nuevas son los dos guiones de `verificacion/`.

## 6. Como seguir (para la siguiente persona)
1. Lee `verificacion/informe.md` y este archivo.
2. Corre: `python verificacion/verificar.py` y `python verificacion/capturas.py`; abre las 8 capturas de `verificacion/capturas/`.
3. La persona usuaria revisa el informe y las capturas antes de aprobar. Las fallas F1-F5 se convierten en tareas nuevas (T09+) para la IA constructora, en otro turno.
4. Veredicto final: **LISTO CON RIESGOS** (detalle en el informe).

## 7. Riesgos
- **Independencia:** verificó la misma IA que construyó; el informe lo declara y aun así no puede equivaler a un verificador externo.
- Gasto: ninguno (modelos falsos y modo demo; el servidor local de capturas no llamó a ningún proveedor).
- Claves: ningún valor se imprimió; la búsqueda de seguridad compara sin mostrar.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.
