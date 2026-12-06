# -*- coding: utf-8 -*-
"""Tablero de inicio: cifras agregadas y gráficos públicos (sin datos personales ni montos)."""


def registrar(app):
    from modulos.tablero.rutas import tablero_bp
    app.register_blueprint(tablero_bp)
