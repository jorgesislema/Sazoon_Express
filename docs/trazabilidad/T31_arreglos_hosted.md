# T31 - Arreglos vistos en el agente hosted real (P18)

- Fecha: 2026-12-20
- Quien lo hizo: IA Muse Ember 1.1 (constructora)
- Prompt usado: P18 completo del usuario (casos reales del chat hosted del 2026-12-20 15:53 y 16:11, sin modelo/falseo para las pruebas, regenerar paquetes con el script, runtime Python 3.10 del SDK ua-0.4.12).

## Antes / después / prueba

| # | Antes (caso real) | Después (P18) | Prueba |
|---|---|---|---|
| 1 | El `$` salía como fórmula matemática en Agentverse/ASI:One (`1.80Total:1.80…` pegado y en cursiva) | Solo en el canal del agente, cada `$` va escapado `\$` al cerrar la respuesta; la pantalla no cambió. Si en ASI:One el escape se ve raro, el usuario lo dirá y se cambia a `USD 1.80` | `test_respuesta_del_agente_escapa_el_signo_dinero` (ningún `$` sin escapar en la respuesta del agente) |
| 2 | «3 kilos de arroz blanco tres litros de leche 2 de crema…» solo traía el arroz y callaba lo demás | Nada se pierde en silencio: lo no entendido se nombra en una línea («No entendí: 5 libras de fideo.» / lista P16) | `test_caso_extra_arroz_leche_crema_y_fideo_no_tenemos` |
| 3 | Sin comas no separaba («…arroz blanco tres litros…» era un solo segmento) | `_separar_por_cantidades` corta antes de cada cantidad (dígito o palabra) que abre un producto nuevo, salvo tras verbos de orden/conjunciones | Casos 1 y extra de abajo, con plazo 0 |
| 4 | «tres litros»/«medio kilo» no se entendían como cantidad | Cantidades en palabras ya existentes + `medio/media/half` = 0,5 **solo** si la presentación es por peso/volumen; si no, se pregunta una vez y no se agrega (`medio comino` pregunta; `medio litro de leche` suma 1) | `test_medio_solo_en_peso_volumen_si_no_pregunta` |
| 5 | «3 kilos» salía como 3 libras en silencio | Conversión explícita en una línea: «3 kg = 1 x Saco 2 kg + 3 x Libra (454 g)» (presentaciones kg primero, resto a libras redondeando hacia arriba; nunca kilos→libras mudo). Total del programa $10.80 en el caso completo | `test_tres_kilos_se_convierten_y_no_se_pierde_nada` |
| 6 | Duda de unidad/presentación: agregaba igual | Pregunta única localizada («¿Cuánto de X pedías en total?») y ese producto no se agrega hasta la respuesta | misma prueba de «medio comino» |
| 7 | Caso extra con Nebius: «7 x Arroz blanco» (debía ser 4), leche perdida, fideo sin avisar | Con reglas (y con el cerebro acotado de P14): **4 arroz, 1 leche, 1 crema, fideo en «No entendí»**, total $4.60 en plazo 0 | `test_caso_extra_arroz_leche_crema_y_fideo_no_tenemos` (fideo no existe en el catálogo: verificado por búsqueda vacía) |
| 8 | Runtime hosted Python 3.10 sin verificar | Todo `src/`, `agent/`, `hosted/` y `hosted_single/` compila con `py -3.10` (prueba en la suite; se salta solo si la máquina no tiene el lanzador) | `test_todo_compila_con_python_3_10` |

## Decisiones y límites

- La conversión en volumen con presentación menor que 1 litro (envase de crema de 200 ml) cuenta envases pedidos, no quintuplica: «un litro de crema de leche» son 1 envase en la canasta (caso extra de P18), no 5. Con presentación de 1 litro o más sí hay conversión con su línea.
- «Medio» como respuesta a «¿Cuánto vas a querer?» en un producto por peso se redondea a 1 unidad de su presentación.
- El escape `\$` es solo del canal del agente (`agent/manejador.py`, al cerrar cada respuesta); la pantalla Streamlit sigue mostrando `$` normal. Si ASI:One lo muestra feo, el cambio a `USD 1.80` queda como siguiente paso del usuario.
- Sin llamadas reales en esta tarea (modelo falso/plazo 0 en las pruebas nuevas); el cerebro sigue con sus topes de P14/P16.

## Paquetes regenerados

- `scripts/build_hosted.py` regeneró `hosted/` (16 archivos) y `hosted_single/agent.py` (**319,9 KB: pasa de 300 KB**, se conserva también la versión de 16, como ya avisaba el script).
- Pruebas del paquete single en entorno limpio siguen verdes dentro de la suite.

## Pruebas

| Prueba | Resultado |
|---|---|
| Suite completa tras los arreglos | **253 passed, 1 skipped** |
| Casos reales de P18 con plazo 0 (kilos/leche/crema; caso extra con fideo) | PASA (totales $10.80 y $4.60 recalculados por el programa) |
| Escape `$` solo en el agente | PASA (`test_respuesta_del_agente_escapa_el_signo_dinero`) |
| Compilación Python 3.10 de todo el árbol | PASA (`test_todo_compila_con_python_3_10`) |

## Pasos para el usuario (actualizar el hosted)

1. Apaga el agente hosted con **Stop Agent** (solo mientras copias el archivo).
2. Pega el nuevo contenido de `hosted_single/agent.py` en el `agent.py` de tu Hosted Agent (reemplaza todo).
3. Pulsa **Ctrl + S** (o el guardar que muestre el editor).
4. Pulsa **Start Agent**.
5. Prueba el mismo mensaje: `dame 3 kilos de arroz blanco tres litros de leche 2 de crema de leche` — debe venir la conversión en una línea, los tres productos y ningún `$` sin escapar.
