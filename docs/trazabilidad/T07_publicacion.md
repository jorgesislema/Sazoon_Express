# T07 - Publicación y cierre (P07)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P07 de `PROMPTS.md`

## 1. Objetivo
Dejar el proyecto listo para publicar con un README claro en dos idiomas, sin publicar nada todavía.

## 2. Que se hizo
- `README.md`: actualizado a P01-P06 y con sección completa en inglés ("## English": qué es, prueba en 30 segundos para un juez, cómo correr, qué es simulado y qué es real, y qué NO se probó). El español sigue primero y el inglés va en el mismo archivo, como pide P07.
- `docs/registro_versiones.md`: hoja de versiones en blanco (v1 a v5 con fecha, qué cambió y enlace), lista para llenar en cada publicación. Sin usuarios ni opiniones inventados.
- `agent/README.md` ya traía los pasos exactos de registro del agente (T05); el README principal suma ahora los de la pantalla y enlaza ambos.
- Este archivo y la fila T07 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Nada se publicó en esta tarea.** No se creó cuenta en ningún hosting, no se registró el agente y no se hizo ninguna llamada real al modelo. La publicación queda como lista de pasos para que la persona usuaria decida dónde y cuándo, sin gastar dinero.
2. **Paso 0 honesto de publicación:** el repo ya está en GitHub (`main` sigue a `origin/main` en `cc3be4c` al escribir esto), pero quedan cambios locales sin commitear (p. ej. telemetría, scripts y esta documentación). Antes de desplegar hay que revisarlos, commitearlos y empujarlos; ese commit no lo hace esta tarea porque el historial lo lleva la persona usuaria.
3. **Dos caminos gratuitos para la pantalla, a elegir:** Streamlit Community Cloud (app desde el repo de GitHub, archivo `app.py`, Python 3.11, secreto opcional `SAZON_MODO_DEMO = "1"`) o Hugging Face Spaces con SDK Streamlit. Ambos dan enlace público sin login usando el mismo `requirements.txt`; ninguno requiere tarjeta en el plan básico, aunque ambos pueden dormir o limitar el uso.
4. **Lo que el enlace público no llevará:** la carpeta `tests/` y `PROMPTS.md` están en `.gitignore` por decisión previa del proyecto, así que quien vea el repo publicado verá el código, las capturas y la trazabilidad con la salida real de las pruebas, pero no los archivos de prueba en sí. El `.env` tampoco va nunca: cualquier clave va como secreto de la plataforma, y sin clave la demo corre con `SAZON_MODO_DEMO=1`.
5. **Registro del agente, pasos exactos** (detalle completo en `agent/README.md`): generar `AGENT_SEED` única solo en `.env` y no cambiarla nunca; `pip install -r requirements.txt`; derivar la dirección `agent1q...` construyendo el agente; arrancarlo y abrir el Agent Inspector; **Connect -> Mailbox** con el Chat Protocol habilitado; completar perfil público (nombre, descripción, palabras clave) y reclamar el handle. Recién ahí existe el enlace directo `https://asi1.ai/ai/<handle>`, que hoy no existe.

Dirección del agente: `agent1q...` (en blanco hasta registrar, ver T05).

6. **Registro de versiones en blanco a propósito:** las filas v1-v5 quedan vacías para llenarlas solo con publicaciones reales (fecha, cambio y enlace). El progreso del proyecto ya está documentado tarea por tarea en T00-T06; esta hoja es para versiones publicadas, no para el historial interno.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Suite completa tras los textos P07 | `python -m pytest -q` | PASA (105, 1 saltada) |
| Rutas citadas en el README | guion de existencia de rutas | PASA: los 12 archivos citados existen y la hoja de versiones está enlazada |
| Publicación real (pantalla y agente) | — | NO VERIFICADO: no se ejecutó ningún paso de publicación |

Salida real de la suite:

```
.................................................s...................... [ 67%]
..................................                                       [100%]
105 passed, 1 skipped in 1.77s
```

## 5. Que NO se hizo o quedo pendiente
- **Sin enlace público todavía:** ni Streamlit Cloud ni Hugging Face fueron creados; el paso 0 (commit + push de los cambios locales) sigue pendiente de la persona usuaria.
- **Agente sin registrar:** dirección en blanco y sin enlace `asi1.ai/ai/<handle>` hasta completar los pasos de `agent/README.md` con aprobación.
- **Llamada real al modelo: NO VERIFICADA** en todo el proyecto (sigue apagada desde T03; la prueba `@live` requiere aprobación expresa).
- La hoja de versiones está en blanco por diseño: se llena con la primera publicación real.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo y `agent/README.md`.
2. Corre: `python -m pytest -q` y `streamlit run app.py`.
3. Para publicar: commitea y empuja los cambios locales, elige hosting (sección 3, decisión 3), despliega con `app.py` y anota la primera fila de `docs/registro_versiones.md` con fecha, cambio y enlace.
4. Para el agente: sigue los pasos de `agent/README.md` y anota la dirección `agent1q...` y el enlace `https://asi1.ai/ai/<handle>` en este archivo y en T05.
5. Cierre del concurso: sábado 2026-12-19 23:59 hora del Pacífico.

## 7. Riesgos
- Gasto: ninguno hasta ahora; los planes gratuitos de hosting pueden dormir la app o limitarla, y eso hay que aceptarlo o elegir pago consciente.
- Claves y semilla: jamás en git; en la plataforma van como secretos. Cambiar la semilla cambia la dirección del agente.
- Plazo: el cierre es mañana; si no se publica, las capturas y la trazabilidad ya dejan evidencia local completa de cada tarea.
- Lo publicado mostrará precios de referencia de demostración (así lo dice el pie de pantalla): no es una tienda real en producción.
