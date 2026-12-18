# -*- coding: utf-8 -*-
"""Excel SER124DREC con el diseño de la "Herramienta de apoyo" del Ministerio.

Hojas: Control, Incorporacion, Contratos, Polizas, Seguimiento,
ReintegroRecNoEjecutados, ReintegroRendimientos (+ Validación e Instrucciones).
Encabezados en la fila 4 y datos desde la fila 5, columnas en el orden del anexo
(campo 2 en adelante). Las columnas con códigos usan listas "1- Contrato".
"""
import io
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from modulos.nucleo.texto import normalizar_cadena
from modulos.resolucion_2026.anexo_ser124drec import POR_CLAVE, TIPO_ID_ENTIDAD, TIPOS
from modulos.nucleo.excel_seguro import neutralizar_formulas

VERDE, AZUL = "1F6E43", "004B87"
_lado = Side(style="thin", color="BFBFBF")
BORDE = Border(left=_lado, right=_lado, top=_lado, bottom=_lado)
FILAS_LISTA = 2000
TITULO = "MINISTERIO DE SALUD Y PROTECCIÓN SOCIAL\nFORMULARIO ARCHIVO PLANO SER124DREC"


def _encabezado_hoja(ws, subtitulo, detalle, titulos, anchos):
    ws["A1"], ws["A2"], ws["A3"] = TITULO, subtitulo, detalle
    ws["A1"].font = Font(bold=True, size=12, color=AZUL)
    ws["A1"].alignment = Alignment(wrap_text=True)
    ws["A2"].font, ws["A3"].font = Font(bold=True), Font(italic=True, color="555555")
    ws.row_dimensions[1].height = 32
    for col, (titulo, ancho) in enumerate(zip(titulos, anchos), start=1):
        celda = ws.cell(row=4, column=col, value=titulo)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=VERDE)
        celda.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        celda.border = BORDE
        ws.column_dimensions[get_column_letter(col)].width = ancho
    ws.row_dimensions[4].height = 60
    ws.freeze_panes = "A5"


def _opcion(opciones, codigo):
    return f"{codigo}- {opciones[codigo]}" if codigo in opciones else codigo


def _hoja_tipo(ws, tipo, filas):
    anchos = [max(12, min(45, c.largo + 4)) if c.tipo != "T" else 45 for c in tipo.campos]
    _encabezado_hoja(ws, f"Registro Tipo {tipo.numero}", tipo.titulo, [c.etiqueta for c in tipo.campos], anchos)
    for col, campo in enumerate(tipo.campos, start=1):
        letra = get_column_letter(col)
        if campo.opciones:
            lista = ",".join(_opcion(campo.opciones, k) for k in campo.opciones)
            if len(lista) < 255:
                dv = DataValidation(type="list", formula1=f'"{lista}"', allow_blank=True)
                dv.error, dv.errorTitle = "Seleccione un valor de la lista.", tipo.titulo
                ws.add_data_validation(dv)
                dv.add(f"{letra}5:{letra}{FILAS_LISTA}")
        elif campo.tipo == "D":
            dv = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{letra}5:{letra}{FILAS_LISTA}")
        else:
            dv = DataValidation(type="textLength", operator="lessThanOrEqual", formula1=str(campo.largo),
                                allow_blank=True)
            dv.error = f"Máximo {campo.largo} caracteres."
            ws.add_data_validation(dv)
            dv.add(f"{letra}5:{letra}{FILAS_LISTA}")
    for r, fila in enumerate(filas, start=5):
        for col, campo in enumerate(tipo.campos, start=1):
            valor = fila.get(campo.columna)
            if campo.opciones and valor not in (None, ""):
                valor = _opcion(campo.opciones, str(valor))
            celda = ws.cell(row=r, column=col, value=valor)
            celda.border = BORDE
            if campo.tipo == "D":
                celda.number_format = "0.00"
            elif campo.tipo in ("A", "N", "F"):
                celda.number_format = "@"


