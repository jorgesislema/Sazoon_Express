# Registro de versiones

Hoja en blanco para anotar cada publicación del proyecto: una fila
por versión, con la fecha y qué cambió. Se llena al publicar, nunca
antes; no se inventan usuarios, opiniones ni enlaces.

| Versión | Fecha | Qué cambió | Enlace |
|---|---|---|---|
| v1.1 | 2026-12-18 | Correcciones P09 tras la verificación P08: clasificador de intención (manipulación, descuento, cantidad negativa), pedidos en inglés completos, plantillas de preguntas sin agregar al carrito, chips de ejemplo en el chat y aviso visible arriba. Sin publicar todavía. | local |
| v1.2 | 2026-12-19 | Cierre P12: seguridad de .env.example e instaladores fuera de git, Nebius por entorno con insignia visible de modelo (LLM_PROVIDER/NEBIUS_*), y los cambios de pantalla T14–T24 (A VENDER, canasta visible, inglés completo con receta traducida, vendedor con cantidad y retiros, cierre tras confirmar). Sin publicar todavía; sin usuarios registrados. | local |
| v1.3 | 2026-12-20 | Despliegue HF preparado (P15): Dockerfile + start.sh con agente y pantalla 24/7 en un Space Docker `cpu-basic`, `.dockerignore`, guía `docs/despliegue_hf.md` y re-corrida P14 de los fallidos con Qwen (10/10 llamadas del tope). Sin publicar todavía: falta crear el Space y pegar sus secretos (pasos en la guía). | pendiente |
| v1 | | | |
| v2 | | | |
| v3 | | | |
| v4 | | | |
| v5 | | | |

Guía breve para llenarla:

- Una fila por publicación real (enlace público de la pantalla,
  agente registrado o entrega al concurso), en orden.
- En "Qué cambió", una frase por cambio visible (pantalla, precios,
  agente, textos), sin adornos.
- En "Enlace", la URL pública de esa versión si existe; si es solo
  local, escribir "local".
