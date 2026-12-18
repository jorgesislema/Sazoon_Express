# T00 - Auditoria inicial del repo

- Fecha: 2026-12-18
- Quien: Kiro (asistente), solo lectura de datos y creacion de archivos base
- Prompt usado: ninguno

## 1. Objetivo
Revisar que hay en el repo y dejar la base para que otras IAs construyan por tareas.

## 2. Estado encontrado
- Repo git sin commits. Rama `main`.
- Solo existe la carpeta `data/raw/` con 3 archivos JSON (tienda "SaborAndino", USD, actualizado 2026-12-18):
  - `categorias.json`: 4 categorias (especias 18 productos, viveres 10, carnes 10, lacteos 8), con campo `orden`.
  - `productos.json`: campos id, nombre, categoria, presentacion, descripcion, precio_unitario, precio_mayor, cantidad_mayor, stock, alergenos, tags, fiestas, recetas.
  - `recetas.json`: recetas rec_001 a rec_016, con ingredientes_tienda, extras_tienda, extras_casa, pasos, combina_con.
- No hay codigo, ni `requirements`, ni README.

### Revision de `qa_dataset.json` (agregado por el usuario, 2026-12-18 16:22)
- 50 casos, el campo `total` dice 50: coincide. Sin ids repetidos.
- Todos los `productos_ids` existen en `productos.json`. Las categorias y las recetas tambien apuntan solo a ids existentes. Todos los productos tienen categoria.
- Revision de precios: los precios citados coinciden con el catalogo o son sumas y multiplicaciones correctas (revisados qa_036 = $20.54 y qa_050 = $4.95, ambos suman bien).
- Detalle menor: en qa_038 y qa_050 la respuesta nombra achiote y caldo, pero esos ids no estan en `productos_ids` (esp_006, esp_009). No bloquea; el codigo no debe depender de esa lista para validar precios.
- Los tipos incluyen casos trampa (mayoreo_trampa, comparar_trampa, no_existe, alergia). Sirven como prueba de P06.
- Revision hecha con un script de lectura; no se cambio ningun dato.

## 3. Archivos creados en esta tarea
- `.gitignore` (incluye `prompts/`, `PROMPTS.md` y `tests/`, por pedido del usuario)
- `.env.example` (solo nombres, sin valores)
- `PROMPTS.md` (prompts para las IAs constructoras; NO va a git)
- `docs/trazabilidad/README.md`, `_PLANTILLA.md`, este archivo

## 4. Cosas a vigilar
- Los JSON usan tildes y ñ (por ejemplo la clave de fiesta `año_nuevo`). Leer siempre con UTF-8.
- La regla de mayoreo del JSON: `precio_mayor` es el TOTAL del paquete de `cantidad_mayor` unidades.
- `extras_casa` son ingredientes de la cocina del cliente. Nunca llevan precio.
- `tests/` esta en `.gitignore`: las pruebas quedan locales. Si el concurso pide verlas, hay que quitar esa linea.

## 5. Pruebas
NO VERIFICADO: no hay codigo todavia.

## 6. Como seguir
1. Lee `PROMPTS.md` (en la raiz, no esta en git).
2. Ejecuta el prompt P01.
3. Copia `_PLANTILLA.md` como `T01_nucleo_datos.md` y llenalo.

## 7. Riesgos
Plazo del concurso: cierra el sabado 2026-12-19 23:59 hora del Pacifico (domingo 02:59 hora de Quito).
