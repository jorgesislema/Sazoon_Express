"""Manejador local del agente (P05): del texto del chat a la respuesta.

Puerta fina, sin lógica de negocio propia: interpreta el pedido con
el núcleo de P03, arma el carrito con P01, calcula el total y la
receta con P02, y responde en un solo mensaje. El plazo duro es de
15 segundos; pasado o ante cualquier fallo del modelo, manda el
respaldo sin IA.

Sin estado entre mensajes: cada mensaje es un pedido nuevo. El
protocolo (acuse, sobres, sesión) vive en ``agent.py``; aquí solo
entra texto y sale texto, así se prueba localmente sin red.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from decimal import Decimal

from sazon.carrito import crear_carrito, resumen
from sazon.datos import ERR_PRODUCTO, Catalogo, mensaje_error_localizado, normalizar
from sazon.flujo import TITULOS, confirmar_compra, texto_insignia_modelo
from sazon.interprete import (
    MENSAJE_BIENVENIDA,
    armar_carrito,
    atender_mensaje,
    extraer_pregunta_uso,
    formatear_aviso_similar,
    formatear_correcciones,
    redactar_plantilla,
    redactar_respuesta_detallada,
    responder_plantilla,
)
from sazon.ui.logica import (
    es_lista,
    formatear_pregunta_cantidad,
    procesar_lista,
    procesar_texto,
)

PLAZO_DEFAULT_SEGUNDOS = 12.0

# Palabras típicas de un pedido en inglés, para elegir el idioma si
# el llamador no lo indica. Con una sola coincidencia no basta.
_PALABRAS_INGLES = {
    "the",
    "please",
    "order",
    "want",
    "need",
    "how",
    "much",
    "price",
    "buy",
    "rice",
    "cumin",
}

_NO_ENTENDIDO = {
    "es": "No encontré: ",
    "en": "I couldn't find: ",
}


@dataclass
class ResultadoAgente:
    """La respuesta lista para enviar por el protocolo de chat."""

    respuesta: str
    modo: str = "plantilla"  # reglas | modelo | respaldo | plantilla
    metricas: dict | None = None
    tiempo_ms: float = 0.0
    items: list[dict] = field(default_factory=list)
    total: Decimal | None = None
    receta_id: str | None = None
    no_entendidos: list[str] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)
    avisos_similares: list[dict] = field(default_factory=list)


def detectar_idioma(texto: str) -> str:
    """Español salvo que el texto traiga al menos dos palabras de pedido en inglés.

    Un saludo corto en inglés («hello», «hi there») también cuenta como
    inglés, para que la bienvenida salga traducida desde el primer mensaje.
    """
    normalizado = normalizar(texto or "")
    if normalizado in {"hello", "hi", "hey", "hello please", "hi there"}:
        return "en"
    tokens = set(normalizado.split())
    return "en" if len(tokens & _PALABRAS_INGLES) >= 2 else "es"


def procesar_mensaje(
    texto: str,
    catalogo: Catalogo,
    *,
    idioma: str | None = None,
    plazo_segundos: float = PLAZO_DEFAULT_SEGUNDOS,
    sesion: dict | None = None,
    remitente: str | None = None,
    **kwargs_interpretar,
) -> ResultadoAgente:
    """Procesa un mensaje del chat y devuelve la respuesta completa.

    ``kwargs_interpretar`` (``config``, ``transporte``, ``llamador``)
    se pasa tal cual a la interpretación de P03, para inyectar un
    modelo falso en pruebas. El texto final, con pedido válido, lo
    arma la plantilla verificada de P03 sobre los datos de P02: en
    el agente no hay una segunda llamada al modelo para redactar,
    así el mensaje sale en una sola pasada y dentro del plazo.
    """
    inicio = time.perf_counter()

    def cerrar(respuesta: str, **extra) -> ResultadoAgente:
        tiempo_ms = round((time.perf_counter() - inicio) * 1000, 3)
        return ResultadoAgente(respuesta=respuesta, tiempo_ms=tiempo_ms, **extra)

    limpio = str(texto or "").strip()
    idioma_efectivo = idioma or detectar_idioma(limpio)
    if idioma_efectivo not in TITULOS:
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    def cerrar(respuesta: str, **extra) -> ResultadoAgente:
        # Insignia del modelo al final de cada respuesta (P12 B4), con
        # los valores reales de la llamada o «reglas (sin modelo)».
        # El `$` se escapa solo en este canal (ASI:One lo lee como
        # fórmula matemática); la pantalla Streamlit no cambia (P18).
        tiempo_ms = round((time.perf_counter() - inicio) * 1000, 3)
        insignia = texto_insignia_modelo(
            extra.get("metricas"),
            modo=extra.get("modo", "plantilla"),
            idioma=idioma_efectivo,
        )
        if respuesta:
            respuesta = respuesta.replace("$", "\\$")
            respuesta = f"{respuesta}\n{insignia}"
        return ResultadoAgente(respuesta=respuesta, tiempo_ms=tiempo_ms, **extra)

    if not limpio:
        return cerrar(MENSAJE_BIENVENIDA[idioma_efectivo], modo="plantilla")

    # Persona para los límites de gasto (P16 Parte D): por remitente
    # (hash, sin guardar la dirección cruda) o por sesión sin remitente.
    clave_usuario = (
        "agente-" + hashlib.sha256(str(remitente).encode("utf-8")).hexdigest()[:12]
        if remitente
        else (sesion.get("usuario_modelo") if sesion else None)
    )
    if sesion is not None and clave_usuario and "usuario_modelo" not in sesion:
        sesion["usuario_modelo"] = clave_usuario

    # Con sesión (P16): conversación con memoria por remitente delegada
    # a la misma lógica de la pantalla (máx. 1 llamada por mensaje).
    if sesion is not None:
        restante_sesion = max(plazo_segundos - (time.perf_counter() - inicio), 0.0)
        historial = sesion.setdefault("historial", [])
        resultado = procesar_texto(
            limpio,
            catalogo,
            sesion.get("carrito") or crear_carrito(catalogo),
            idioma_efectivo,
            esperando_confirmacion=bool(sesion.get("esperando_confirmacion")),
            producto_pendiente_id=sesion.get("producto_pendiente_id"),
            aviso_pendiente=sesion.get("aviso_pendiente"),
            n_turno=len(historial),
            ultimo_producto_id=sesion.get("ultimo_producto_id"),
            usuario_modelo=clave_usuario,
            plazo_segundos=restante_sesion,
            **kwargs_interpretar,
        )
        sesion["carrito"] = resultado.carrito
        sesion["producto_pendiente_id"] = resultado.sugerencia_pendiente_id
        sesion["aviso_pendiente"] = resultado.aviso_pendiente
        sesion["esperando_confirmacion"] = resultado.esperando_confirmacion
        if resultado.items_agregados:
            sesion["ultimo_producto_id"] = resultado.items_agregados[-1]["producto_id"]
        elif resultado.sugerencia_pendiente_id:
            sesion["ultimo_producto_id"] = resultado.sugerencia_pendiente_id
        historial.append(limpio)
        del historial[:-6]
        respuesta = (
            "\n\n".join(resultado.burbujas) if resultado.burbujas else resultado.respuesta_tienda
        )
        metricas_final = resultado.metricas
        modo_final = resultado.modo
        if resultado.datos_confirmacion is not None and not metricas_final:
            detalle = redactar_respuesta_detallada(
                resultado.datos_confirmacion,
                idioma_efectivo,
                plazo_segundos=min(6.0, max(restante_sesion, 0.0)),
                llamador=kwargs_interpretar.get("llamador"),
                catalogo=catalogo,
                usuario_modelo=clave_usuario,
            )
            if detalle.get("modo") == "modelo":
                frase = str(detalle["texto"]).split("\n\n")[0].strip()
                if frase:
                    respuesta = f"{frase}\n\n{respuesta}"
                    metricas_final = detalle.get("metricas")
                    modo_final = "modelo"
        total_sesion = resumen(catalogo, resultado.carrito)["total"] if resultado.carrito else None
        return cerrar(
            respuesta,
            modo=modo_final,
            metricas=metricas_final,
            items=list(resultado.items_agregados),
            total=total_sesion,
            receta_id=(
                (resultado.datos_confirmacion or {}).get("receta", {}).get("id")
                if resultado.datos_confirmacion
                else None
            ),
            no_entendidos=list(resultado.no_entendidos),
            errores=list(resultado.errores),
        )

    # Sin sesión (legado): lista pegada con el mismo formato de pantalla.
    if es_lista(limpio):
        restante_lista = max(plazo_segundos - (time.perf_counter() - inicio), 0.0)
        r_lista = procesar_lista(
            limpio,
            catalogo,
            crear_carrito(catalogo),
            idioma_efectivo,
            plazo_modelo_segundos=restante_lista,
            usuario_modelo=clave_usuario,
            **{
                k: kwargs_interpretar[k]
                for k in ("llamador", "config", "transporte")
                if k in kwargs_interpretar
            },
        )
        return cerrar(
            r_lista.respuesta_tienda,
            modo=r_lista.modo,
            metricas=r_lista.metricas,
            items=list(r_lista.items_agregados),
            total=(resumen(catalogo, r_lista.carrito)["total"] if r_lista.items_agregados else None),
            no_entendidos=list(r_lista.no_entendidos),
        )

    # Mensaje mixto pedido + «¿para qué se usa X?» (igual que en pantalla):
    # la orden va sin la pregunta y la respuesta la lleva anexada.
    orden_sin_pregunta, producto_uso = extraer_pregunta_uso(limpio)
    nota_uso = None
    if producto_uso is not None and orden_sin_pregunta.strip():
        nota_uso = responder_plantilla(
            f"¿Para qué sirve {producto_uso}?", catalogo, idioma_efectivo
        )
        limpio = orden_sin_pregunta

    restante = plazo_segundos - (time.perf_counter() - inicio)
    atendido = atender_mensaje(
        limpio,
        catalogo,
        idioma_efectivo,
        plazo_segundos=max(restante, 0.0),
        usuario_modelo=clave_usuario,
        **kwargs_interpretar,
    )

    if atendido["tipo"] == "respuesta":
        return cerrar(atendido["texto"], modo="plantilla")

    armado = armar_carrito(catalogo, atendido["items"])
    errores = [error["error"] for error in armado["errores"]]
    ids_con_error = {error["producto_id"] for error in armado["errores"]}
    items_ok = [
        item for item in atendido["items"] if item["producto_id"] not in ids_con_error
    ]

    if not items_ok:
        if errores:
            respuesta = "\n".join(
                mensaje_error_localizado(error, idioma_efectivo) for error in errores
            )
        elif atendido["no_entendidos"]:
            respuesta = mensaje_error_localizado(ERR_PRODUCTO, idioma_efectivo)
        else:
            respuesta = MENSAJE_BIENVENIDA[idioma_efectivo]
        if nota_uso:
            respuesta += f"\n{nota_uso}"
        if atendido.get("preguntas"):
            # Pregunta única por unidad dudosa, sin agregar (P18 Arreglo 6):
            # manda sobre el error genérico cuando fue lo único entendido.
            respuesta = "\n".join(
                formatear_pregunta_cantidad(p, catalogo, idioma_efectivo)
                for p in atendido["preguntas"]
            )
        return cerrar(
            respuesta,
            modo=atendido["modo"],
            metricas=atendido["metricas"],
            items=[],
            no_entendidos=list(atendido["no_entendidos"]),
            errores=errores,
        )

    datos = confirmar_compra(catalogo, armado["carrito"], idioma_efectivo)
    # Máximo una llamada por mensaje (P16 Parte C/D): si la interpretación
    # ya usó el modelo, la frase no llama otra vez y manda la plantilla.
    if atendido.get("metricas"):
        detalle_redaccion = {
            "texto": redactar_plantilla(datos, idioma_efectivo),
            "modo": "plantilla",
            "metricas": None,
        }
    else:
        # Con redacción por modelo configurada (Nebius con clave), la frase
        # de apertura verificada encabeza la plantilla; si no, plantilla sola.
        detalle_redaccion = redactar_respuesta_detallada(
            datos,
            idioma_efectivo,
            plazo_segundos=max(plazo_segundos - (time.perf_counter() - inicio), 0.0),
            llamador=kwargs_interpretar.get("llamador"),
            catalogo=catalogo,
            usuario_modelo=clave_usuario,
        )
    respuesta = detalle_redaccion["texto"]
    metricas_redaccion = detalle_redaccion.get("metricas")
    for aviso in atendido.get("avisos_similares", []):
        respuesta += "\n" + formatear_aviso_similar(aviso, idioma_efectivo)
    for linea_correccion in formatear_correcciones(
        atendido.get("correcciones_ortograficas", []), idioma_efectivo
    ):
        respuesta += "\n" + linea_correccion
    for conversion in atendido.get("conversiones", []):
        respuesta += "\n" + conversion
    for pregunta in atendido.get("preguntas", []):
        respuesta += "\n" + formatear_pregunta_cantidad(pregunta, catalogo, idioma_efectivo)
    if errores:
        respuesta += "\n" + "\n".join(
            mensaje_error_localizado(error, idioma_efectivo) for error in errores
        )
    if atendido["no_entendidos"]:
        desconocidos = ", ".join(str(x) for x in atendido["no_entendidos"])
        respuesta += f"\n{_NO_ENTENDIDO[idioma_efectivo]}{desconocidos}."
    if nota_uso:
        respuesta += f"\n{nota_uso}"

    receta = datos.get("receta") or {}
    return cerrar(
        respuesta,
        modo=(
            "modelo"
            if detalle_redaccion.get("modo") == "modelo"
            else atendido["modo"]
        ),
        metricas=atendido["metricas"] or metricas_redaccion,
        items=list(items_ok),
        total=datos["total"],
        receta_id=receta.get("id"),
        no_entendidos=list(atendido["no_entendidos"]),
        errores=errores,
        avisos_similares=list(atendido.get("avisos_similares", [])),
    )
