# -*- coding: utf-8 -*-
"""Indicadores de cobertura y de componentes."""


def registrar(app):
    from modulos.indicadores.rutas import indicadores_bp
    app.register_blueprint(indicadores_bp)
