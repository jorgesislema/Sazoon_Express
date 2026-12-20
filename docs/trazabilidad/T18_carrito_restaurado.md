# T18 - Carrito restaurado: la pantalla ya no se cae con TypeError

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: reporte del usuario en el chat con el traceback completo («TypeError: El carrito debe ser un Carrito o un diccionario de id a cantidad», en `app.py` → `lineas_canasta` → `resumen` → `_items_de`).

## 1. Objetivo
Que una sesión restaurada (carrito guardado por otra versión del código) nunca rompa la pantalla con ese TypeError.

## 2. Que se hizo
- Diagnóstico: `resumen`/`contar_items`/`ids_en_carrito` solo aceptaban la clase `Carrito` vigente o un diccionario simple. Una sesión restaurada tras recargar el código (pestaña abierta mientras cambia el código) trae una instancia de la clase anterior — mismo aspecto, otra identidad de clase — y el diccionario serializado `{"items": {...}, "catalogo": ...}` se interpretaba como ítems con claves «items»/«catalogo», producto inexistente. Ambos reproducidos antes del arreglo.
- `src/sazon/carrito.py`: nuevo `items_de_carrito` con aceptación por forma (atributo `items` dict o diccionario serializado); `_items_de` delega en él y conserva el `TypeError` original ante tipos irreconocibles. `_catalogo_efectivo` y `_nuevo_carrito` también reconocen la forma restaurada (agregar sobre ella devuelve un `Carrito` vigente).
- `src/sazon/recetas.py`: `ids_en_carrito` usa `items_de_carrito`.
- `src/sazon/ui/logica.py`: `contar_items` cuenta sobre la forma aceptada (0 ante basura) y nuevo `normalizar_carrito(catalogo, carrito)`: si ya es un `Carrito` vigente lo deja igual; si viene restaurado rescata los ítems válidos (del catálogo, cantidad entera ≥ 1) y descarta el resto; ante basura devuelve carrito vacío.
- `app.py`: al arrancar cada corrida, `st.session_state.carrito = normalizar_carrito(...)`, así la página nunca llega a `lineas_canasta` con una forma vieja.
- Pruebas: formas restauradas en `test_precios.py`, `normalizar_carrito`/`contar_items` en `test_ui_logica.py` y pantalla completa con `AppTest` inyectando un carrito serializado y luego basura en la sesión (sin excepción, carrito rescatado o vacío).
- Este archivo, su fila en el índice y el conteo del README (196).

## 3. Decisiones y suposiciones
1. El contrato estricto se mantiene para tipos ajenos (un texto, un número): siguen dando `TypeError` en el núcleo; la tolerancia es solo ante las formas que una sesión restaurada realmente produce.
2. Al normalizar se descartan productos fuera del catálogo y cantidades no enteras o menores que 1, para que `resumen` nunca falle por un residuo de la sesión anterior.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Reproducción previa al arreglo | guion con clase imitación de `Carrito` y diccionario serializado contra `resumen` | TypeError / producto inexistente (antes); total $1.20 en ambos tras el arreglo |
| Suite completa | `python -m pytest -q` | PASA (196, 1 saltada) |

Salida real de la suite:

```
196 passed, 1 skipped
```
