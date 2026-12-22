# -*- coding: utf-8 -*-
"""Informe de pagos en Excel y plantilla de cargue.

Hojas del informe:
  1. Resumen por contrato: monto total del contrato, total pagado, no cobrado, saldo, egresos…
  2. Egresos: una fila por cuenta con su N° de egreso y estado (para cruzar con Tesorería).
  3. Historial de pagos: cada cuenta con acumulado y saldo, con subtotal por contrato.
"""
import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from modulos.nucleo.excel_seguro import neutralizar_formulas

MONEDA = '"$" #,##0;[Red]-"$" #,##0'
PORCENTAJE = '0.00"%"'
AZUL, AZUL_CLARO, GRIS = "004B87", "E0F2FE", "F1F5F9"
_borde = Side(style="thin", color="CBD5E1")
BORDE = Border(left=_borde, right=_borde, top=_borde, bottom=_borde)

# (encabezado, ancho, formato, función que extrae el valor del contrato)
COLUMNAS_RESUMEN = [
    ("Documento", 14, None, lambda c: c["numero_documento"]),
    ("Nombre completo", 32, None, lambda c: c["nombre_completo"]),
    ("N° contrato", 14, None, lambda c: c["contrato"]),
    ("CDP", 10, None, lambda c: c.get("numero_cdp")),
    ("RP", 10, None, lambda c: c.get("numero_rp")),
    ("Supervisor", 26, None, lambda c: c.get("nombre_supervisor")),
    ("Fecha inicio", 12, None, lambda c: c["resumen"]["fecha_inicio"]),
    ("Terminación inicial", 13, None, lambda c: c["resumen"]["fecha_terminacion_inicial"]),
    ("Terminación vigente", 13, None, lambda c: c["resumen"]["fecha_terminacion_vigente"]),
    ("Duración pactada", 18, None, lambda c: c["resumen"]["duracion_texto"]),
    ("Meses de adición", 10, "0", lambda c: c["resumen"]["meses_adicion"]),
    ("Días de adición", 10, "0", lambda c: c["resumen"]["dias_adicion"]),
    ("Valor inicial", 16, MONEDA, lambda c: c["resumen"]["valor_inicial"]),
    ("Valor adiciones", 16, MONEDA, lambda c: c["resumen"]["valor_adiciones"]),
    ("MONTO TOTAL CONTRATO", 18, MONEDA, lambda c: c["resumen"]["monto_total_contrato"]),
    ("MONTO TOTAL PAGADO", 18, MONEDA, lambda c: c["resumen"]["monto_total_pagado"]),
    ("MONTO NO COBRADO", 16, MONEDA, lambda c: c["resumen"]["monto_no_cobrado"]),
    ("Saldo sin ejecutar", 16, MONEDA, lambda c: c["resumen"]["saldo_sin_ejecutar"]),
    ("Pendiente por facturar", 16, MONEDA, lambda c: c["resumen"]["pendiente_por_facturar"]),
    ("% ejecución", 11, PORCENTAJE, lambda c: c["resumen"]["porcentaje_ejecucion"]),
    ("Cuentas registradas", 11, "0", lambda c: c["resumen"]["cuentas_registradas"]),
    ("Cuentas proyectadas", 11, "0", lambda c: c["resumen"]["cuentas_proyectadas"]),
    ("Cuentas pendientes", 11, "0", lambda c: c["resumen"]["cuentas_pendientes"]),
    ("N° egresos (Tesorería)", 28, None, lambda c: ", ".join(c["resumen"].get("egresos", []))),
    ("Cuentas sin egreso", 10, "0", lambda c: c["resumen"].get("cuentas_sin_egreso", 0)),
    ("Estado", 10, None, lambda c: c["resumen"]["estado"].upper()),
    ("Link SECOP", 30, None, lambda c: c.get("link_secop")),
]
SUMAR_RESUMEN = {"Valor inicial", "Valor adiciones", "MONTO TOTAL CONTRATO", "MONTO TOTAL PAGADO",
                 "MONTO NO COBRADO", "Saldo sin ejecutar", "Pendiente por facturar", "Cuentas registradas",
                 "Cuentas proyectadas", "Cuentas pendientes", "Cuentas sin egreso"}

