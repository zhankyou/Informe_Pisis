# -*- coding: utf-8 -*-
"""Reporte de la matriz de ponderación: resumen por cuenta, detalle por ítem y totales por perfil."""
import io
import json
from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text
from modulos.nucleo.excel_seguro import neutralizar_formulas

AZUL, MONEDA = "004B87", '"$" #,##0'
CATEGORIAS = {"ENFERMERIA": "Prof. Enfermería", "MEDICINA": "Prof. Medicina", "PSICOLOGIA": "Prof. Psicología",
              "TECNICO": "Perfil Técnico", "TERAPIA_RESPIRATORIA": "Prof. Terapia Respiratoria",
              "FISIOTERAPIA": "Prof. Fisioterapeuta", "NUTRICION": "Prof. Nutricionista"}


def registros(conn, categoria: str = "", texto: str = "") -> list:
    cond, params = [], {}
    if categoria in CATEGORIAS:
        cond.append("categoria = :c")
        params["c"] = categoria
    if texto:
        cond.append("(nombre_completo ILIKE :q OR numero_documento ILIKE :q OR numero_contrato ILIKE :q)")
        params["q"] = f"%{texto}%"
    where = f"WHERE {' AND '.join(cond)}" if cond else ""
    return [dict(r) for r in conn.execute(text(f"SELECT * FROM pagos {where} ORDER BY categoria, created_at"),
                                          params).mappings()]


def _items(registro) -> list:
    try:
        items = json.loads(registro.get("detalles_items") or "[]")
    except (TypeError, ValueError):
        return []
    valor = float(registro.get("valor_contrato") or 0)
    salida = []
    for it in items:
        pct, meta, ejec = float(it.get("pct") or 0), float(it.get("meta") or 0), float(it.get("ejecucion") or 0)
        valor_item = valor * pct / 100
        logro = 1 if meta and ejec >= meta else (ejec / meta if meta else 0)
        salida.append({"item": it.get("item"), "pct": pct, "meta": meta, "ejecucion": ejec,
                       "logro": round(logro * 100, 2), "valor_item": valor_item, "pago": valor_item * logro})
    return salida


def resumen(filas: list) -> dict:
    total_contrato = sum(float(f.get("valor_contrato") or 0) for f in filas)
    total_cobrar = sum(float(f.get("valor_cobrar") or 0) for f in filas)
    por_cat = defaultdict(lambda: {"registros": 0, "valor_contrato": 0.0, "valor_cobrar": 0.0})
    for f in filas:
        c = por_cat[f["categoria"]]
        c["registros"] += 1
        c["valor_contrato"] += float(f.get("valor_contrato") or 0)
        c["valor_cobrar"] += float(f.get("valor_cobrar") or 0)
    return {"registros": len(filas), "valor_contrato": total_contrato, "valor_cobrar": total_cobrar,
            "cumplimiento": round(total_cobrar / total_contrato * 100, 2) if total_contrato else 0,
            "por_categoria": {CATEGORIAS.get(k, k): v for k, v in por_cat.items()}}


def _hoja(wb, titulo, encabezados, anchos, filas, formatos=None, crear=True):
    ws = wb.create_sheet(titulo) if crear else wb.active
    ws.title = titulo
    for col, (t, ancho) in enumerate(zip(encabezados, anchos), start=1):
        c = ws.cell(row=1, column=col, value=t)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=AZUL)
        c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
        ws.column_dimensions[get_column_letter(col)].width = ancho
    for r, valores in enumerate(filas, start=2):
        for col, v in enumerate(valores, start=1):
            celda = ws.cell(row=r, column=col, value=v)
            if formatos and col in formatos:
                celda.number_format = formatos[col]
    ws.freeze_panes = "A2"
    if filas:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(encabezados))}{len(filas) + 1}"
    return ws


def excel(filas: list) -> bytes:
    wb = Workbook()
    datos = []
    for f in filas:
        vc, vb = float(f.get("valor_contrato") or 0), float(f.get("valor_cobrar") or 0)
        datos.append([CATEGORIAS.get(f["categoria"], f["categoria"]), f["nombre_completo"], f["numero_documento"],
                      f["numero_contrato"], f.get("cuenta"), str(f.get("fecha_inicio") or ""),
                      str(f.get("fecha_fin") or ""), vc, vb, round(vb / vc * 100, 2) if vc else 0,
                      f.get("observaciones")])
    _hoja(wb, "Resumen por cuenta", ["Perfil", "Nombre", "Documento", "Contrato", "Cuenta", "Desde", "Hasta",
                                     "Valor mensual", "Valor a cobrar", "% cumplimiento", "Observaciones"],
          [24, 32, 14, 14, 8, 12, 12, 16, 16, 12, 40], datos, {8: MONEDA, 9: MONEDA}, crear=False)
    detalle = []
    for f in filas:
        for it in _items(f):
            detalle.append([CATEGORIAS.get(f["categoria"], f["categoria"]), f["nombre_completo"],
                            f["numero_contrato"], f.get("cuenta"), it["item"], it["pct"], it["meta"],
                            it["ejecucion"], it["logro"], it["valor_item"], it["pago"]])
    _hoja(wb, "Detalle por item", ["Perfil", "Nombre", "Contrato", "Cuenta", "Ítem", "Peso %", "Meta", "Ejecución",
                                   "% logro", "Valor del ítem", "Pago del ítem"],
          [24, 32, 14, 8, 8, 9, 9, 10, 10, 16, 16], detalle, {10: MONEDA, 11: MONEDA})
    res = resumen(filas)
    _hoja(wb, "Totales por perfil", ["Perfil", "Registros", "Valor mensual", "Valor a cobrar", "% cumplimiento"],
          [28, 12, 18, 18, 14],
          [[k, v["registros"], v["valor_contrato"], v["valor_cobrar"],
            round(v["valor_cobrar"] / v["valor_contrato"] * 100, 2) if v["valor_contrato"] else 0]
           for k, v in res["por_categoria"].items()] +
          [["TOTAL", res["registros"], res["valor_contrato"], res["valor_cobrar"], res["cumplimiento"]]],
          {3: MONEDA, 4: MONEDA})
    salida = io.BytesIO()
    neutralizar_formulas(wb)
    wb.save(salida)
    return salida.getvalue()
