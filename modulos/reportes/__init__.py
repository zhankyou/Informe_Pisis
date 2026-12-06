# -*- coding: utf-8 -*-
"""Centro de reportes (/reportes): formatos del Ministerio y descargas de todas las páginas.

Hojas:
  plantillas/              plantillas oficiales (Item 13, Anexo 2, Anexo 3) sin datos
  datos.py                 contratos consolidados, pagos, pólizas y actas por recurso
  formatos_ministerio.py   llena Item 13 y Anexo 3 conservando su formato
  rutas.py                 API /api/reportes (parámetros, descargas y paquete ZIP)
"""


def registrar(app):
    from modulos.nucleo.parametros import asegurar_esquema
    from modulos.reportes.rutas import reportes_bp
    asegurar_esquema()
    app.register_blueprint(reportes_bp)
