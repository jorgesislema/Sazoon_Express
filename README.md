# Sazón Express

Tienda de barrio **SaborAndino** (moneda: USD) con un agente que atiende
pedidos en lenguaje natural, calcula el total exacto y regala una receta
al confirmar la compra.

Estado actual: **P01 a P04: núcleo de datos, precios, receta, flujo
de compra, interpretación del pedido con modelo gratuito y respaldo
sin IA, y pantalla Streamlit** con chat estilo WhatsApp y pizarra de
precios. El programa calcula todos los precios; un modelo de IA
nunca suma ni inventa montos. Los precios del catálogo son de
referencia para demostración. La llamada real al modelo **no se ha
corrido** (queda apagada en las pruebas y en el modo demostración).

## Cómo probar en 30 segundos

Requisitos: Python 3.11 o superior. El núcleo usa solo la biblioteca
estándar; Streamlit se necesita para la pantalla y `pytest` para las
pruebas.

```bash
pip install -r requirements.txt
python -m pytest -q
streamlit run app.py
```

Salida esperada de las pruebas: `97 passed, 1 skipped` (la saltada
es la llamada real al modelo, apagada salvo aprobación expresa).
Las capturas de la pantalla están en `docs/capturas/`.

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
  estándar) con configuración desde `.env` y métricas reales o
  `None` si el proveedor no las entrega.
- `src/sazon/interprete.py`: `interpretar_pedido` (JSON validado
  contra el catálogo o respaldo por palabras y números),
  `responder_plantilla`, `atender_mensaje` y `redactar_respuesta`
  verificada contra el total exacto, con plantilla fija de respaldo.
- `app.py` y `src/sazon/ui/`: pantalla Streamlit con chat estilo
  WhatsApp y pizarra de precios (oscuro por defecto para escenario,
  claro con `APP_THEME_DEFAULT=light`; español/inglés).
  Lógica pura en `ui/logica.py` y estilos en `ui/estilos.py`;
  iconos solo los de presentación necesarios en el frontend
  (bandera, avatar y el emoji que trae el dato de cada categoría),
  ninguno en la lógica. Incluye fondo ilustrado de la tienda
  (`assets/fondo_tienda.webp`), venta sugerida con botón
  "+ Agregar" y envío del pedido por WhatsApp (`wa.me`).
- `agent/`: agente para ASI:One con el Chat Protocol (acuse
  inmediato y plazo de 15 s). El manejador es lógica pura local;
  el registro en Agentverse espera aprobación (dirección en blanco
  en `docs/trazabilidad/T05_agente.md`).
- `data/raw/`: catálogo de referencia (46 productos, 16 recetas,
  4 categorías). No editar a mano desde el código.
- `docs/trazabilidad/`: registro de cada tarea (T00, T01...), con las
  pruebas corridas y su salida real.

## Qué falta

Telemetría y evaluación (P06) y publicación (P07). La pantalla y el
agente están construidos y probados en local; las capturas esperan
la aprobación del usuario y el agente espera aprobación para
registrarse. Tampoco se ha hecho la llamada real al modelo: está
apagada y requiere aprobación expresa.
