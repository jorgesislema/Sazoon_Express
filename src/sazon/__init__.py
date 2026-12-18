"""Sazón Express: núcleo de datos, precios y carrito de la tienda SaborAndino.

Sin pantalla y sin modelo de IA. El programa calcula todos los precios
y totales; ningún texto generado por un modelo debe sumar ni inventar
montos.
"""

from sazon.carrito import Carrito, agregar, crear_carrito, precio_linea, quitar, resumen
from sazon.datos import (
    ERR_CANTIDAD,
    ERR_PRODUCTO,
    ERR_STOCK,
    Catalogo,
    buscar_producto,
    cargar_catalogo,
    formato_dinero,
)
from sazon.flujo import (
    MSG_CARRITO_VACIO,
    MSG_SIN_RECETA,
    TITULOS,
    confirmar_compra,
)
from sazon.recetas import (
    elegir_receta,
    ingredientes_faltantes,
    sugerencia_cruzada,
)
from sazon.interprete import (
    armar_carrito,
    atender_mensaje,
    cargar_ejemplos_few_shot,
    interpretar_pedido,
    redactar_plantilla,
    redactar_respuesta,
    redactar_respuesta_detallada,
    responder_plantilla,
)
from sazon.llm import (
    ConfigLLM,
    ErrorConfiguracionLLM,
    ErrorLLM,
    ErrorRespuestaLLM,
    ErrorTiempoLLM,
    llamar_modelo,
    obtener_config,
)

__all__ = [
    "ERR_CANTIDAD",
    "ERR_PRODUCTO",
    "ERR_STOCK",
    "MSG_CARRITO_VACIO",
    "MSG_SIN_RECETA",
    "TITULOS",
    "Carrito",
    "Catalogo",
    "ConfigLLM",
    "ErrorConfiguracionLLM",
    "ErrorLLM",
    "ErrorRespuestaLLM",
    "ErrorTiempoLLM",
    "agregar",
    "armar_carrito",
    "atender_mensaje",
    "buscar_producto",
    "cargar_catalogo",
    "cargar_ejemplos_few_shot",
    "confirmar_compra",
    "crear_carrito",
    "elegir_receta",
    "formato_dinero",
    "ingredientes_faltantes",
    "interpretar_pedido",
    "llamar_modelo",
    "obtener_config",
    "precio_linea",
    "quitar",
    "redactar_plantilla",
    "redactar_respuesta",
    "redactar_respuesta_detallada",
    "responder_plantilla",
    "resumen",
    "sugerencia_cruzada",
]
