# -*- coding: utf-8 -*-
"""Las fórmulas que llegan en los datos no se ejecutan en los Excel exportados. Ejecutar: python -m pytest tests"""
from openpyxl import Workbook

from modulos.nucleo.excel_seguro import neutralizar_formulas


def test_conserva_formulas_propias_y_anula_las_de_datos():
    wb = Workbook()
    ws = wb.active
    ws["A1"], ws["A2"], ws["A3"] = "=SUM(I10:I494)", "=I12+I20", "=IF(N6=0,0,O6/N6*100)"
    ws["B1"], ws["B2"], ws["B3"] = '=HYPERLINK("http://malo","clic")', '=cmd|"/c calc"!A0', "=SUM(A1:A2)+WEBSERVICE(\"x\")"
    assert neutralizar_formulas(wb) == 3
    assert [ws[c].data_type for c in ("A1", "A2", "A3")] == ["f", "f", "f"]
    assert [ws[c].data_type for c in ("B1", "B2", "B3")] == ["s", "s", "s"]
