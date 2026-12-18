# -*- coding: utf-8 -*-
"""Anexo 2 · Cronograma mensual de despliegue territorial EBS (formato del Ministerio).

Cada EBS (equipo/territorio) tiene fases con fechas: Incorporación, Planeación,
Contratación, Operación y Fin de la operación (tabla ``cro_despliegue``). Si un
equipo no tiene fases registradas, las semanas con actividades programadas en el
cronograma mensual se marcan como Operación.
"""
import io
import re
from datetime import date, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import text
from modulos.nucleo.excel_seguro import neutralizar_formulas

FASES = {  # nombre → color de la convención del anexo
    "INCORPORACION": ("Incorporación", "B4A7D6"),
    "PLANEACION": ("Planeación", "FFFF00"),
    "CONTRATACION": ("Contratación", "00B0F0"),
    "OPERACION": ("Operación", "92D050"),
    "FIN": ("Fin de la operación", "FF0000"),
}
VERDE_TITULO = "32B4A8"
MESES = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE",
         "NOVIEMBRE", "DICIEMBRE"]
_lado = Side(style="thin", color="A6A6A6")
BORDE = Border(left=_lado, right=_lado, top=_lado, bottom=_lado)


def asegurar_esquema(conn):
    conn.execute(text("""CREATE TABLE IF NOT EXISTS cro_despliegue (
        id SERIAL PRIMARY KEY, equipo VARCHAR(120) NOT NULL, fase VARCHAR(20) NOT NULL,
        fecha_inicio DATE NOT NULL, fecha_fin DATE NOT NULL, observaciones VARCHAR(300),
        creado_por VARCHAR(100), creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"""))


def equipos(conn) -> list:
    """Equipos conocidos: los del despliegue y los del cronograma mensual, en orden natural."""
    nombres = {r[0] for r in conn.execute(text("SELECT DISTINCT equipo FROM cro_despliegue"))}
    nombres |= {r[0] for r in conn.execute(text("SELECT DISTINCT territorio FROM cro_programacion "
                                                "WHERE territorio IS NOT NULL"))}
    return sorted(nombres, key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)])


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _fase_semana(fases, inicio: date, fin: date):
    """Fase vigente en la semana: la de inicio más reciente que se cruce con ella."""
    vigentes = [f for f in fases if f["fecha_inicio"] <= fin and f["fecha_fin"] >= inicio]
    return max(vigentes, key=lambda f: f["fecha_inicio"])["fase"] if vigentes else None


def generar(conn, anio: int, parametros: dict, semanas: int = 53) -> bytes:
    inicio = _lunes(date(anio, 1, 1))
    lunes = [inicio + timedelta(weeks=i) for i in range(semanas)]
    fases = {}
    for r in conn.execute(text("SELECT equipo, fase, fecha_inicio, fecha_fin FROM cro_despliegue")).mappings():
        fases.setdefault(r["equipo"], []).append(dict(r))
    activas = {}
    for r in conn.execute(text("SELECT territorio, fecha FROM cro_programacion WHERE fecha BETWEEN :a AND :b"),
                          {"a": lunes[0], "b": lunes[-1] + timedelta(days=6)}):
        activas.setdefault(r[0], set()).add(_lunes(r[1]))

    wb = Workbook()
    ws = wb.active
    ws.title = "Cronograma"
    ultima = 3 + semanas
    titulo = PatternFill("solid", fgColor=VERDE_TITULO)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ultima)
    ws["A2"] = "ANEXO SEGUIMIENTO A EJECUCION DE EQUIPOS BASICOS"
    ws["A2"].font, ws["A2"].fill, ws["A2"].alignment = Font(bold=True, size=13), titulo, Alignment(horizontal="center")
    for fila, (etiqueta, valor) in enumerate([("NOMBRE ENTIDAD", parametros["entidad_nombre"]),
                                              ("NIT", parametros["entidad_nit"]),
                                              ("RESOLUCION DE ASIGNACION", parametros.get("resolucion", ""))],
                                             start=4):
        ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=3)
        ws.cell(row=fila, column=1, value=etiqueta).font = Font(bold=True)
        ws.merge_cells(start_row=fila, start_column=4, end_row=fila, end_column=min(ultima, 30))
        ws.cell(row=fila, column=4, value=valor)
    for col_etq, texto in ((8, "AÑO"), (9, "MES"), (10, "Fecha de inicio de la semana")):
        c = ws.cell(row=col_etq, column=2, value=texto)
        c.font, c.fill, c.alignment = Font(bold=True), titulo, Alignment(horizontal="center", wrap_text=True)
    for i, d in enumerate(lunes):
        col = 4 + i
        ws.cell(row=8, column=col, value=d.year).fill = titulo
        mes = ws.cell(row=9, column=col, value=MESES[d.month - 1] if i == 0 or lunes[i - 1].month != d.month else None)
        mes.font, mes.fill = Font(bold=True, size=8), titulo
        sem = ws.cell(row=10, column=col, value=d)
        sem.number_format, sem.fill = "dd-mm", titulo
        sem.alignment = Alignment(text_rotation=90, horizontal="center")
        sem.font = Font(size=8, bold=True)
        ws.column_dimensions[get_column_letter(col)].width = 3.2
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 6, 34, 4
    ws.row_dimensions[10].height = 40

    fila = 11
    cab = ws.cell(row=fila, column=1, value="1.")
    ws.cell(row=fila, column=2, value=parametros.get("municipio", "MUNICIPIO")).font = Font(bold=True)
    cab.fill = ws.cell(row=fila, column=2).fill = titulo
    for n, equipo in enumerate(equipos(conn), start=1):
        fila += 1
        ws.cell(row=fila, column=1, value=f"1.{n}.")
        ws.cell(row=fila, column=2, value=equipo)
        for i, d in enumerate(lunes):
            fase = _fase_semana(fases.get(equipo, []), d, d + timedelta(days=6))
            if not fase and d in activas.get(equipo, set()):
                fase = "OPERACION"
            celda = ws.cell(row=fila, column=4 + i)
            celda.border = BORDE
            if fase in FASES:
                celda.fill = PatternFill("solid", fgColor=FASES[fase][1])
    fila += 3
    ws.cell(row=fila, column=2, value="Actividad").font = Font(bold=True)
    ws.cell(row=fila, column=3, value="CONVENCIONES").font = Font(bold=True)
    for nombre, color in FASES.values():
        fila += 1
        ws.cell(row=fila, column=2, value=nombre)
        ws.cell(row=fila, column=3).fill = PatternFill("solid", fgColor=color)
    ws.freeze_panes = "D11"
    salida = io.BytesIO()
    neutralizar_formulas(wb)
    wb.save(salida)
    return salida.getvalue()
