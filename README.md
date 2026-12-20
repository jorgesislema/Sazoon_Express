# Sazón Express

Tienda de barrio **SaborAndino** (moneda: USD) con un agente que atiende
pedidos en lenguaje natural, calcula el total exacto y regala una receta
al confirmar la compra.

Estado actual: **P01 a P09, P11 y re-verificación T12 ejecutadas
en local** (P08 fue la verificación): núcleo de datos, precios,
receta y flujo de compra; interpretación del pedido **reglas
primero** (el modelo solo ayuda en los segmentos dudosos) con
plantillas y respaldo sin IA; pantalla Streamlit con chat estilo
WhatsApp y pizarra de precios; agente para ASI:One (sin registrar
todavía); y telemetría local con evaluación de los 50 casos QA.
El programa calcula todos los precios; un modelo de IA nunca suma
ni inventa montos. Los precios del catálogo son de referencia para
demostración. Medido en vivo con aprobación (ver T03, T11 y T12):
con `sensenova-6.8-flash` se interpretó y redactó una vez; con el
modelo liviano, el pedido de ejemplo lo resolvieron las reglas sin
llamar al modelo (~4 ms) y un segmento imposible respondió en
mediana 2,6 s (5/5); los 50 QA por el agente pasaron el criterio
formal 50/50 también con el modelo habilitado (solo 3 casos
llamaron al modelo, máx. 3 334 ms). La prueba `@live` de la suite
sigue apagada por defecto, la verificación independiente P10 está
pendiente (otra IA) y la publicación (P07) está preparada pero no
ejecutada.

## Cómo probar en 30 segundos

Requisitos: Python 3.11 o superior. El núcleo usa solo la biblioteca
estándar; Streamlit se necesita para la pantalla y `pytest` para las
pruebas.

```bash
pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

En Windows/PowerShell es lo mismo, pero el comando completo es
`streamlit run app.py` (solo `run app.py` no existe y PowerShell
dará `CommandNotFoundException`); abre http://localhost:8501:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

Si `streamlit` no se reconoce, usa `python -m streamlit run app.py`.

Salida esperada de las pruebas: `225 passed, 1 skipped` (la saltada
es la llamada real al modelo, apagada salvo aprobación expresa).
Opcional, sin modelo real: `python scripts/prueba_humo.py` (humo
con modelo falso) y `python scripts/evaluar_qa.py` (50 QA sin
modelo). Las capturas de la pantalla están en `docs/capturas/`.

## Uso rápido

```python
import sys
sys.path.insert(0, "src")

from sazon import cargar_catalogo, crear_carrito, agregar, resumen, formato_dinero

