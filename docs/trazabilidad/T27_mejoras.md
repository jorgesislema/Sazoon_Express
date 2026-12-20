# T27 - Mejoras tras la corrida real (P14)

- Fecha: 2026-12-19 (noche, víspera del cierre 2026-12-20 02:59 Quito)
- Quien lo hizo: IA Muse Ember 1.1 (constructora; entrada: `verificacion/informe_4.md` de P13)
- Prompt usado: P14 del usuario («arreglar solo lo que la lista marque como FALLA o de impacto alto; una mejora por vez; suite completa después de cada una; sin llamadas reales al modelo») + «podemos corregir de nuestro lado esos errores».

## Mejoras (antes / después / prueba)

| # | Antes (P13) | Después (P14) | Prueba |
|---|---|---|---|
| 1 | «remove cumin» no retiraba: «I couldn't find…»; «two» tras la descripción EN no sumaba | `candidatos_desde_texto` traduce las palabras de producto EN→catálogo (cumin→comino, cinnamon→canela) y «give me 3» acepta la oferta en inglés | `test_retiro_y_aceptacion_en_ingles`; suite verde |
| 2 | Ambiguos agregaban sin pedido («algo rico para el seco» → achiote; «dame un poco de todo» → aliño; H2/H4/H8 del cerebro agregaban menú/correo/JSON) | Guarda en `_analizar_reglas`: un segmento solo elige producto si hay intención de compra (verbo, dígito, frase corta o contexto de orden) **y** el nombre coincide de verdad (o corrección hacia ese nombre); si no, queda dudoso **sin candidatos** (ni reglas ni el cerebro pueden agregar desde ahí). En modo cerebro, además: productos distintos ≤ segmentos y cantidades topadas a lo pedido por segmento, con respaldo a reglas si se pasa | `test_ambiguos_sin_pedido_claro_no_agregan_nada`; `test_cerebro_nebius_topa_cantidades_y_productos_por_segmento`; pedidos legítimos intactos (comimo→comino, aros→arroz, «un litro de crema» x1, orden larga con «y») |
| 3 | Solo emojis → «No encontré ese producto…» | Texto que se normaliza a vacío se clasifica `vacio` y responde «Escribe qué necesitas y te lo armo» | `test_solo_emojis_pide_texto_y_precio_inexistente_da_error_fijo` |
| 4 | «Precio del pavo» → genérico | La rama de precio responde el error fijo localizado cuando el producto no existe (sin inventar precio) | misma prueba anterior |
| 5 | Disponibilidad listaba 3 presentaciones (ajo) | Máximo 2, solo cuyo nombre trae la primera palabra buscada | `test_disponibilidad_lista_como_mucho_dos_presentaciones` |
| 6 | (nota P13) El agente es sin estado entre mensajes | Sin cambio de código: queda asentado para el perfil público (T25 D1) | — |

Sin llamadas reales al modelo en P14 (todo con falsos/plazo 0): gasto cero. No se tocaron `data/`, totales ni mayoreo.

## Pruebas

| Prueba | Resultado |
|---|---|
| Suite tras la tanda 1 (traducción EN, vacio, precio, disponibilidad, «give me») | PASA |
| Suite tras la tanda 2 (guarda de análisis + topes del cerebro) | PASA (225 passed, 1 skipped en total) |
| Repetición de los casos fallidos con modelo real | PASA tras «approved» (tope 10 llamadas, corte duro contado): R2 $4.67 ✓, R3/R8 $1.20 ✓, R6-EN retira ✓, R7-EN suma canela x2 ✓, R9-EN confirma $1.80 ✓ (0 llamadas), H4 sin items ✓; H2 aún agregaba aliño por el descriptor «completo» y tras exigir el sustantivo principal del nombre quedó sin items ✓ (1 llamada, 990 ms). Total re-corrida: 10 llamadas, 1.703+323 tokens, 0 fallidas. Comparación contra el panel: pendiente del usuario (capturas 1/2) |

Salida real de la suite:

```
225 passed, 1 skipped
```
