# -*- coding: utf-8 -*-
"""Datos inválidos en la API responden 400, nunca 500. Ejecutar: python -m pytest tests"""
from flask import Flask
from sqlalchemy.exc import DataError

from modulos.nucleo.guardia import registrar_guardia
from modulos.nucleo.respuestas import error_interno


def _app():
    app = Flask(__name__)
    registrar_guardia(app)

    @app.get("/api/v1/salud")          # ruta pública: la guardia no pide sesión
    def salud():
        return {"ok": True}

    @app.get("/api/cronograma/fecha")  # simula una fecha que PostgreSQL rechaza
    def fecha():
        try:
            raise DataError("SELECT", {}, Exception("sintaxis de entrada no válida para tipo date"))
        except Exception as exc:
            return error_interno(exc)
    return app


def test_byte_nulo_en_parametro_responde_400():
    c = _app().test_client()
    assert c.get("/api/v1/salud?q=a%00b").status_code == 400
    assert c.get("/api/v1/salud?q=normal").status_code == 200


def test_dato_que_la_base_rechaza_responde_400():
    r = _app().test_client().get("/api/cronograma/fecha")
    assert r.status_code == 400 and "no es válido" in r.get_json()["msg"]