catalogo = cargar_catalogo("data/raw")
carrito = crear_carrito(catalogo)
carrito = agregar(carrito, "esp_001", 12)  # Comino molido
detalle = resumen(catalogo, carrito)
print(formato_dinero(detalle["total"]))  # $6.20
```

## Regla de mayoreo

`precio_mayor` es el **total** del paquete de `cantidad_mayor` unidades.
Por debajo de esa cantidad se cobra por unidad; desde esa cantidad se
cobran paquetes completos más las unidades sueltas. El dinero se
calcula con `Decimal` y se muestra siempre como `$X.XX`.

## Estructura

- `src/sazon/datos.py`: carga de `data/raw/*.json` (UTF-8, `Decimal`),
  búsqueda sin tildes ni mayúsculas y formato de dinero.
- `src/sazon/carrito.py`: carrito inmutable, `precio_linea` con mayoreo
  y `resumen` con el total.
- `src/sazon/recetas.py`: elección de la receta de regalo con el
  desempate fijo, ingredientes faltantes y sugerencia cruzada.
- `src/sazon/flujo.py`: `confirmar_compra` con resumen, receta,
  "De tu cocina" (sin precio), venta sugerida, cruzada, mensajes
  fijos en español e inglés y telemetría por paso.
- `src/sazon/llm.py`: cliente chat-completions (solo biblioteca
  estándar) con configuración desde `.env` (`LLM_MODEL_PARSE`
  opcional para interpretar, `LLM_MODEL_LIGHT`, timeout por
  llamada 6 s y presupuesto total 12 s por mensaje, bajo el plazo
  de 15 s del agente) y métricas reales o `None` si el proveedor
  no las entrega.
- `src/sazon/interprete.py`: `clasificar_intencion` (saludo,
  pregunta —nunca agrega al carrito—, manipulación y descuento con
  mensaje fijo; T09), `interpretar_pedido` con flujo **reglas
  primero** (T11: cada segmento se clasifica `alta`, `similar` o
  `dudoso`; solo los dudosos van al modelo, en una única llamada
  con hasta 8 candidatos sin precios y validación contra esa
  lista; los similares se resuelven con el más barato y aviso),
  `responder_plantilla`, `atender_mensaje` y `redactar_respuesta`
  por plantilla por defecto (con `LLM_REDACT_WITH_MODEL=true` el
  modelo solo escribe la frase de apertura y se descarta si trae
  montos, dígitos o productos fuera del carrito).
- `app.py` y `src/sazon/ui/`: pantalla Streamlit con chat estilo
  WhatsApp y pizarra de precios (oscuro por defecto para escenario,
  claro con `APP_THEME_DEFAULT=light`; español/inglés).
  Lógica pura en `ui/logica.py` y estilos en `ui/estilos.py`;
  iconos solo los de presentación necesarios en el frontend
  (bandera, avatar y el emoji que trae el dato de cada categoría),
  ninguno en la lógica. Incluye fondo ilustrado de la tienda
  (`assets/fondo_tienda.webp`), venta sugerida con botón
  "+ Agregar", teléfono continuo y pizarra del mismo tamaño
  (660 px), panel «Tu canasta» visible dentro del teléfono y el
  botón **A VENDER** que despierta al bot con la bienvenida. Al
  decir «eso es todo», «cuánto es» o «la cuenta», repite la lista
  con el total y pide confirmación; al confirmar entrega la
  receta y desea felices fiestas. «🛒 Limpiar carro» y
  «Confirmar compra» van debajo de los paneles, fuera del
  teléfono; limpiar deja el bot despierto para seguir agregando
  (sin botones de ejemplo ni de WhatsApp en la pantalla; el
  aviso de precios de referencia va al pie, fuera de la
  pizarra). La caja de escritura del teléfono es un área amplia
  donde se ve lo que se escribe.
- `agent/`: agente para ASI:One con el Chat Protocol (acuse
  inmediato y plazo de 15 s). El manejador es lógica pura local;
  el registro en Agentverse espera aprobación (dirección en blanco
  en `docs/trazabilidad/T05_agente.md`).
- `src/sazon/telemetria.py` y `scripts/`: registro local de tiempos
  en `logs/telemetria.jsonl` (solo hora, paso, milisegundos y modo
  —`reglas`, `modelo`, `respaldo` o `plantilla`—, más métricas del
  modelo si las hay; nunca el texto del cliente), `prueba_humo.py`
  con modelo falso y `evaluar_qa.py` con los 50 casos QA sin modelo
  real.
- `data/raw/`: catálogo de referencia (46 productos, 16 recetas,
  4 categorías). No editar a mano desde el código.
- `docs/trazabilidad/`: registro de cada tarea (T00, T01...), con las
  pruebas corridas y su salida real.
- `docs/registro_versiones.md`: hoja de versiones (v1, v2, v3… en
  blanco) para anotar cada publicación con su fecha y qué cambió.
- `verificacion/` (local, en `.gitignore`): informe y capturas del
  verificador P08 y re-verificación T12 (`informe_3.md`, 50/50 QA
  por pantalla y agente), con sus guiones reproducibles.

## Publicación (preparada, sin ejecutar)

Nada de esto se ha publicado todavía; cada paso espera aprobación.
El repo ya está en GitHub (`main` sigue a `origin/main`), pero hay
cambios locales sin commitear: el **paso 0** es revisarlos,
commitearlos y empujarlos. Antes de commitear, verifica que
`.env.example` no contenga valores reales de claves (debe quedar
vacío: `LLM_API_KEY=` sin valor) y que `.env` no se suba jamás.

**Pantalla en un enlace público sin login (gratis, a elegir):**

1. Commitear y empujar todo a GitHub (incluye `assets/` y
   `docs/capturas/`; `tests/` y `PROMPTS.md` no van por decisión
   previa en `.gitignore`, y `.env` jamás va a git).
2. Opción A, Streamlit Community Cloud: entrar a share.streamlit.io
   con GitHub, "New app", elegir este repo, la rama `main` y
   `app.py`; versión de Python 3.11 y, si se quiere el modo sin
   modelo, el secreto `SAZON_MODO_DEMO = "1"`. Deploy genera la URL
   pública `*.streamlit.app` sin login para quien la abre.
3. Opción B, Hugging Face Spaces: crear un Space con SDK Streamlit,
   subir el contenido del repo (con `app.py` como archivo principal)
   y la misma variable opcional; la URL es `*.hf.space`.
4. Verificar en el enlace: agente en oscuro por defecto, botón
   «A VENDER» bajo el título (al pulsarlo, la bienvenida del
   bot), teléfono continuo y pizarra del mismo tamaño, aviso
   "Precios de referencia de demostración." al pie y pizarra
   completa.

**Agente en ASI:One:** pasos exactos en `agent/README.md`
(semilla solo en `.env`, nunca cambiarla; arrancar el agente;
Connect -> Mailbox con Chat Protocol; perfil público). Al quedar
registrado, la dirección es `agent1q...` (hoy en blanco) y el
enlace directo `https://asi1.ai/ai/<handle>` una vez reclamado el
handle en el perfil de Agentverse.

## Nebius

Con `LLM_PROVIDER=nebius` en `.env`, el modelo corre en Nebius Token
Factory (`https://api.tokenfactory.nebius.com/v1`, variable
`NEBIUS_BASE_URL`); la clave va en `NEBIUS_API_KEY` y el id del
modelo en `NEBIUS_MODEL_ID` (sin valores en este repo). Modelo
configurado y probado por el usuario el 2026-12-19:
`Qwen/Qwen3-30B-A3B-Instruct-2507` (con Nebius activo, el modelo
interpreta cada pedido —solo entre candidatos, sin precios— y las
reglas quedan de respaldo; mediciones reales de prueba: pedido
claro 1.352 ms / 342+64 tokens, pedido ambiguo 1.485 ms /
235+98, frase al confirmar 807 ms / 118+26; precio de catálogo
no verificado en la fuente oficial). La única función que decide el proveedor es
`obtener_config` en `src/sazon/llm.py`; la llamada real vive en
`llamar_modelo` (mismo archivo) y la usan dos funciones visibles
para el cliente: interpretar segmentos dudosos del pedido y
escribir la frase amable de apertura al confirmar (descartada si
trae montos, dígitos, productos ajenos o pasa de 25 palabras; los
números siempre los pone el programa). Cada respuesta lleva una
insignia pequeña con modelo, latencia y tokens por segundo reales
de la llamada («reglas (sin modelo)» si no se llamó; «SIMULADO»
en modo demo). Para probarlo: pon `LLM_PROVIDER=nebius`,
`NEBIUS_MODEL_ID` y tu clave en `.env`, y escribe un pedido
ambiguo en el chat principal (p. ej. «quiero algo rico para el
seco») o confirma una compra: la insignia muestra los valores
reales y el consumo queda en tu panel de Nebius. Las mediciones
reales se hacen solo con aprobación expresa (ver
`docs/trazabilidad/T25_cierre.md`).

## English

### What this is

**Sazón Express** is a neighborhood-store ordering assistant for a
demo grocery shop, **SaborAndino** (prices in USD). A customer types
an order in natural language ("1 lb of rice, cumin and achiote"),
the system builds the cart, computes the exact total with the
wholesale ("mayoreo") rule, and gifts a recipe when the purchase is
confirmed. The program always computes every price. Interpretation
is rules-first: the model is only asked about segments the rules
cannot resolve, it may only choose among the candidates it is
given (no prices are sent), and its draft reply is accepted only
if it contains the exact program total.

### Try it in 30 seconds (for a judge)

```bash
pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

Expected test output: `225 passed, 1 skipped`. Screenshots of the
screen are in `docs/capturas/`.

On Windows/PowerShell the run command is still
`streamlit run app.py` (bare `run app.py` does not exist); open
http://localhost:8501. Optional no-model checks:
`python scripts/prueba_humo.py` and `python scripts/evaluar_qa.py`.

### Simulated vs real

- **Simulated (demo)**: catalog prices (reference prices, not a real
  store), the WhatsApp-style chat, and the store illustration
  background.
- **Real**: the pricing engine (`Decimal`, wholesale rule), cart and
  stock validation, recipe choice with a fixed tie-break, the
  rules-first interpreter (intent classification, templates,
  word/number fallback) and local telemetry.
- The AI model is supported through `.env` (`LLM_*` variables).
  Live calls ran only in counted, approved batches on 2026-12-18:
  one interpretation + redaction with `sensenova-6.8-flash` (T03);
  the light model measured in T11 (example order resolved by the
  rules with zero model calls, ~4 ms; an impossible segment answered
  in 2.6 s median, 5/5); and the 50 QA cases through the agent
  passed the formal criteria 50/50 with the model enabled too
  (only 3 cases called the model, max 3,334 ms; T12 addendum).
  Tests otherwise use a fake model, the demo mode
  (`SAZON_MODO_DEMO=1`) forces the no-AI path, and the ASI:One agent
  is built and tested locally but **not yet registered** (address
  still blank).

### Nebius

With `LLM_PROVIDER=nebius` in `.env`, the model runs on Nebius
Token Factory (`https://api.tokenfactory.nebius.com/v1`, variable
`NEBIUS_BASE_URL`); the key lives in `NEBIUS_API_KEY` and the
model id in `NEBIUS_MODEL_ID` (no values in this repo). Model
configured and tested by the user on 2026-12-19:
`Qwen/Qwen3-30B-A3B-Instruct-2507` (with Nebius active, the
model interprets every order —only among candidates, no prices—
and the rules remain as fallback; real probe measurements:
clear order 1,352 ms / 342+64 tokens, ambiguous order 1,485 ms /
235+98, confirmation line 807 ms / 118+26; catalog price not
verified against the official source). The only function that decides the provider is
`obtener_config` in `src/sazon/llm.py`; the real call lives in
`llamar_modelo` (same file) and backs two customer-visible
functions: interpreting doubtful order segments and writing the
friendly opening line at confirmation (discarded if it carries
amounts, digits, foreign products, or >25 words; numbers always
come from the program). Every reply carries a small badge with
the call's real model, latency and tokens per second ("rules (no
model)" when not called; "SIMULATED" in demo mode). To try it:
set `LLM_PROVIDER=nebius`, `NEBIUS_MODEL_ID` and your key in
`.env`, then type an ambiguous order in the main chat or confirm
a purchase — the badge shows real values and usage lands in your
Nebius panel. Real measurements run only with explicit approval
(see `docs/trazabilidad/T25_cierre.md`). The ASI:One agent is
built but **not yet registered** (address blank); the published
screen link is likewise blank until deployed.

### Not tested yet

- Repeated live calls at scale (only the counted, approved batches
  above ran; the `@live` test stays skipped by default).
- The screen on a real phone browser and the agent registered on
  Agentverse (steps in `agent/README.md`).
- Independent verification P10 (a different AI than the one that
  built and re-verified this code) is still pending, so semantic
  equivalence of the 50 QA answers is not independently guaranteed,
  although they pass the formal criteria (catalog/calculated prices
  only, nothing from `no_debe`) by both entry points, with and
  without the model. Details in T06, T11 and T12.
