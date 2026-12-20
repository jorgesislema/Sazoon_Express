# T32 - Auditoría de seguridad previa y posterior al push (2026-12-20)

- Fecha: 2026-12-20
- Quien lo hizo: IA Muse Ember 1.1 (constructora)
- Prompt usado: «actualiza el repo… que sea impecable comercial detallado, luego corre una auditoría de seguridad» (hackathon en curso).
- Alcance: repo local tras los commits por tema y `origin/main` (GitHub) ya actualizado. Sin imprimir valores de claves: solo conteos y nombres de archivo.

## Resultado: PASA (sin hallazgos críticos)

| Control | Método | Resultado |
|---|---|---|
| Claves en archivos que git subiría | Búsqueda por patrones (`sk-` largo, `PRIVATE KEY`, tokens `gh*`, `AKIA…`, rutas personales `C:\Users\…`) sobre `git ls-files` + no seguidos no ignorados, antes y después del push | **0 coincidencias** en 93 archivos trackeados (antes: 61) |
| Claves en el historial | Búsqueda del patrón `sk-` en todos los diffs de `git log --all` (solo hashes y conteos) | **0 commits** con el patrón en su diff |
| `.env` trackeado alguna vez | `git log --all -- .env` | Sin salida: **nunca** estuvo en el historial |
| `.env.example` | Claves sensibles (`LLM_API_KEY`, `AGENT_SEED`, `MS_INGEST_KEY`, `NEBIUS_API_KEY`) vacías y sin duplicados | PASA (verificado por valores booleanos, sin mostrarlos) |
| Archivos sensibles trackeados | `git ls-files` filtrado (`.env`, `.exe`, `logs/`, `verificacion/`, `tests/`) | Ninguno; `git check-ignore -v` confirma `.env`, `logs/` y `tests/` ignorados |
| Tamaños | Mayor archivo que git subiría | `assets/fondo_tienda.webp` 1.146.516 bytes (< 5 MB; GitHub rechazaría > 100 MB). `hosted_single/agent.py` 327.616 bytes |
| Imagen Docker | `Dockerfile`/`start.sh`/`hosted/` revisados + build local (T28) | Usuario no-root uid 1000, sin `.env` en la imagen, secretos solo por entorno; sin claves en el Dockerfile ni en los logs de arranque |
| Telemetría y contadores | Diseño leído en código | Telemetría sin texto del cliente por diseño (la API no lo acepta); contadores de gasto solo con hash de usuario, en `logs/` ignorado |
| Superficie pública | Pantalla demo (precios de demostración, sin cobro real) y agente (buzón público por diseño al registrarse) | Sin datos personales en el repo; los textos de ejemplo no incluyen correos ni claves |

## Observaciones no bloqueantes (asentadas, sin cambio en esta pasada)

- `requirements.txt` usa rangos abiertos (`>=`): para el juicio es aceptable; fijar versiones exactas queda como mejora futura (en el hosted de Agentverse las bibliotecas las pone la plataforma, y en el Space Docker se instalan al construir).
- `tests/` sigue fuera de git por decisión registrada (P12 C3/T25): si el concurso pide ver las pruebas, hay que quitar `tests/` de `.gitignore` a propósito (decisión del usuario, no de esta pasada).
- El respaldo `LLM_API_KEY_EJEMPLO_BAK` sigue solo en el `.env` local (ignorado por git): el usuario debe borrarlo cuando confirme cuál llave es la vigente (ya asentado en T25 A1).

## Push realizado

Commits por tema sobre `main` y push a `origin/main` verificado (`git ls-remote` = HEAD local tras el último commit de docs de esta auditoría). El árbol quedó limpio salvo ignorados.
