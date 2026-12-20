# Trazabilidad de tareas

Cada tarea del proyecto deja UN archivo aqui: `T01_nombre.md`, `T02_nombre.md`, etc.
La persona o IA que sigue lee primero el ultimo archivo y luego continua.

## Reglas
1. Copia `_PLANTILLA.md` al empezar la tarea.
2. Llena el archivo mientras trabajas, no al final.
3. No escribas claves, correos ni datos privados.
4. No escribas resultados que no viste. Si no se probo, escribe "NO VERIFICADO".
5. Al terminar, agrega una linea en la tabla de abajo.

## Indice

| Tarea | Archivo | Estado | Fecha |
|---|---|---|---|
| T00 Auditoria inicial del repo | `T00_auditoria_inicial.md` | Hecha | 2026-12-18 |
| T08 Verificacion independiente (prompt P08) | `T08_verificacion.md` | Hecha con fallas (F1-F5 en el informe; misma IA, riesgo declarado) | 2026-12-18 |
| T01 Núcleo de datos y precios (P01) | `T01_nucleo_datos.md` | Hecha | 2026-12-18 |
| T02 Receta y flujo de compra (P02) | `T02_flujo_receta.md` | Hecha | 2026-12-18 |
| T03 Modelo gratuito y respaldo (P03) | `T03_llm.md` | Hecha (corrida real NO VERIFICADA) | 2026-12-18 |
| T04 Pantalla WhatsApp y pizarra (P04) | `T04_pantalla.md` | Hecha con pulido de escenario (aprobación final del usuario pendiente) | 2026-12-18 |
| T05 Agente ASI:One (P05) | `T05_agente.md` | Hecha en local (sin registrar; dirección en blanco) | 2026-12-18 |
| T06 Telemetría y evaluación QA (P06) | `T06_telemetria.md` | Hecha (50/50 criterio formal sin modelo; equivalencia semántica no garantizada) | 2026-12-18 |
| T07 Publicación y cierre (P07) | `T07_publicacion.md` | Hecha como preparación (nada publicado todavía) | 2026-12-18 |
| T09 Correcciones tras verificación (P09) | `T09_correcciones.md` | Hecha (F1-F5 corregidas y probadas; versión v1.1 local) | 2026-12-18 |
| T11 Velocidad reglas-primero (P11) | `T11_velocidad.md` | Hecha con modelo falso (medición real pendiente de aprobación) | 2026-12-18 |
| T12 Re-verificación tras correcciones | `T12_reverificacion.md` | Hecha (50/50 QA por pantalla y agente; misma IA, no es la P10) | 2026-12-18 |
| T13 Ajustes pedidos por el usuario | `T13_ajustes_usuario.md` | Hecha (vaciar borra conversación, WhatsApp deshabilitado sin productos, área de texto grande, corrección ortográfica) | 2026-12-18 |
| T14 Botón A VENDER y flujo de cuenta | `T14_a_vender.md` | Hecha (bot despierta con A VENDER, canasta visible, cuenta→confirmación→receta y felices fiestas, teléfono continuo y pizarra del mismo tamaño; sin botones de ejemplo ni WhatsApp) | 2026-12-19 |
| T15 Limpiar sin bloquear y escritura visible | `T15_limpiar_y_escritura.md` | Hecha (limpiar deja el bot despierto, Limpiar/Confirmar fuera del teléfono, caja de escritura amplia tipo teléfono, Agregar de un solo clic por producto) | 2026-12-19 |
| T16 Botones de agregar siempre activos | `T16_botones_agregar.md` | Hecha (revierte el bloqueo de T15: «+ Agregar» nunca se deshabilita, cada clic suma y funciona aun sin pulsar A VENDER) | 2026-12-19 |
| T17 Inglés completo con receta traducida | `T17_ingles_receta.md` | Hecha (las 16 recetas con nombre/pasos/extras en inglés en los datos, errores y plantillas localizados, agente bilingüe; sin traducir con IA en vivo) | 2026-12-19 |
| T18 Carrito restaurado sin TypeError | `T18_carrito_restaurado.md` | Hecha (`items_de_carrito` tolerante a formas restauradas y `normalizar_carrito` al arrancar la pantalla; sesión vieja ya no rompe la página) | 2026-12-19 |
| T19 Preguntas pegadas al pedido | `T19_preguntas_pegadas_al_pedido.md` | Hecha («¿para qué se usa…?» y «¿tiene…?» se responden sin agregar al carrito, también mezcladas con un pedido en el mismo mensaje) | 2026-12-19 |
| T20 Vendedor: pregunta cuánto quiere y retira a pedido | `T20_vendedor.md` | Hecha (tras la descripción pregunta «¿cuánto vas a querer?» y suma solo si acepta; «quita/retira…» retira del carrito; la receta sigue solo tras confirmar la cuenta) | 2026-12-19 |
| T21 Cierre tras confirmar la compra | `T21_cierre_venta.md` | Hecha (total en el resumen y cierre en orden: repartidor en camino, gracias, felices fiestas, regresa cuando quieras y no olvides tu receta; igual en pantalla y agente) | 2026-12-19 |
| T22 «Orégano molido» y doble confirmación | `T22_oregano_molido_y_doble_confirmar.md` | Hecha (la disponibilidad encuentra por palabras sueltas; confirmar la misma canasta dos veces no repite resumen, receta ni cierre) | 2026-12-19 |
| T23 El saludo no tapa la pregunta | `T23_saludo_no_agrega.md` | Hecha («buenas tiene leche» y «hola cuanto cuesta…» se reconocen como preguntas tras quitar el saludo; ya no agregan el producto preguntado) | 2026-12-19 |
| T24 Rechazo sin agregar y contexto de lo preguntado | `T24_rechazo_y_contexto.md` | Hecha («no me des eso» retira la elegida y ofrece la otra sin agregar productos al azar; «deme el molido»/«deme 10 libras» recuerdan lo último preguntado) | 2026-12-19 |
| T09 Correcciones F1 a F5 (P09) | `T09_correcciones.md` | Pendiente | |
| T10 Segunda verificación por otra IA (P10) | `T10_verificacion_2.md` | Pendiente (preparada en T25 para otra IA: insignia, 10 engaños nuevos, recorrido ES/EN y capturas p12; no ejecutada por esta IA) | 2026-12-19 |
| T25 Cierre P12: auditoría, Nebius y envío | `T25_cierre.md` | Hecha como preparación (A pasa; B1–B5 con modelo falso; B6 sin llamadas hasta «approved»; C sin commit hasta «approved»; D lista del usuario; E/P10 no resuelto) | 2026-12-19 |
| T26 Corrida real con Qwen (P13) | `T26_corrida_qwen.md` | Parte 1 hecha; Parte 2 ejecutada tras «approved» (48 llamadas reales, 50/50 QA formal, 9.744 tokens; sobregiros del cerebro y 2 pasos EN asentados para P14); Parte 3 pendiente de capturas del usuario; verificador = misma IA que construyó (riesgo asentado, no es P10) | 2026-12-19 |
| T27 Mejoras tras la corrida (P14) | `T27_mejoras.md` | Hecha sin llamadas reales (retiro/aceptación EN, guarda anti-sobregiro en reglas y cerebro, emojis como vacío, precio inexistente, disponibilidad acotada); re-corrida real de los fallidos hecha con «approved» (10/10 llamadas, todos corregidos; comparación con el panel pendiente del usuario) | 2026-12-19 |
| T28 Despliegue HF 24/7 (Docker) | `T28_despliegue_hf.md` | **Descartado por plan de pago de HF** (P17): quedó preparado y verificado en local (build + humo PASA), pero no se despliega; lo reemplaza T30 | 2026-12-20 |
| T30 Hosted Agent en Agentverse (P17) | `T30_hosted_agentverse.md` | Partes A–C hechas (sonda OK en hosted: env/`urllib`/imports/disco bien, JSON no probado → datos como módulos; paquete generado por script y probado en entorno limpio, suite 246); Parte D en vivo y dirección nueva pendientes del despliegue del usuario | 2026-12-20 |
| T32 Auditoría de seguridad y push | `T32_auditoria_seguridad.md` | PASA sin hallazgos (0 patrones de secreto en 93 archivos y en todo el historial; `.env` nunca trackeado; mayor archivo 1,1 MB); commits por tema pusheados a `origin/main` | 2026-12-20 |
| T31 Arreglos vistos en el hosted real (P18) | `T31_arreglos_hosted.md` | Hecha sin llamadas reales (`\$` solo en el agente, nada se pierde en silencio, corte por cantidades, palabras/unidades con conversión dicha en una línea, medio solo en peso/volumen, compilación 3.10); paquetes regenerados, single de 319,9 KB | 2026-12-20 |
| T29 Chat natural, lista completa y límites de gasto (P16) | `T29_chat_lista.md` | Hecha sin gasto (auditoría previa de 15 conversaciones; contexto por sesión/remitente, variantes por turno, lista con formato fijo y una llamada máx. para lo no resuelto, topes `MODEL_*` con kill switch y cortacircuitos); re-corrida real (Parte F) pendiente de «approved» | 2026-12-20 |
| T11 Velocidad: reglas primero (P11) | `T11_velocidad.md` | Pendiente | |
