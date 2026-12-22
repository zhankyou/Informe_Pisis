# -*- coding: utf-8 -*-
"""API de integración (solo lectura) para que otra página consulte pagos.

Autenticación: cabecera ``X-API-Key`` con una llave de ``INTEGRACION_API_KEYS``.
Los orígenes del navegador autorizados se configuran en ``CORS_ORIGENES``.
Documentación: docs/API_PAGOS.md
"""
import hmac
import logging
from functools import wraps

from flask import Blueprint, g, request

from modulos.nucleo.config import LLAVES_INTEGRACION, ORIGENES_CORS
from modulos.nucleo.extensiones import limiter
from modulos.nucleo.respuestas import error, ok
from modulos.pagos import servicio

VERSION_API = "1.0"
integracion_bp = Blueprint("integracion", __name__, url_prefix="/api/v1/integracion")


def _sistema_de_llave(llave: str):
    for clave, sistema in LLAVES_INTEGRACION.items():
        if hmac.compare_digest(clave.encode(), llave.encode()):
            return sistema
    return None


def llave_requerida(funcion):
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        if not LLAVES_INTEGRACION:
            return error("La integración está deshabilitada (no hay llaves configuradas).", 503)
        sistema = _sistema_de_llave(request.headers.get("X-API-Key", ""))
        if not sistema:
            return error("Llave de integración inválida.", 401)
        g.sistema_integracion = sistema
        logging.info("[INTEGRACIÓN] %s consultó %s", sistema, request.full_path)
        return funcion(*args, **kwargs)
    return envoltura


def _llave_limite():
    return request.headers.get("X-API-Key", "")[:12] or request.remote_addr


@integracion_bp.after_request
def _cors(respuesta):
    origen = request.headers.get("Origin")
    if origen and origen in ORIGENES_CORS:
        respuesta.headers["Access-Control-Allow-Origin"] = origen
        respuesta.headers["Vary"] = "Origin"
        respuesta.headers["Access-Control-Allow-Headers"] = "X-API-Key, Content-Type"
        respuesta.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return respuesta


def _publico(contrato: dict, con_historial: bool) -> dict:
    """Vista externa: sin datos de auditoría interna."""
    salida = {k: v for k, v in contrato.items() if k not in ("cuentas", "ultima_actividad")}
    if con_historial:
        salida["historial"] = [
            {k: c.get(k) for k in ("cuenta", "numero_egreso", "fecha_registro", "pago_mensual", "pago_real",
                                   "no_cobrado", "pagado_acumulado", "saldo_contrato", "adicion_contrato", "adicion_dias",
                                   "fecha_terminacion_contrato", "observaciones")}
            for c in contrato["cuentas"]]
    return salida


@integracion_bp.route("/salud", methods=["GET"])
def salud():
    return ok("Servicio disponible.", version=VERSION_API, integracion_activa=bool(LLAVES_INTEGRACION))


@integracion_bp.route("/pagos/contratos", methods=["GET"])
@llave_requerida
@limiter.limit("60 per minute", key_func=_llave_limite)
def contratos():
    documento, contrato = request.args.get("documento", ""), request.args.get("contrato", "")
    if not documento and not contrato:
        return error("Indique 'documento' y/o 'contrato' para consultar.")
    lista, totales = servicio.consultar(documento=documento, contrato=contrato,
                                        estado=request.args.get("estado", "todos"))
    detalle = request.args.get("historial") in ("1", "true", "si")
    return ok(data=[_publico(c, detalle) for c in lista[:200]], totales=totales, total=len(lista))


@integracion_bp.route("/pagos/contrato", methods=["GET"])
@llave_requerida
@limiter.limit("60 per minute", key_func=_llave_limite)
def contrato():
    datos = servicio.obtener_contrato(request.args.get("documento"), request.args.get("contrato"))
    if not datos:
        return error("No existe un contrato con ese documento y número.", 404)
    return ok(data=_publico(datos, True))
