# -*- coding: utf-8 -*-
"""API SER124DREC (/api/ser124drec): especificación, registros, cargue y exportación.

Lectura: administrador y coordinador. Escritura, cargue y papelera: administrador.
"""
import logging
from functools import wraps

from flask import Blueprint, Response, request

from modulos.nucleo import parametros
from modulos.nucleo.db import engine
from modulos.nucleo.extensiones import limiter
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import ADMIN, GESTORES, roles_requeridos
from modulos.nucleo.texto import p_dat
from modulos.resolucion_2026 import excel_ser124drec as excel
from modulos.resolucion_2026 import repositorio_ser as repo
from modulos.resolucion_2026 import servicio_ser as servicio
from modulos.resolucion_2026 import txt_ser124drec as txt
from modulos.resolucion_2026.anexo_ser124drec import TIPOS, como_json
from modulos.resolucion_2026.servicio_ser import ErrorSer

ser124_bp = Blueprint("ser124drec", __name__, url_prefix="/api/ser124drec")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def negocio(funcion):
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except ErrorSer as exc:
            return error(str(exc), exc.status, errores=exc.errores)
    return envoltura


def _descarga(contenido, nombre, tipo):
    return Response(contenido, mimetype=tipo, headers={"Content-Disposition": f"attachment; filename={nombre}"})


def _json():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ErrorSer("El cuerpo debe ser JSON.")
    return datos


# --- Especificación y consultas ------------------------------------------------------------
@ser124_bp.get("/especificacion")
@roles_requeridos(*GESTORES)
def especificacion(usuario):
    with engine.connect() as conn:
        recursos = repo.recursos(conn)
    return ok(spec=como_json(), recursos=recursos, parametros=parametros.obtener())


@ser124_bp.get("/resumen")
@roles_requeridos(*GESTORES)
def resumen(usuario):
    """Cantidad de registros por tipo para un recurso (tarjetas de la página)."""
    rec, per = request.args.get("id_recurso", ""), request.args.get("periodo", "")
    with engine.connect() as conn:
        conteo = {n: len(repo.listar(conn, t, id_recurso=rec, periodo=per)) for n, t in TIPOS.items()}
    return ok(data=conteo)


@ser124_bp.get("/registros/<tipo>")
@roles_requeridos(*GESTORES)
@negocio
def listar(tipo, usuario):
    t = servicio.tipo_o_error(tipo)
    a = request.args
    with engine.connect() as conn:
        filas = repo.listar(conn, t, a.get("id_recurso", ""), a.get("periodo", ""), a.get("q", "").strip()[:60],
                            limite=5000)
    return ok(data=filas, total=len(filas))


@ser124_bp.post("/registros/<tipo>")
@roles_requeridos(ADMIN)
@negocio
def crear(tipo, usuario):
    rid, avisos = servicio.registrar(tipo, _json(), usuario.nombre)
    return ok("Registro guardado.", 201, id=rid, advertencias=avisos)


@ser124_bp.put("/registros/<tipo>/<int:rid>")
@roles_requeridos(ADMIN)
@negocio
def actualizar(tipo, rid, usuario):
    return ok("Registro actualizado.", advertencias=servicio.editar(tipo, rid, _json(), usuario.nombre))


@ser124_bp.delete("/registros/<tipo>/<int:rid>")
@roles_requeridos(ADMIN)
@negocio
def eliminar(tipo, rid, usuario):
    servicio.eliminar(tipo, rid, usuario.nombre)
    logging.info("SER124DREC %s/%s enviado a la papelera por %s", tipo, rid, usuario.nombre)
    return ok("Registro enviado a la papelera.")


@ser124_bp.get("/papelera")
@roles_requeridos(ADMIN)
def ver_papelera(usuario):
    with engine.connect() as conn:
        return ok(data=repo.papelera(conn))


@ser124_bp.post("/papelera/<int:pid>/restaurar")
@roles_requeridos(ADMIN)
@negocio
def restaurar(pid, usuario):
    servicio.restaurar(pid)
    return ok("Registro restaurado.")


