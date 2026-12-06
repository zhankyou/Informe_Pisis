# -*- coding: utf-8 -*-
"""API del centro de reportes. Solo administrador y coordinador."""
import io
import logging
import re
import zipfile
from datetime import date

from flask import Blueprint, Response, request

from modulos.cronograma import anexo2
from modulos.indicadores.reporte import excel_indicadores, valores_componentes
from modulos.nucleo import parametros
from modulos.nucleo.db import engine
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import ADMIN, GESTORES, roles_requeridos
from modulos.pagos import servicio as pagos
from modulos.pagos.excel import generar_informe
from modulos.ponderacion import reporte as ponderacion
from modulos.reportes import formatos_ministerio as formatos
from modulos.resolucion_2026 import excel_ser124drec, txt_ser124drec
from modulos.resolucion_2026.recursos import resumen_recursos

reportes_bp = Blueprint("reportes", __name__, url_prefix="/api/reportes")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _descarga(contenido, nombre, tipo=XLSX):
    return Response(contenido, mimetype=tipo, headers={"Content-Disposition": f"attachment; filename={nombre}"})


def _recurso():
    rec = request.args.get("id_recurso", "").strip().upper()
    return rec if re.fullmatch(r"ID[0-9A-Z]{10}", rec) else ""


def _mes():
    m = request.args.get("mes", "")[:7]
    return m if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", m) else date.today().strftime("%Y-%m")


def _resumen_de(conn, rec):
    return next((r for r in resumen_recursos(conn) if r["id_recurso"] == rec), {})


@reportes_bp.get("/parametros")
@roles_requeridos(*GESTORES)
def ver_parametros(usuario):
    return ok(data=parametros.obtener(), etiquetas=parametros.ETIQUETAS)


@reportes_bp.put("/parametros")
@roles_requeridos(ADMIN)
def guardar_parametros(usuario):
    errores = parametros.guardar(request.get_json(silent=True) or {}, usuario.nombre)
    return error("Revise los datos.", 422, errores=errores) if errores else ok("Datos de la entidad guardados.")


@reportes_bp.get("/item13.xlsx")
@roles_requeridos(*GESTORES)
def item13(usuario):
    rec = _recurso()
    if not rec:
        return error("Seleccione el ID Recurso.")
    with engine.connect() as conn:
        contenido = formatos.item13(conn, rec, parametros.obtener())
    return _descarga(contenido, f"Item13_Ejecucion_Financiera_{rec}.xlsx")


@reportes_bp.get("/anexo3.xlsx")
@roles_requeridos(*GESTORES)
def anexo3(usuario):
    rec, mes = _recurso(), _mes()
    if not rec:
        return error("Seleccione el ID Recurso.")
    with engine.connect() as conn:
        contenido = formatos.anexo3(conn, rec, parametros.obtener(), _resumen_de(conn, rec),
                                    valores_componentes(conn, mes), mes)
    return _descarga(contenido, f"Anexo3_Ejecucion_Financiera_Tecnica_{rec}_{mes}.xlsx")


@reportes_bp.get("/paquete.zip")
@roles_requeridos(*GESTORES)
def paquete(usuario):
    """Todos los reportes del recurso y del mes en un ZIP (cada uno con su formato)."""
    rec, mes = _recurso(), _mes()
    if not rec:
        return error("Seleccione el ID Recurso.")
    corte = txt_ser124drec.periodo_corte(f"{mes}-01")[1].isoformat()
    params = parametros.obtener()
    archivos = {}
    with engine.connect() as conn:
        archivos[f"Item13_Ejecucion_Financiera_{rec}.xlsx"] = formatos.item13(conn, rec, params)
        archivos[f"Anexo3_Ejecucion_Financiera_Tecnica_{rec}_{mes}.xlsx"] = formatos.anexo3(
            conn, rec, params, _resumen_de(conn, rec), valores_componentes(conn, mes), mes)
        nombre_txt, contenido_txt, res = txt_ser124drec.generar(conn, rec, corte, params, True)
        archivos[nombre_txt] = contenido_txt
        datos = txt_ser124drec.recolectar(conn, rec, mes)
        archivos[nombre_txt.replace(".txt", ".xlsx")] = excel_ser124drec.libro(
            datos, params, f"{mes}-01", corte, res["hallazgos"])
        archivos[f"Indicadores_APS_{mes}.xlsx"] = excel_indicadores(conn, mes)
        archivos["Reporte_Ponderacion_TODAS.xlsx"] = ponderacion.excel(ponderacion.registros(conn))
    with engine.begin() as conn:
        anexo2.asegurar_esquema(conn)
        archivos[f"Anexo2_Cronograma_Despliegue_EBS_{mes[:4]}.xlsx"] = anexo2.generar(conn, int(mes[:4]), params)
    contratos, _ = pagos.consultar()
    archivos["Informe_Seguimiento_Pagos.xlsx"] = generar_informe(contratos, "todos los contratos")
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in archivos.items():
            z.writestr(nombre, contenido)
    logging.info("Paquete de reportes %s %s descargado por %s", rec, mes, usuario.nombre)
    return _descarga(salida.getvalue(), f"Reportes_PISIS_{rec}_{mes}.zip", "application/zip")
