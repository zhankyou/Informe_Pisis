# -*- coding: utf-8 -*-
"""Evita la inyección de fórmulas en los Excel que exporta la app.

openpyxl guarda como fórmula todo texto que empiece por '='. Un dato escrito por un
usuario (p. ej. una observación '=HYPERLINK(...)') se ejecutaría al abrir el archivo.
Antes de guardar, toda fórmula que no sea de las que genera la propia app pasa a texto.
"""
import io
import re

# Fórmulas que la app escribe: sumas de rangos, sumas de celdas y el % del resumen de pagos.
_PROPIAS = re.compile(r"^=(SUM\([A-Z]{1,3}\d+:[A-Z]{1,3}\d+\)"
                      r"|[A-Z]{1,3}\d+(\+[A-Z]{1,3}\d+)*"
                      r"|IF\([A-Z]{1,3}\d+=0,0,[A-Z]{1,3}\d+/[A-Z]{1,3}\d+\*100\))$")


def neutralizar_formulas(libro) -> int:
    """Convierte en texto las fórmulas ajenas. Devuelve cuántas cambió."""
    cambiadas = 0
    for hoja in libro.worksheets:
        for fila in hoja.iter_rows():
            for celda in fila:
                if celda.data_type == "f" and not _PROPIAS.match(str(celda.value)):
                    celda.data_type = "s"
                    cambiadas += 1
    return cambiadas


def guardar_seguro(libro) -> bytes:
    neutralizar_formulas(libro)
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
