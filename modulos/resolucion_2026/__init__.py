# -*- coding: utf-8 -*-
"""Resolución 2026 · SER124DREC (anexo técnico PISIS de ejecución de recursos).

Hojas:
  anexo_ser124drec.py   el anexo técnico como datos (tipos 1 a 7, campos, códigos)
  validacion_ser.py     normalización y reglas del anexo
  repositorio_ser.py    SQL de las tablas ser_* y papelera
  servicio_ser.py       registrar, editar, papelera y cargue masivo
  txt_ser124drec.py     archivo plano oficial y lectura de TXT
  excel_ser124drec.py   Excel con el diseño de la herramienta del Ministerio
  ser124drec.py         API /api/ser124drec
  recursos.py           ID Recurso y resumen de ejecución
"""


def registrar(app):
    from modulos.resolucion_2026.recursos import recursos_bp
    from modulos.resolucion_2026.repositorio_ser import asegurar_esquema
    from modulos.resolucion_2026.ser124drec import ser124_bp
    asegurar_esquema()
    app.register_blueprint(ser124_bp)
    app.register_blueprint(recursos_bp)
