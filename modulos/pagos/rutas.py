# -*- coding: utf-8 -*-
"""API REST v1 del seguimiento de pagos (uso interno de la página, con sesión JWT).

Lectura y registro: administrador y coordinador. Papelera y cargue: administrador.
Documentación: docs/API_PAGOS.md
"""
import logging
import re
from functools import wraps

from flask import Blueprint, Response, request

from modulos.nucleo.extensiones import limiter
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import ADMIN, GESTORES, roles_requeridos
from modulos.pagos import cargue, servicio
from modulos.pagos.excel import generar_informe, generar_plantilla
from modulos.pagos.servicio import ErrorNegocio

pagos_bp = Blueprint("pagos", __name__, url_prefix="/api/v1/pagos")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
TAMANOS = (5, 10, 25, 50, 100)


def negocio(funcion):
    """Convierte ``ErrorNegocio`` en respuesta JSON con su mensaje y código."""
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except ErrorNegocio as exc:
            return error(str(exc), exc.status, **exc.extra)
    return envoltura


def _filtros():
    a = request.args
    return {"texto": a.get("q", ""), "documento": a.get("documento", ""), "contrato": a.get("contrato", ""),
            "estado": a.get("estado", "todos")}


def _cuerpo():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ErrorNegocio("El cuerpo de la solicitud debe ser JSON.")
    return datos


def _archivo():
    archivo = request.files.get("archivo")
    if not archivo or not archivo.filename:
        raise ErrorNegocio("Seleccione un archivo.")
    return archivo


def _descarga(contenido: bytes, nombre: str, tipo=XLSX):
    nombre = re.sub(r"[^A-Za-z0-9_.-]", "_", nombre)
    return Response(contenido, mimetype=tipo, headers={"Content-Disposition": f"attachment; filename={nombre}"})


# --- Consultas -------------------------------------------------------------------------
@pagos_bp.get("/contratos")
@roles_requeridos(*GESTORES)
def listar_contratos(usuario):
    contratos, totales = servicio.consultar(**_filtros())
    pedido = request.args.get("tamano", "10")
    if pedido == "todos":
        tamano = max(len(contratos), 1)
    else:
        tamano = int(pedido) if pedido.isdigit() and int(pedido) in TAMANOS else 10
    paginas = max((len(contratos) + tamano - 1) // tamano, 1)
    pagina_txt = request.args.get("pagina", "1")
    pagina = min(max(int(pagina_txt) if pagina_txt.isdigit() else 1, 1), paginas)
    inicio = (pagina - 1) * tamano
    return ok(data=contratos[inicio:inicio + tamano], totales=totales, pagina=pagina, paginas=paginas,
              tamano=tamano, total=len(contratos))


@pagos_bp.get("/contrato")
@roles_requeridos(*GESTORES)
def ver_contrato(usuario):
    contrato = servicio.obtener_contrato(request.args.get("documento"), request.args.get("contrato"))
    return ok(data=contrato, existe=contrato is not None)


@pagos_bp.get("/informe.xlsx")
@roles_requeridos(*GESTORES)
@limiter.limit("30 per minute")
def informe_excel(usuario):
    filtros = _filtros()
    contratos, _ = servicio.consultar(**filtros)
    descripcion = ", ".join(f"{k}={v}" for k, v in filtros.items() if v and v != "todos")
    nombre = "Informe_Pagos"
    if filtros["documento"] and filtros["contrato"] and len(contratos) == 1:
        nombre += f"_{contratos[0]['contrato']}_{contratos[0]['numero_documento']}"
    logging.info("Informe de pagos descargado por %s (%s contratos)", usuario.nombre, len(contratos))
    return _descarga(generar_informe(contratos, descripcion), f"{nombre}.xlsx")


@pagos_bp.get("/plantilla.xlsx")
@roles_requeridos(*GESTORES)
def plantilla(usuario):
    return _descarga(generar_plantilla(), "Plantilla_Cargue_Pagos.xlsx")


# --- Registro y edición -----------------------------------------------------------------
@pagos_bp.post("/cuentas")
@roles_requeridos(*GESTORES)
@negocio
def crear_cuenta(usuario):
    contrato, advertencias = servicio.registrar_cuenta(_cuerpo(), usuario.nombre)
    return ok("Cuenta registrada.", 201, data=contrato, advertencias=advertencias)


@pagos_bp.put("/cuentas/<int:pid>")
@roles_requeridos(*GESTORES)
@negocio
def actualizar_cuenta(pid, usuario):
    return ok("Cuenta actualizada.", data=servicio.editar_cuenta(pid, _cuerpo(), usuario.nombre))


@pagos_bp.put("/contrato")
@roles_requeridos(*GESTORES)
@negocio
def actualizar_contrato(usuario):
    datos = _cuerpo()
    original = datos.get("original") or {}
    contrato = servicio.editar_contrato(original.get("numero_documento"), original.get("contrato"),
                                        datos, usuario.nombre)
    return ok("Datos del contrato actualizados en todas sus cuentas.", data=contrato)


# --- Papelera (nunca se borra definitivamente) ----------------------------------------------
@pagos_bp.delete("/cuentas/<int:pid>")
@roles_requeridos(ADMIN)
@negocio
def eliminar_cuenta(pid, usuario):
    servicio.eliminar_cuenta(pid, usuario.nombre)
    logging.info("Cuenta de pago %s enviada a la papelera por %s", pid, usuario.nombre)
    return ok("Cuenta enviada a la papelera. Puede restaurarla desde 'Papelera'.")


@pagos_bp.post("/cuentas/<int:pid>/restaurar")
@roles_requeridos(ADMIN)
@negocio
def restaurar_cuenta(pid, usuario):
    servicio.restaurar_cuenta(pid, usuario.nombre)
    return ok("Cuenta restaurada.")


@pagos_bp.get("/papelera")
@roles_requeridos(ADMIN)
def papelera(usuario):
    filas, _ = servicio.consultar(texto=request.args.get("q", ""), papelera=True)
    return ok(data=sorted(filas, key=lambda f: f["eliminado_en"] or "", reverse=True))


# --- Cargue masivo ----------------------------------------------------------------------------
@pagos_bp.post("/cargue/previsualizar")
@roles_requeridos(ADMIN)
@limiter.limit("20 per minute")
@negocio
def cargue_previsualizar(usuario):
    return ok("Revisión lista. Nada se ha guardado todavía.", **cargue.previsualizar(_archivo(), usuario.nombre))


@pagos_bp.post("/cargue/confirmar")
@roles_requeridos(ADMIN)
@limiter.limit("10 per minute")
@negocio
def cargue_confirmar(usuario):
    resultado = cargue.confirmar(_archivo(), usuario.nombre)
    logging.info("Cargue de pagos por %s: %s", usuario.nombre, resultado["resumen"])
    return ok(f"Cargue terminado: {resultado['resumen']['nuevas']} cuentas nuevas.", **resultado)
