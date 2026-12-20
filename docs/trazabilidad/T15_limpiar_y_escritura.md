# T15 - Limpiar sin bloquear, botones fuera del teléfono y caja de escritura visible

- Fecha y hora inicio / fin: 2026-12-19
- Quien lo hizo (persona o IA y modelo): IA Muse Ember 1.1 (la constructora)
- Prompt usado: pedido directo del usuario en el chat (al agregar se ve solo el producto y el precio; al limpiar el carro el botón agregar se bloquea; sacar del teléfono los botones de limpiar carro y confirmar compra; la parte para escribir como en el teléfono, que se vea lo que se escribe).

## 1. Objetivo
Corregir el bloqueo tras limpiar, sacar dos botones del teléfono y hacer visible la escritura, con un solo clic por producto en la pizarra.

## 2. Que se hizo
- `app.py`: «Limpiar carro» ya no apaga el bot (`empezar_venta` con bienvenida, `vendedor_activo` sigue encendido): tras limpiar se puede agregar de inmediato sin pulsar A VENDER otra vez.
- `app.py`: «🛒 Limpiar carro» y «Confirmar compra» salen del teléfono a una fila debajo de los paneles (la primera columna, alineada bajo el teléfono); el alto del historial se reparte sin esa fila.
- `app.py`: un clic en «+ Agregar» de la pizarra agrega una vez; con el producto en la canasta el botón queda «✓ Agregado» deshabilitado (para más cantidad se escribe en el chat: «2 fundas de comino»; al limpiar se reactiva). Las sugerencias dentro del teléfono ya desaparecían al agregar (verificado en Chrome) y se mantiene.
- `src/sazon/ui/logica.py`: la burbuja al agregar es corta — producto, su precio y total (`mensaje_agregado_al_carrito` con `producto_id`); la lista que suma sigue visible en el panel «Tu canasta».
- `app.py` + `src/sazon/ui/estilos.py`: la entrada del teléfono pasa a área de texto (`st.text_area`, alto 62) con letra de 1rem y bordes redondeados: se ve lo que se escribe, en varios renglones, en ambos temas. El buscador de la pizarra también sube a 1rem. El texto de «+ Agregar»/«✓ Agregado» no se trunca (letra menor y sin corte de línea).
- `tests/test_ui_logica.py`: burbuja corta, botón consumido («✓ Agregado» deshabilitado), limpiar deja el bot despierto y reactiva Agregar (flujo completo con AppTest ya usa `text_area`).
- Este archivo, su fila en `docs/trazabilidad/README.md` y el ajuste del README.

## 3. Decisiones y suposiciones
1. **Interpretación de «agrega con todo el botón / lo vuelve a hacer»:** un clic = una unidad; el botón se consume («✓ Agregado») en vez de sumar en cada clic. La cantidad mayor se pide escribiendo.
2. **«Saca del teléfono» = fuera del marco, no eliminados:** los botones quedan debajo de los paneles, alineados bajo el teléfono, como pidió el mensaje anterior para «Limpiar carro».
3. **Escribir en varias líneas:** en el área de texto la tecla Enter hace salto de línea (como en el teléfono); se envía con el botón Enviar.

## 4. Pruebas
| Prueba | Comando | Resultado |
|---|---|---|
| Lógica de UI y pantalla AppTest | `python -m pytest tests/test_ui_logica.py -q` | PASA (59) |
| Suite completa | `python -m pytest -q` | PASA (186, 1 saltada) |
| Visual con Chrome real (Playwright, servidor local en modo demo) | escribir en la caja; «+ Agregar»; «Limpiar carro» y volver a agregar | PASA: texto tecleado visible a 16 px en el área; burbuja «Agregado: … $X / Total»; botón «✓ Agregado» deshabilitado; «Limpiar carro» fuera del teléfono (arriba ≥ fondo del teléfono, ambos paneles 660 px); tras limpiar, «+ Agregar» habilitado y la bienvenida visible |

Salida real de la suite:

```
186 passed, 1 skipped
```
