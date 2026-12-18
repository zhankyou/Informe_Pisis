# -*- coding: utf-8 -*-
"""Excel de indicadores del mes: componentes, cobertura consolidada y detalle por territorio."""
import io
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from modulos.indicadores.catalogo import COBERTURA, COMPONENTES, TERRITORIOS
from modulos.nucleo.excel_seguro import neutralizar_formulas

AZUL = "004B87"


def _encabezado(ws, fila, titulos, anchos):
    for col, (t, ancho) in enumerate(zip(titulos, anchos), start=1):
        c = ws.cell(row=fila, column=col, value=t)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=AZUL)
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.row_dimensions[fila].height = 34


def _titulo(ws, texto, mes):
    ws["A1"], ws["A2"] = texto, f"Mes: {mes}"
    ws["A1"].font = Font(bold=True, size=13, color=AZUL)


def valores_componentes(conn, mes: str) -> dict:
    return {r["id_indicador"]: dict(r) for r in conn.execute(text(
        "SELECT id_indicador, numerador, denominador, porcentaje, observaciones FROM indicadores_componentes "
        "WHERE mes = :m"), {"m": mes}).mappings()}


def excel_indicadores(conn, mes: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Componentes"
    _titulo(ws, "Indicadores de componentes (municipio)", mes)
    _encabezado(ws, 4, ["N°", "Componente", "Indicador", "Fórmula", "Numerador", "Denominador", "Resultado",
                        "Observaciones"], [5, 28, 40, 50, 12, 12, 12, 40])
    vals = valores_componentes(conn, mes)
    for r, ind in enumerate(COMPONENTES, start=5):
        v = vals.get(ind["id"], {})
        resultado = v.get("numerador") if ind["absoluto"] else v.get("porcentaje")
        for col, valor in enumerate([ind["id"], ind["seccion"], ind["nombre"], ind["formula"], v.get("numerador"),
                                     v.get("denominador"), resultado, v.get("observaciones")], start=1):
            ws.cell(row=r, column=col, value=valor).alignment = Alignment(wrap_text=True, vertical="top")

    filas = conn.execute(text("SELECT territorio, id_indicador, numerador, denominador, porcentaje, observaciones "
                              "FROM indicadores_cobertura WHERE mes = :m"), {"m": mes}).mappings().all()
    por_ind = defaultdict(lambda: [0.0, 0.0, 0])
    for f in filas:
        if f["numerador"] is not None and f["denominador"]:
            acum = por_ind[f["id_indicador"]]
            acum[0] += f["numerador"]
            acum[1] += f["denominador"]
            acum[2] += 1
    ws2 = wb.create_sheet("Cobertura consolidado")
    _titulo(ws2, "Indicadores de cobertura · consolidado municipal (suma de territorios)", mes)
    _encabezado(ws2, 4, ["N°", "Grupo", "Indicador", "Territorios que reportan", "Numerador total",
                         "Denominador total", "Resultado %"], [5, 30, 55, 14, 14, 14, 12])
    for r, ind in enumerate(COBERTURA, start=5):
        num, den, n = por_ind.get(ind["id"], [0, 0, 0])
        for col, valor in enumerate([ind["id"], ind["seccion"], ind["nombre"], n, num or None, den or None,
                                     round(num / den * 100, 2) if den else None], start=1):
            ws2.cell(row=r, column=col, value=valor).alignment = Alignment(wrap_text=True, vertical="top")

    ws3 = wb.create_sheet("Cobertura por territorio")
    _titulo(ws3, "Indicadores de cobertura · resultado (%) por territorio", mes)
    _encabezado(ws3, 4, ["Territorio"] + [f"Ind. {i['id']}" for i in COBERTURA], [12] + [9] * len(COBERTURA))
    matriz = {(f["territorio"], f["id_indicador"]): f["porcentaje"] for f in filas}
    for r, t in enumerate(TERRITORIOS, start=5):
        ws3.cell(row=r, column=1, value=t)
        for col, ind in enumerate(COBERTURA, start=2):
            ws3.cell(row=r, column=col, value=matriz.get((t, ind["id"])))
    ws3.freeze_panes = "B5"
    leyenda = wb.create_sheet("Catálogo")
    _encabezado(leyenda, 1, ["Tipo", "N°", "Indicador", "Descripción", "Fórmula", "Fuente"], [12, 5, 45, 60, 60, 30])
    for r, (tipo, ind) in enumerate([("Componentes", i) for i in COMPONENTES] + [("Cobertura", i) for i in COBERTURA],
                                    start=2):
        for col, valor in enumerate([tipo, ind["id"], ind["nombre"], ind["descripcion"], ind["formula"],
                                     ind["fuente"]], start=1):
            leyenda.cell(row=r, column=col, value=valor).alignment = Alignment(wrap_text=True, vertical="top")
    salida = io.BytesIO()
    neutralizar_formulas(wb)
    wb.save(salida)
    return salida.getvalue()
