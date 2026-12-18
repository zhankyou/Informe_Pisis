# -*- coding: utf-8 -*-
"""Llena las plantillas oficiales del Ministerio con la información de la base.

* Item 13 · Ejecución financiera V3 (hoja "Anexo contratacion").
* Anexo 3 · Ejecución financiera - técnica PISIS V2 (4 hojas).
Se usan las plantillas originales (carpeta ``plantillas``) para conservar su formato.
"""
import io
from copy import copy
from datetime import date
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Side

from modulos.reportes import datos
from modulos.nucleo.excel_seguro import neutralizar_formulas

PLANTILLAS = Path(__file__).resolve().parent / "plantillas"
MONEDA = '"$" #,##0'
_lado = Side(style="thin", color="999999")
BORDE = Border(left=_lado, right=_lado, top=_lado, bottom=_lado)


def _fecha(valor):
    if not valor or str(valor).startswith("1900"):
        return None
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor)[:10])


def _encabezado_entidad(ws, parametros, resolucion):
    for fila, valor in ((4, parametros["entidad_nombre"]), (5, parametros["entidad_nit"]), (6, resolucion)):
        ws.cell(row=fila, column=4, value=valor)


def _escribir(ws, fila, columna_inicial, valores, formatos=None):
    for i, valor in enumerate(valores):
        celda = ws.cell(row=fila, column=columna_inicial + i, value=valor)
        celda.border = BORDE
        celda.alignment = Alignment(vertical="top", wrap_text=isinstance(valor, str) and len(valor) > 40)
        formato = (formatos or {}).get(i)
        if formato:
            celda.number_format = formato


def _guardar(wb) -> bytes:
    salida = io.BytesIO()
    neutralizar_formulas(wb)
    wb.save(salida)
    return salida.getvalue()


def item13(conn, id_recurso: str, parametros: dict) -> bytes:
    wb = load_workbook(PLANTILLAS / "item13_ejecucion_financiera.xlsx")
    ws = wb["Anexo contratacion"]
    _encabezado_entidad(ws, parametros, datos.descripcion_recurso(conn, id_recurso))
    fila = 10
    for c in datos.contratos_consolidados(conn, id_recurso):
        _escribir(ws, fila, 1, [
            c["nombre_contratista"], c["num_id_contratista"], c["perfil"] or None, c["num_contrato"], c["objeto"],
            (c["concepto_gasto"] or "").title() or None, _fecha(c["fecha_contrato"]), _fecha(c["fecha_terminacion"]),
            float(c["valor_contrato"] or 0), c["valor_pagado"],
        ], {6: "yyyy-mm-dd", 7: "yyyy-mm-dd", 8: MONEDA, 9: MONEDA})
        fila += 1
    if fila > 10:
        _escribir(ws, fila, 8, ["TOTAL", f"=SUM(I10:I{fila - 1})", f"=SUM(J10:J{fila - 1})"],
                  {1: MONEDA, 2: MONEDA})
    ws.column_dimensions["E"].width = max(ws.column_dimensions["E"].width or 0, 60)
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, 34)
    return _guardar(wb)


def _hoja_contratacion(ws, contratos):
    fila = 10
    for n, c in enumerate(contratos, start=1):
        poliza = c.get("poliza") or {}
        _escribir(ws, fila, 1, [
            n, c["nombre_contratista"], c["num_id_contratista"], c["perfil"] or None, c["num_contrato"], c["objeto"],
            _fecha(c["fecha_contrato"]), _fecha(c["fecha_terminacion"]), float(c["valor_contrato"] or 0),
            c["valor_pagado"], "SI" if c["actas"] else "NO", "SI" if c["liquidado"] else "NO",
            poliza.get("num_poliza"), _fecha(poliza.get("fecha_poliza")), c.get("link_secop"),
        ], {6: "yyyy-mm-dd", 7: "yyyy-mm-dd", 8: MONEDA, 9: MONEDA, 13: "yyyy-mm-dd"})
        fila += 1
    ws.cell(row=8, column=13).value = "Póliza (número y fecha)"
    ws.cell(row=9, column=13).value, ws.cell(row=9, column=14).value = "Número de póliza", "Fecha de la póliza"
    ws.cell(row=9, column=15).value = "Enlace SECOP"
    for col in (14, 15):
        origen = ws.cell(row=9, column=13)
        destino = ws.cell(row=9, column=col)
        destino.fill, destino.font, destino.border, destino.alignment = (copy(origen.fill), copy(origen.font),
                                                                          copy(origen.border), copy(origen.alignment))
    ws.column_dimensions["F"].width = 55


def _hoja_financiera(ws, conn, id_recurso, resumen):
    incorporacion = (datos.incorporaciones(conn, id_recurso) or [{}])[0]
    incorporado = resumen.get("incorporado", 0)
    ejecutado = resumen.get("pagado", 0)
    _escribir(ws, 10, 2, [
        _fecha(incorporacion.get("fecha_incorporacion")), incorporado, ejecutado, max(incorporado - ejecutado, 0),
        resumen.get("reintegro_no_ejecutado", 0), None, resumen.get("reintegro_rendimientos", 0), None, None, None,
    ], {0: "yyyy-mm-dd", 1: MONEDA, 2: MONEDA, 3: MONEDA, 4: MONEDA, 5: MONEDA, 6: MONEDA, 7: MONEDA})
    ws.cell(row=12, column=2, value="Recursos ejecutados = valor pagado en actas de seguimiento (registro tipo 5). "
                                    "Los rendimientos obtenidos, tipo de cuenta y entidad financiera se diligencian "
                                    "manualmente: la plataforma no tiene esa fuente.")


def _hoja_indicadores(ws, valores: dict, mes: str):
    """Agrega numerador, denominador y resultado del mes a la hoja de indicadores 2024-2025."""
    for col, titulo in ((8, "Numerador (valor)"), (9, "Denominador (valor)"), (10, f"Resultado {mes}")):
        celda = ws.cell(row=9, column=col, value=titulo)
        origen = ws.cell(row=9, column=7)
        celda.fill, celda.font, celda.border, celda.alignment = (copy(origen.fill), copy(origen.font),
                                                                  copy(origen.border), copy(origen.alignment))
        ws.column_dimensions[celda.column_letter].width = 14
    for fila in range(10, 20):
        nro = ws.cell(row=fila, column=1).value
        v = valores.get(nro)
        if v:
            _escribir(ws, fila, 8, [v.get("numerador"), v.get("denominador"), v.get("porcentaje")])


# Indicadores de componentes de la app → numeración del Anexo 3 (2024-2025).
COMPONENTES_A_ANEXO3 = {2: 1, 3: 4, 1: 6}


def anexo3(conn, id_recurso: str, parametros: dict, resumen: dict, indicadores_mes: dict, mes: str) -> bytes:
    wb = load_workbook(PLANTILLAS / "anexo3_ejecucion_financiera_tecnica.xlsx")
    resolucion = datos.descripcion_recurso(conn, id_recurso)
    for ws in wb.worksheets:
        _encabezado_entidad(ws, parametros, resolucion)
    _hoja_contratacion(wb["Anexo contratacion"], datos.contratos_consolidados(conn, id_recurso))
    _hoja_financiera(wb["Anexo financiero"], conn, id_recurso, resumen)
    valores = {COMPONENTES_A_ANEXO3[k]: v for k, v in indicadores_mes.items() if k in COMPONENTES_A_ANEXO3}
    _hoja_indicadores(wb["Indicadores tecnicos 2024-2025"], valores, mes)
    return _guardar(wb)
