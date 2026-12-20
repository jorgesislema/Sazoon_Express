# T19 - Preguntas pegadas al pedido («¿para qué se usa…?», «¿tiene…?»)

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: conversación pegada por el usuario en el chat, sin texto de pedido explícito: pide «dos litros de aceite» y pregunta «para que se usa el aros blanco» en el mismo mensaje (el bot solo agrega el aceite y calla la pregunta); pregunta «tiene curcuma» (el bot agrega cúrcuma fresca sin responder); pregunta «para que se usa la canela» (el bot contesta «Escribe qué necesitas y te lo armo.»).

## 1. Objetivo
Que las preguntas de uso y de disponibilidad se respondan como preguntas — sin agregar su producto al carrito — también cuando vienen pegadas a un pedido en el mismo mensaje.

## 2. Que se hizo
- Causas (reproducidas antes del arreglo): la plantilla de características solo reconocía «para que sirve» (no «se usa»), «tiene…» no estaba entre los inicios de pregunta del clasificador (caía a pedido y agregaba), y el segmento de pregunta dentro de un pedido se perdía en el análisis por segmentos.
- `src/sazon/interprete.py`: «tiene» entra a `_PREGUNTA_INICIOS`; las características reconocen «para que se usa/utiliza/es», «que se usa», «se usa para» y «used for/how to use» (con las palabras en inglés traducidas al catálogo, como en precio y stock); la rama final de disponibilidad (`tienes/tiene/hay`) ahora responde «Sí, tenemos …» con los productos encontrados (sin precios ni carrito) para frases cortas, conservando el error fijo si no existen. Nuevo `extraer_pregunta_uso`: separa la pregunta de uso al final del mensaje de la orden que la precede.
- `src/sazon/ui/logica.py`: `procesar_texto` responde la pregunta de uso con su propia plantilla y la anexa a la respuesta del pedido (el producto preguntado ya no entra al carrito); si no hay orden, la pregunta se responde sola.
- `agent/manejador.py`: el mismo corte mixto — la orden va sin la pregunta y la respuesta de uso se anexa al mensaje del agente.
- Pruebas: «para que se usa la canela» responde su descripción sin agregar; «tiene curcuma» responde disponibilidad de ambas cúrcumas sin precios ni carrito; el mensaje mixto exacto del usuario agrega solo el aceite ×2 ($3.70) y responde lo del arroz blanco (con «aros» corregido); lo mismo por el agente.
- Este archivo, su fila en el índice y el conteo del README (200).

## 3. Decisiones y suposiciones
1. La pregunta de uso se detecta al final del mensaje (forma natural de pegarla a un pedido); una pregunta de uso al principio seguida de orden seguiría el camino de pregunta completa ya existente.
2. La disponibilidad se responde sin precios: la pregunta es «¿tiene?», y así no se arriesga ningún monto fuera de contexto (los 50 QA formales siguen pasando).
3. Las descripciones de producto siguen siendo el texto del dato (en español también en modo English, como quedó asentado en T17).

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Reproducción previa | guion con los tres mensajes del usuario contra `procesar_texto` | genérico / agrega cúrcuma / pregunta perdida (antes); respuestas correctas tras el arreglo |
| Suite completa | `python -m pytest -q` | PASA (200, 1 saltada) |

Salida real de la suite:

```
200 passed, 1 skipped
```