def _hoja_control(ws, parametros, inicio, fin, total):
    titulos = ["Tipo de identificación de la entidad que reporta", "Número de identificación de la entidad",
               "Fecha inicial del período", "Fecha final del período", "Número total de registros de detalle"]
    _encabezado_hoja(ws, "Registro Tipo 1", "Registro de control", titulos, [22, 24, 18, 18, 22])
    valores = [parametros.get("pisis_tipo_id"), parametros.get("pisis_num_id"), inicio, fin, total]
    for col, valor in enumerate(valores, start=1):
        ws.cell(row=5, column=col, value=valor).number_format = "@"
    dv = DataValidation(type="list", formula1=f'"{",".join(TIPO_ID_ENTIDAD)}"')
    ws.add_data_validation(dv)
    dv.add("A5")


def libro(datos_por_tipo: dict, parametros: dict, inicio="", fin="", hallazgos=None) -> bytes:
    """Excel con datos (``datos_por_tipo`` vacío → plantilla)."""
    wb = Workbook()
    total = sum(len(v) for v in datos_por_tipo.values())
    _hoja_control(wb.active, parametros, inicio, fin, total if datos_por_tipo else "")
    wb.active.title = "Control"
    for numero, tipo in TIPOS.items():
        _hoja_tipo(wb.create_sheet(tipo.hoja), tipo, datos_por_tipo.get(numero, []))
    if hallazgos is not None:
        ws = wb.create_sheet("Validacion")
        _encabezado_hoja(ws, "Validación según el anexo técnico", f"Generado {datetime.now():%Y-%m-%d %H:%M}",
                         ["Registro tipo", "Id interno", "Hallazgo"], [14, 12, 110])
        if not hallazgos:
            ws.cell(row=5, column=3, value="Sin hallazgos: la información cumple las reglas revisadas.")
        for r, h in enumerate(hallazgos, start=5):
            ws.cell(row=r, column=1, value=h.get("tipo"))
            ws.cell(row=r, column=2, value=h.get("fila"))
            ws.cell(row=r, column=3, value=h.get("mensaje"))
    ayuda = wb.create_sheet("Instrucciones")
    ayuda.column_dimensions["A"].width = 120
    for r, texto in enumerate([
        "Diligencie una fila por registro desde la fila 5 de cada hoja; no cambie el orden de las columnas.",
        "Indicador: I = nuevo, A = corrige un reporte previo, E = anula, NA = ya reportado (deje vacío el detalle).",
        "Valores: sin separador de miles y con punto decimal. Fechas: AAAA-MM-DD.",
        "Textos en MAYÚSCULAS, sin tildes y sin el carácter '|'. La plataforma los normaliza al cargar.",
        "Al cargar el archivo, primero se revisa y luego se confirma: solo entran registros nuevos y válidos.",
    ], start=1):
        ayuda.cell(row=r, column=1, value=texto)
    salida = io.BytesIO()
    neutralizar_formulas(wb)
    wb.save(salida)
    return salida.getvalue()


def _tipo_de_hoja(nombre: str):
    clave = normalizar_cadena(nombre).replace(" ", "")
    for tipo in TIPOS.values():
        if clave in (normalizar_cadena(tipo.hoja), tipo.clave.replace("_", ""), f"rt{tipo.numero}",
                     f"tipo{tipo.numero}"):
            return tipo
    return POR_CLAVE.get(clave)


def leer_libro(contenido: bytes) -> dict:
    """Lee un Excel con hojas por tipo (formato de esta app o del Ministerio)."""
    wb = load_workbook(io.BytesIO(contenido), data_only=True, read_only=True)
    filas = {n: [] for n in TIPOS}
    for ws in wb.worksheets:
        tipo = _tipo_de_hoja(ws.title)
        if not tipo:
            continue
        encabezado = None
        for r, valores in enumerate(ws.iter_rows(values_only=True), start=1):
            primero = normalizar_cadena(valores[0] if valores else "")
            if encabezado is None:
                if "id recurso" in primero or "idrecurso" in primero:
                    encabezado = r
                if r > 15 and encabezado is None:
                    break
                continue
            if not any(v not in (None, "") for v in valores[:len(tipo.campos)]):
                continue
            fila = {c.columna: (valores[i] if i < len(valores) else None) for i, c in enumerate(tipo.campos)}
            for k, v in fila.items():
                if isinstance(v, datetime):
                    fila[k] = v.date().isoformat()
            fila["_origen"] = f"hoja {ws.title}, fila {r}"
            filas[tipo.numero].append(fila)
    wb.close()
    return filas