COLUMNAS_HISTORIAL = [
    ("Documento", 14, None, "numero_documento"), ("Nombre completo", 30, None, "nombre_completo"),
    ("N° contrato", 13, None, "contrato"), ("Cuenta N°", 9, "0", "cuenta"),
    ("N° egreso", 13, None, "numero_egreso"), ("Fecha registro", 16, None, "fecha_registro"),
    ("Meses adición", 9, "0", "adicion_contrato"), ("Días adición", 9, "0", "adicion_dias"),
    ("Terminación vigente", 13, None, "fecha_terminacion_contrato"),
    ("Pago esperado", 15, MONEDA, "pago_mensual"), ("Pago real", 15, MONEDA, "pago_real"),
    ("No cobrado", 14, MONEDA, "no_cobrado"), ("Pagado acumulado", 16, MONEDA, "pagado_acumulado"),
    ("Saldo del contrato", 16, MONEDA, "saldo_contrato"), ("% acumulado", 11, PORCENTAJE, "porcentaje_acumulado"),
    ("Observaciones", 40, None, "observaciones"), ("Registrado por", 14, None, "creado_por"),
]
SUMAR_HISTORIAL = {"Pago esperado", "Pago real", "No cobrado"}


def _encabezado(ws, fila, titulos):
    for col, titulo in enumerate(titulos, start=1):
        celda = ws.cell(row=fila, column=col, value=titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=AZUL)
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        celda.border = BORDE
    ws.row_dimensions[fila].height = 32


def _titulo(ws, texto, filtros, ultima_col):
    ws["A1"] = texto
    ws["A1"].font = Font(bold=True, size=14, color=AZUL)
    ws["A2"] = f"Generado: {datetime.now():%Y-%m-%d %H:%M}   ·   Filtros: {filtros or 'ninguno'}"
    ws["A2"].font = Font(italic=True, color="64748B")
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ultima_col)


def _fila_total(ws, fila, etiqueta, columnas, sumar, desde, hasta, relleno=GRIS):
    ws.cell(row=fila, column=1, value=etiqueta).font = Font(bold=True)
    for col, (titulo, _, formato, _) in enumerate(columnas, start=1):
        celda = ws.cell(row=fila, column=col)
        celda.fill = PatternFill("solid", fgColor=relleno)
        celda.border = BORDE
        celda.font = Font(bold=True)
        if titulo in sumar and hasta >= desde:
            letra = get_column_letter(col)
            celda.value = f"=SUM({letra}{desde}:{letra}{hasta})"
            celda.number_format = formato or "General"


def _hoja_resumen(ws, contratos, filtros):
    _titulo(ws, "Informe de seguimiento de pagos — Resumen por contrato", filtros, len(COLUMNAS_RESUMEN))
    _encabezado(ws, 4, [c[0] for c in COLUMNAS_RESUMEN])
    fila = 5
    for contrato in contratos:
        for col, (_, _, formato, valor) in enumerate(COLUMNAS_RESUMEN, start=1):
            celda = ws.cell(row=fila, column=col, value=valor(contrato))
            celda.border = BORDE
            if formato:
                celda.number_format = formato
        fila += 1
    _fila_total(ws, fila, "TOTAL GENERAL", COLUMNAS_RESUMEN, SUMAR_RESUMEN, 5, fila - 1)
    col_pct = [c[0] for c in COLUMNAS_RESUMEN].index("% ejecución") + 1
    col_total = get_column_letter([c[0] for c in COLUMNAS_RESUMEN].index("MONTO TOTAL CONTRATO") + 1)
    col_pagado = get_column_letter([c[0] for c in COLUMNAS_RESUMEN].index("MONTO TOTAL PAGADO") + 1)
    celda = ws.cell(row=fila, column=col_pct,
                    value=f"=IF({col_total}{fila}=0,0,{col_pagado}{fila}/{col_total}{fila}*100)")
    celda.number_format = PORCENTAJE
    for col, (_, ancho, _, _) in enumerate(COLUMNAS_RESUMEN, start=1):
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.freeze_panes = "D5"
    if contratos:
        ws.auto_filter.ref = f"A4:{get_column_letter(len(COLUMNAS_RESUMEN))}{fila - 1}"


