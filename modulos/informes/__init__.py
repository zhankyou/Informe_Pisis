# -*- coding: utf-8 -*-
"""Informe de entidades (datos APS 2024-2026 y financiero) con PDF."""


def registrar(app):
    from modulos.informes.informe_entidades import informe_bp
    app.register_blueprint(informe_bp)
