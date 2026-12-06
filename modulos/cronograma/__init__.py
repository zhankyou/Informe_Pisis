# -*- coding: utf-8 -*-
"""Cronograma: actividades, plan mensual, vacunación diaria, importación y Anexo 2."""


def registrar(app):
    from modulos.cronograma.herramientas import herramientas_bp
    from modulos.cronograma.rutas import cronograma_bp
    app.register_blueprint(cronograma_bp)
    app.register_blueprint(herramientas_bp)
