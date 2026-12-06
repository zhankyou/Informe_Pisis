# -*- coding: utf-8 -*-
"""Inicio de sesión y solicitudes de acceso PISIS (formulario, aval, PDF, correo)."""


def registrar(app):
    from modulos.accesos.rutas import accesos_bp
    app.register_blueprint(accesos_bp)