def _hoja_historial(ws, contratos, filtros):
    _titulo(ws, "Historial de pagos por contrato", filtros, len(COLUMNAS_HISTORIAL))
    _encabezado(ws, 4, [c[0] for c in COLUMNAS_HISTORIAL])
    fila, filas_subtotal = 5, []
    for contrato in contratos:
        desde = fila
        for cuenta in contrato["cuentas"]:
            datos = {**cuenta, "numero_documento": contrato["numero_documento"],
                     "nombre_completo": contrato["nombre_completo"], "contrato": contrato["contrato"]}
            for col, (_, _, formato, campo) in enumerate(COLUMNAS_HISTORIAL, start=1):
                celda = ws.cell(row=fila, column=col, value=datos.get(campo))
                celda.border = BORDE
                if formato:
                    celda.number_format = formato
            fila += 1
        r = contrato["resumen"]
        monto = f"{r['monto_total_contrato']:,.0f}".replace(",", ".")
        _fila_total(ws, fila, f"Subtotal contrato {contrato['contrato']} — monto total ${monto}",
                    COLUMNAS_HISTORIAL, SUMAR_HISTORIAL,
                    desde, fila - 1, relleno=AZUL_CLARO)
        filas_subtotal.append(fila)
        fila += 2
    if filas_subtotal:
        ws.cell(row=fila, column=1, value="TOTAL GENERAL").font = Font(bold=True)
        for col, (titulo, _, formato, _) in enumerate(COLUMNAS_HISTORIAL, start=1):
            celda = ws.cell(row=fila, column=col)
            celda.fill = PatternFill("solid", fgColor=GRIS)
            celda.font = Font(bold=True)
            if titulo in SUMAR_HISTORIAL:
                letra = get_column_letter(col)
                celda.value = "=" + "+".join(f"{letra}{f}" for f in filas_subtotal)
                celda.number_format = formato
    for col, (_, ancho, _, _) in enumerate(COLUMNAS_HISTORIAL, start=1):
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.freeze_panes = "E5"


COLUMNAS_EGRESOS = [
    ("Documento", 14), ("Nombre completo", 32), ("N° contrato", 14), ("Cuenta N°", 9), ("N° egreso (Tesorería)", 18),
    ("Estado del egreso", 16), ("Fecha registro", 16), ("Pago esperado", 15), ("Pago real", 15), ("Observaciones", 40),
]
COLORES_ESTADO = {"SIN EGRESO": "FEE2E2", "REPETIDO": "FEF3C7"}


def _hoja_egresos(ws, contratos, filtros):
    """Una fila por cuenta, sin subtotales: lista para filtrar o cruzar (BUSCARV) con Tesorería."""
    _titulo(ws, "Egresos de Tesorería por cuenta", filtros, len(COLUMNAS_EGRESOS))
    _encabezado(ws, 4, [c[0] for c in COLUMNAS_EGRESOS])
    fila = 5
    for k in contratos:
        for c in k["cuentas"]:
            estado = c.get("estado_egreso", "OK")
            valores = [k["numero_documento"], k["nombre_completo"], k["contrato"], c.get("cuenta"),
                       c.get("numero_egreso") or None, estado, c.get("fecha_registro"), c.get("pago_mensual"),
                       c.get("pago_real"), c.get("observaciones")]
            for col, valor in enumerate(valores, start=1):
                celda = ws.cell(row=fila, column=col, value=valor)
                celda.border = BORDE
                if col in (8, 9):
                    celda.number_format = MONEDA
                if col == 5:
                    celda.number_format = "@"       # el egreso se conserva como texto (no pierde ceros)
            if estado in COLORES_ESTADO:
                for col in (5, 6):
                    ws.cell(row=fila, column=col).fill = PatternFill("solid", fgColor=COLORES_ESTADO[estado])
            fila += 1
    for col, (_, ancho) in enumerate(COLUMNAS_EGRESOS, start=1):
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.freeze_panes = "A5"
    if fila > 5:
        ws.auto_filter.ref = f"A4:{get_column_letter(len(COLUMNAS_EGRESOS))}{fila - 1}"
    ws.cell(row=fila + 1, column=1, value="Estado del egreso: OK · SIN EGRESO (falta registrarlo) · "
                                          "REPETIDO (el mismo número está en otra cuenta activa).").font = Font(italic=True)


