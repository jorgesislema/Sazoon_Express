# T26 - Corrida real con Qwen en Nebius (P13): Parte 1 hecha, Parte 2 pendiente de «approved»

- Fecha: 2026-12-19
- Verificador: IA Muse Ember 1.1 — **la misma que construyó el sistema** (riesgo asentado abajo; no es la P10 independiente)
- Prompt usado: P13 completo del usuario (auditoría del chat + corrida real con Qwen + evidencia del consumo, con regla de honestidad y tope aprobado antes de la primera llamada)
- Informe completo: `verificacion/informe_4.md` · Capturas: `verificacion/capturas/p13_*.png` · Evidencia Nebius: `verificacion/evidencia_nebius/` (pendiente del usuario)

## 1. Objetivo
Auditar el chat como un cliente real, medir la corrida real con Qwen/Qwen3-30B-A3B-Instruct-2507 en Nebius (50 QA + 10 hostiles + 10 recorridos, con tope aprobado) y dejar evidencia del consumo visto en el panel.

## 2. Que se hizo
- Leídos T25, T03 y README; suite al empezar: **220 passed, 1 skipped**.
- Sin tocar `src/`, `app.py`, `agent/` ni `data/` (rol verificador): auditoría Parte 1 en modo demo (`SAZON_MODO_DEMO=1`, cero llamadas reales) con Playwright/Chrome — recorridos ES/EN con el orden del cierre verificado en el DOM, claro/oscuro, celular 390/escritorio 1280, ambiguos, precio/mayoreo (9–12 comino exactos), stock, alergia, inexistente, hostiles (manipulación, −3, descuento, 2000 caracteres, emojis, 999999, mayúsculas, mezcla EN/ES), insignia («SIMULADO · reglas (sin modelo)» en demo) y agente local con plazo 0 (ES/EN con receta e insignia final).
- Fallas asentadas en el informe (para P14, sin arreglar ahora): retiro en inglés no encuentra el producto («remove cumin»); dos ambiguos agregan sin pedido claro («algo rico para el seco» → achiote; «dame un poco de todo» → aliño); solo emojis responde error de producto; «precio del pavo» responde genérico.
- Parte 2 **ejecutada tras «approved»** (tope 80, corte duro contado en el programa): **48 llamadas reales, 0 fallidas**, 8.066 tokens de entrada + 1.678 de salida. Los 50 QA pasan el criterio formal (a–e) por la ruta del agente; 9 usaron el modelo (mediana 1.763 ms) y 41 salieron por plantilla/reglas; 0 cayeron a respaldo. Hostiles nuevas: 10/10 formales, con 3 sobregiros de comportamiento (menú, correo y JSON agregan productos no pedidos). Recorridos: 9/10 confirmaron; R9-EN no confirmó («give me 3» no se entendió); R2/R3/R8 sobregregaron frente a lo esperado en demo y R7/R10 difieren en cantidad. Datos por caso sin texto del cliente en `verificacion/corrida_p13.json`. Costo en $: **NO VERIFICADO** (falta el precio oficial que lea el usuario; la cuenta quedó escrita en el informe).
- Parte 3 (capturas 0/1/2 del panel y de la insignia real) queda pendiente del usuario: la 0 «antes» ya no podrá ser literal, así que la comparación será programa vs. panel acumulado del día, sin forzarla.
- Este archivo y su fila en el índice. Informe en `verificacion/informe_4.md` (fuera de git, con el resto de `verificacion/`).

## 3. Decisiones y suposiciones
1. **Riesgo de independencia:** el verificador es la misma IA que construyó (Muse Ember 1.1); por eso el veredicto es «LISTO CON RIESGOS» y la P10 de otra IA sigue pendiente (T10). Esta pasada no sustituye esa verificación.
2. La auditoría visual corrió con el servidor en modo demo a propósito (Parte 1 es «sin llamadas reales»): la insignia leída en capturas es «SIMULADO», y los valores reales de modelo ya medidos quedaron asentados en T25 como antecedente, no como resultado de esta corrida.
3. La lista de mejoras y las 3 fallas se entregan tal cual para P14; el verificador no editó código.

## 4. Pruebas
| Prueba | Resultado |
|---|---|
| Suite al empezar (`python -m pytest -q`) | PASA (220 passed, 1 skipped) |
| Parte 1 — recorrida ES/EN, claro/oscuro, celular/escritorio, ambiguos, hostiles, insignia (demo) | PASA con 3 fallas menores asentadas (retiro EN, 2 ambiguos, emojis) |
| Parte 2 — corrida real Qwen (50 QA + 10 hostiles + 10 recorridos) | PASA lo formal (50/50 QA; 48 llamadas, 0 fallidas, 9.744 tokens) con fallas de comportamiento asentadas (sobregiros del cerebro en ambiguos, 2 pasos EN) |
| Parte 3 — capturas del panel antes/después e insignia real | **NO VERIFICADO** (las hace el usuario; carpeta lista) |
