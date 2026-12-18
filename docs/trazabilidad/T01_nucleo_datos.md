# T01 - Núcleo de datos y precios (P01)

- Fecha y hora inicio / fin: 2026-12-18
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1
- Prompt usado: P01 de `PROMPTS.md`

## 1. Objetivo
Módulo en Python que carga los JSON de `data/raw/` y calcula el carrito y los totales, con la regla de mayoreo a `Decimal` exacto.

## 2. Que se hizo
- `src/sazon/__init__.py`: exportaciones del núcleo.
- `src/sazon/datos.py`: `cargar_catalogo`, `buscar_producto`, `formato_dinero`, mensajes fijos `ERR_PRODUCTO`, `ERR_CANTIDAD`, `ERR_STOCK`.
- `src/sazon/carrito.py`: `precio_linea`, `agregar`, `quitar`, `resumen`, `crear_carrito`.
- `requirements.txt`: solo `pytest` (el núcleo usa la biblioteca estándar).
- `README.md`: uso rápido y cómo correr las pruebas.
- `tests/test_precios.py`: 21 pruebas con los precios reales.
- `tests/conftest.py`: agrega `src/` a la ruta de importación.
- Este archivo y la fila T01 en `docs/trazabilidad/README.md`.

## 3. Decisiones y suposiciones
1. **Precios exactos desde el JSON.** Los JSON guardan precios como números; al cargarlos con Python quedan como `float` binario aproximado. Mejora aplicada: `json.load(..., parse_float=Decimal)` para que `$0.60` llegue como `Decimal("0.6")` exacto. Una prueba lo verifica en los 46 productos.
2. **`agregar` no recibe catálogo en la firma de P01, pero validar existencia y stock lo exige.** Solución sin romper la firma: el tipo `Carrito` lleva su catálogo asociado (`crear_carrito(catalogo)`), y `agregar` acepta además un parámetro opcional `catalogo`. Un diccionario simple con catálogo explícito se convierte en `Carrito`; un diccionario sin catálogo se conserva tal cual, sin validación posible (queda anotado en el código).
3. **`agregar` suma** a la cantidad ya presente y valida el stock acumulado. Devuelve siempre un carrito nuevo; el recibido no se modifica (hay prueba).
4. **`quitar` un producto ausente** devuelve una copia igual, sin error. P01 no define ese caso; se deja documentado y probado.
5. **`resumen` no valida stock** (eso ocurre en `agregar`); sí valida existencia del producto y cantidad, vía `precio_linea`.
6. **Comino real verificado:** esp_001 vale $0.60 por unidad y $5.00 el paquete de 10, igual que el ejemplo de P01. Las tres cantidades obligatorias (4, 10 y 12) se prueban con esos valores reales.
7. **Integridad al cargar:** `cargar_catalogo` rechaza ids repetidos o referencias rotas (categorías, productos, recetas, `combina_con`) con mensaje claro en español. Con los datos actuales no falla nada: 46 productos, 16 recetas y 4 categorías cargan y enlazan bien.
8. **Sin iconos en el código:** ningún archivo `.py` nuevo contiene emojis ni símbolos de icono (verificado con un guion de búsqueda). El campo `emoji` de `categorias.json` es dato de origen y no se tocó. PREGUNTAR AL USUARIO: P04 pide mostrar ese emoji en pantalla ("{emoji} {nombre}"), lo que choca con la instrucción "sin iconos en el código". Antes de P04 hay que decidir si en la pantalla se omite o se muestra solo el que viene del dato.
9. **Ortografía:** los archivos nuevos se escribieron y revisaron con tildes correctas y comentarios en español. En archivos previos (`PROMPTS.md`, T00) se ven faltas de tilde ("Despues", "nucleo", "catalogo"); no se corrigieron porque la regla de PROMPTS.md manda trabajar solo en el alcance de P01 y ese archivo no va a git. PREGUNTAR AL USUARIO si se quiere una tarea aparte de limpieza ortográfica de los documentos previos.

## 4. Pruebas
| Prueba | Comando | Resultado (PASA / FALLA / NO VERIFICADO) |
|---|---|---|
| Pruebas de precios, carrito, búsqueda e integridad | `python -m pytest -q` | PASA |

Salida real del comando (sin `tests/test_flujo.py` todavía; la corrida completa posterior, ya con T02, da 33):

```
.....................                                                    [100%]
21 passed in 1.48s
```

Verificación extra corrida en esta tarea: un guion que busca emojis o símbolos de icono en todos los `.py` devolvió "ninguno", y un ejemplo mínimo con el comino (12 fundas) imprimió `$6.20`.

## 5. Que NO se hizo o quedo pendiente
- Sin pantalla, sin modelo de IA y sin redacción (eso es P03 y P04).
- Las pruebas viven en `tests/`, que está en `.gitignore` por pedido previo: quedan locales, no se suben a git.

## 6. Como seguir (para la siguiente persona)
1. Lee este archivo.
2. Corre: `python -m pytest -q`
3. Siguiente tarea: T02 (hecha en esta misma sesión; ver `T02_flujo_receta.md`) y luego P03.

## 7. Riesgos
- Gasto: ninguno (sin llamadas de red ni cuentas).
- Claves: ninguna escrita en código ni en bitácoras.
- Datos: los JSON de `data/raw/` no se editaron.
- Plazo del concurso: cierra el sábado 2026-12-19 23:59 hora del Pacífico.
