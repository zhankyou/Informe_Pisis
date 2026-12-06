# -*- coding: utf-8 -*-
"""Matriz de ponderación del talento humano."""


def registrar(app):
    from modulos.ponderacion.rutas import ponderacion_bp
    app.register_blueprint(ponderacion_bp)
