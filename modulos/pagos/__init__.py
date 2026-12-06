# -*- coding: utf-8 -*-
"""Seguimiento de pagos de contratos (rama del árbol).

Hojas:
  esquema.py      columnas, índices y clave única documento + contrato + cuenta
  calculos.py     reglas puras: duración, adiciones, montos, historial
  repositorio.py  todo el SQL del módulo
  servicio.py     casos de uso (consultar, registrar, editar, papelera)
  excel.py        informe Excel y plantilla de cargue
  cargue.py       cargue masivo: revisar → confirmar, sin duplicar
  rutas.py        API REST v1 interna (/api/v1/pagos)
  integracion.py  API de solo lectura para otras páginas (/api/v1/integracion)
"""
from modulos.pagos.esquema import asegurar_esquema
from modulos.pagos.integracion import integracion_bp
from modulos.pagos.rutas import pagos_bp


def registrar(app):
    asegurar_esquema()
    app.register_blueprint(pagos_bp)
    app.register_blueprint(integracion_bp)
