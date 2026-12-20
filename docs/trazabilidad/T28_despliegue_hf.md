# T28 - Despliegue 24/7 en Hugging Face Space (Docker, gratis)

- Fecha: 2026-12-20
- Quien lo hizo: IA Muse Ember 1.1 (constructora) — la creación del Space y los Secrets los hace el usuario (ver `docs/despliegue_hf.md`)
- Prompt usado: P15 completo del usuario (Space Docker `cpu-basic` con agente + pantalla en el puerto 7860, misma semilla/agente, secretos solo en Settings, una sola copia del agente, cron-job.org contra el sueño de 48 h).

## 1. Objetivo
Que el agente no dependa de la PC encendida del usuario durante el juicio (21–23 dic): un Space gratuito corre el agente y la pantalla a la vez, y la pantalla gana su enlace público.

## 2. Que se hizo
- `Dockerfile`: `python:3.11-slim`, usuario no-root uid 1000, copia solo lo necesario (`requirements.txt` instalado, `src/`, `agent/`, `app.py`, `assets/`, `data/raw/*.json`, `start.sh`), `EXPOSE 7860`, `CMD ["bash", "start.sh"]`. Sin `.streamlit/` en el repo: esa copia se omitió (no existe el directorio).
- `start.sh`: el agente en segundo plano con bucle de reintento (espera de 10 s si se cae) y Streamlit en primer plano en el 7860. Solo imprime líneas sin secretos.
- `.dockerignore`: fuera `.env*`, entornos, cachés, `tests/`, `PROMPTS.md`, `prompts/`, `verificacion/`, `video/`, `logs/`, capturas e instaladores (`*.exe/*.msi/*.zip/*.7z`, `data/raw/*.exe`).
- `README.md` (raíz): encabezado YAML del Space al inicio (`sdk: docker`, `app_port: 7860`, `pinned: true`, título «Sazon Express») — es la opción más simple: el mismo README sirve en GitHub y como portada del Space. URL pública asentada como **pendiente de crear** en ES/EN.
- `docs/despliegue_hf.md`: pasos del usuario, uno por línea, con botón exacto (crear Space, Docker + `cpu-basic`, subir archivos o push al repo del Space, Secrets `AGENT_SEED`/`NEBIUS_API_KEY`, Variables `LLM_PROVIDER=nebius`/`NEBIUS_BASE_URL`/`NEBIUS_MODEL_ID`/`AGENT_MAILBOX=true`/`AGENT_SLA_SECONDS=15`, revisar Logs, cron-job.org cada 60 min del 20 al 24 dic). Incluye la regla de **una sola copia**: apagar el agente local con Ctrl + C antes de encender el Space.
- `docs/registro_versiones.md`: fila v1.3 (preparado, enlace «pendiente» hasta crearlo).
- Este archivo y su fila en el índice.

## 3. Comprobaciones

| # | Comprobación | Resultado |
|---|---|---|
| 1 | `docker build` local | **PASA** — imagen `sazon-express:test` construida sin errores (Docker 29.5.3): paquetes instalados y capas copiadas completas |
| 1b | Humo dentro de la imagen (sin red ni secretos reales) | **PASA** — `bash -n start.sh` OK; el catálogo carga (46 productos, «Comino molido»); usuario `user` (uid 1000); **`.env` ausente** en la imagen; `data/raw/` lleva solo los 4 `.json` |
| 2 | Logs del Space con dirección, «Starting mailbox client» y sin «Agent mailbox not found» | **NO VERIFICADO** — el Space aún no existe; lo confirma el usuario al desplegar (paso 9 de la guía). Si sale «mailbox not found»: repetir **Connect -> Mailbox** desde el Perfil de Agentverse que imprimen los logs (el Inspector `127.0.0.1` no sirve dentro del Space); la ruta alternativa es la de la documentación oficial enlazada en `agent/README.md`, sin inventar otra |
| 3 | ASI:One con el PC apagado/local detenido: «1 lb de arroz, comino y achiote» en < 20 s | **NO VERIFICADO** — depende del despliegue; con el agente caído el buzón guarda el mensaje y la respuesta llega tarde (> 20 s) |
| 4 | URL pública en celular e incógnito sin login, insignia con modelo y ms | **NO VERIFICADO** — URL pendiente de crear; lo ya verificado en local es la insignia real (T25, 3 llamadas medidas) |
| 5 | Salida real pegada por punto | Build y humo arriba; logs/URL quedan para el despliegue del usuario |

## 4. Riesgos asentados

- Cada mensaje público al agente/pantalla gasta tokens de Nebius (céntimos por pedido); el tope de gasto lo tiene el usuario en su cuenta.
- La URL pública del Space queda abierta a cualquiera que la abra o la comparta.
- Si Hugging Face cambia sus reglas de sueño, el Space puede dormirse igual pese al cronjob de 60 min.
- Dos copias del agente con la misma semilla se roban los mensajes del buzón: apagar la del PC antes de encender el Space (y viceversa).

## 5. URL pública del Space

**Pendiente de crear por el usuario** (guía en `docs/despliegue_hf.md`). Al crearla: pegarla en el README (ES/EN), en `docs/registro_versiones.md` (fila v1.3) y en la página del proyecto del concurso, y marcar las comprobaciones 2–4 de arriba con su salida real.