# --- Cargue masivo -----------------------------------------------------------------------
def _leer_archivo():
    archivo = request.files.get("archivo")
    if not archivo or not archivo.filename:
        raise ErrorSer("Seleccione un archivo.")
    nombre, contenido = archivo.filename.lower(), archivo.read()
    if nombre.endswith((".xlsx", ".xlsm")):
        try:
            return excel.leer_libro(contenido)
        except Exception:
            raise ErrorSer("No se pudo leer el Excel. Use la plantilla SER124DREC.")
    if nombre.endswith(".txt"):
        return txt.leer_txt(contenido.decode("cp1252", errors="replace"))
    raise ErrorSer("Formato no soportado: use la plantilla Excel (.xlsx) o un TXT SER124DREC.")


def _cargue(confirmar: bool, usuario):
    f = request.form
    defectos = {k: f.get(k).strip().upper() for k in ("id_recurso", "nit_entidad") if f.get(k)}
    return servicio.cargar(_leer_archivo(), usuario.nombre, servicio.periodo_valido(f.get("periodo")),
                           defectos, confirmar)


@ser124_bp.post("/cargue/previsualizar")
@roles_requeridos(ADMIN)
@limiter.limit("20 per minute")
@negocio
def cargue_previsualizar(usuario):
    return ok("Revisión lista: todavía no se ha guardado nada.", **_cargue(False, usuario))


@ser124_bp.post("/cargue/confirmar")
@roles_requeridos(ADMIN)
@limiter.limit("10 per minute")
@negocio
def cargue_confirmar(usuario):
    resultado = _cargue(True, usuario)
    logging.info("Cargue SER124DREC por %s: %s", usuario.nombre, resultado["resumen"])
    return ok(f"Cargue terminado: {resultado['resumen']['nuevas']} registros nuevos.", **resultado)


@ser124_bp.get("/plantilla.xlsx")
@roles_requeridos(*GESTORES)
def plantilla(usuario):
    return _descarga(excel.libro({}, parametros.obtener()), "Plantilla_SER124DREC.xlsx", XLSX)


# --- Exportación ---------------------------------------------------------------------------
def _exportar_params():
    a = request.args
    rec = a.get("id_recurso", "").strip().upper()
    if not rec:
        raise ErrorSer("Seleccione el ID Recurso.")
    return rec, p_dat(a.get("fecha_corte")) or "", a.get("modo", "periodo") != "todos"


@ser124_bp.get("/validar")
@roles_requeridos(*GESTORES)
@negocio
def validar(usuario):
    rec, corte, solo = _exportar_params()
    with engine.connect() as conn:
        _, _, res = txt.generar(conn, rec, corte, parametros.obtener(), solo)
    return ok(data=res)


@ser124_bp.get("/exportar.txt")
@roles_requeridos(*GESTORES)
@negocio
def exportar_txt(usuario):
    rec, corte, solo = _exportar_params()
    with engine.connect() as conn:
        nombre, contenido, res = txt.generar(conn, rec, corte, parametros.obtener(), solo)
    logging.info("TXT %s generado por %s (%s registros)", nombre, usuario.nombre, res["total_detalle"])
    return _descarga(contenido, nombre, "text/plain; charset=windows-1252")


@ser124_bp.get("/exportar.xlsx")
@roles_requeridos(*GESTORES)
@negocio
def exportar_xlsx(usuario):
    rec, corte, solo = _exportar_params()
    params = parametros.obtener()
    inicio, fin = txt.periodo_corte(corte)
    with engine.connect() as conn:
        nombre, _, res = txt.generar(conn, rec, corte, params, solo)
        datos = txt.recolectar(conn, rec, f"{fin:%Y-%m}" if solo else "")
    contenido = excel.libro(datos, params, inicio.isoformat(), fin.isoformat(), res["hallazgos"])
    return _descarga(contenido, nombre.replace(".txt", ".xlsx"), XLSX)