def generar_informe(contratos: list, filtros: str = "") -> bytes:
    libro = Workbook()
    _hoja_resumen(libro.active, contratos, filtros)
    libro.active.title = "Resumen por contrato"
    _hoja_egresos(libro.create_sheet("Egresos"), contratos, filtros)
    _hoja_historial(libro.create_sheet("Historial de pagos"), contratos, filtros)
    for ws in libro.worksheets:
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    salida = io.BytesIO()
    neutralizar_formulas(libro)
    libro.save(salida)
    return salida.getvalue()


COLUMNAS_PLANTILLA = [
    ("numero_documento", "1000000001", "Obligatorio. Sin puntos."),
    ("nombre_completo", "JUAN PEREZ", "Obligatorio si el contrato es nuevo."),
    ("contrato", "270-2026", "Obligatorio. Documento + contrato identifican el contrato."),
    ("fecha_inicio_contrato", "2026-02-02", "AAAA-MM-DD o DD/MM/AAAA."),
    ("fecha_terminacion_contrato", "2026-07-01", "Terminación INICIAL (sin adiciones). El plazo en meses y días sale de las dos fechas."),
    ("link_secop", "https://community.secop.gov.co/...", "Debe iniciar con https://"),
    ("numero_cdp", "1234", ""), ("numero_rp", "5678", ""),
    ("nombre_supervisor", "SUPERVISOR UNO", ""), ("cedula_supervisor", "987654", ""),
    ("valor_contrato", "12935015", "Valor inicial del contrato."),
    ("cuenta", "1", "Vacío = siguiente cuenta disponible."),
    ("pago_mensual", "2587003", "Pago esperado de la cuenta."),
    ("pago_real", "2587003", "Valor efectivamente pagado."),
    ("numero_egreso", "EG-12345", "Obligatorio."),
    ("adicion_contrato", "0", "Meses de adición vigentes en esta cuenta (número entero)."),
    ("adicion_dias", "0", "Días de adición vigentes. Ej.: 1 mes y 15 días = 1 en adicion_contrato y 15 aquí."),
    ("observaciones", "PAGO NORMAL", ""),
]


def generar_plantilla() -> bytes:
    libro = Workbook()
    ws = libro.active
    ws.title = "Pagos"
    _encabezado(ws, 1, [c[0] for c in COLUMNAS_PLANTILLA])
    for col, (nombre, ejemplo, _) in enumerate(COLUMNAS_PLANTILLA, start=1):
        ws.cell(row=2, column=col, value=ejemplo)
        ws.column_dimensions[get_column_letter(col)].width = max(14, len(nombre) + 2)
    ayuda = libro.create_sheet("Instrucciones")
    ayuda.append(["Columna", "Indicación"])
    for nombre, _, nota in COLUMNAS_PLANTILLA:
        ayuda.append([nombre, nota])
    ayuda.append([])
    ayuda.append(["Reglas", "Solo se cargan cuentas nuevas. Si documento + contrato + cuenta ya existe, la fila "
                            "se omite. Nada existente se modifica ni se borra."])
    ayuda.column_dimensions["A"].width, ayuda.column_dimensions["B"].width = 28, 90
    salida = io.BytesIO()
    neutralizar_formulas(libro)
    libro.save(salida)
    return salida.getvalue()
