# -*- coding: utf-8 -*-
"""Formato único de respuestas JSON.

Se envían ``message`` y ``msg`` con el mismo texto porque las páginas antiguas
leen uno u otro.
"""
from flask import jsonify


def ok(mensaje: str = "OK", status: int = 200, **datos):
    return jsonify({"status": "success", "message": mensaje, "msg": mensaje, **datos}), status


def error(mensaje: str, status: int = 400, **datos):
    return jsonify({"status": "error", "message": mensaje, "msg": mensaje, **datos}), status


def error_interno(exc: Exception, mensaje: str = "Ocurrió un error interno. Intente de nuevo."):
    """Registra el detalle en el log y responde un mensaje genérico (no expone SQL ni rutas)."""
    import logging
    logging.error("Error interno: %s", exc, exc_info=exc)
    return error(mensaje, 500)
