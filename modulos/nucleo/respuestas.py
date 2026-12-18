# -*- coding: utf-8 -*-
"""Formato único de respuestas JSON.

Se envían ``message`` y ``msg`` con el mismo texto porque las páginas antiguas
leen uno u otro.
"""
from flask import jsonify

DATO_INVALIDO = "Algún dato de la solicitud no es válido (revise fechas, números y caracteres)."


def ok(mensaje: str = "OK", status: int = 200, **datos):
    return jsonify({"status": "success", "message": mensaje, "msg": mensaje, **datos}), status


def error(mensaje: str, status: int = 400, **datos):
    return jsonify({"status": "error", "message": mensaje, "msg": mensaje, **datos}), status


def es_dato_invalido(exc: Exception) -> bool:
    """El error vino del dato enviado (fecha o número mal escrito, byte nulo), no del servidor."""
    from sqlalchemy.exc import DataError
    return isinstance(exc, DataError) or (isinstance(exc, ValueError) and "NUL (0x00)" in str(exc))


def error_interno(exc: Exception, mensaje: str = "Ocurrió un error interno. Intente de nuevo."):
    """Registra el detalle en el log y responde un mensaje genérico (no expone SQL ni rutas)."""
    import logging
    if es_dato_invalido(exc):
        logging.warning("Dato no válido: %s", str(exc).splitlines()[0][:200])
        return error(DATO_INVALIDO, 400)
    logging.error("Error interno: %s", exc, exc_info=exc)
    return error(mensaje, 500)
