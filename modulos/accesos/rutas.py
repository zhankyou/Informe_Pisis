# -*- coding: utf-8 -*-
"""Inicio de sesión y solicitudes de acceso PISIS."""
import hmac
import json
import logging

from flask import Blueprint, Response, request
from sqlalchemy import text
from werkzeug.security import check_password_hash

from modulos.accesos.acceso_db import procesar_y_guardar_solicitud
from modulos.accesos.email_service import enviar_correo_aval, enviar_correo_denegacion
from modulos.accesos.notificaciones import notificar_nuevo_registro
from modulos.accesos.pdf_acceso import generar_documento_pdf
from modulos.nucleo.db import engine
from modulos.nucleo.extensiones import limiter
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import ADMIN, GESTORES, generar_token_jwt, normalizar_rol, roles_requeridos
from modulos.nucleo.texto import normalizar_cadena

accesos_bp = Blueprint("accesos", __name__)

COLUMNAS_SOLICITUD = (
    "id, sistema, programa, territorio, microterritorio, tipo_documento, numero_documento, nombre_completo, "
    "primer_nombre, segundo_nombre, primer_apellido, segundo_apellido, fecha_nacimiento, nacionalidad, sexo, "
    "celular, correo, regimen, eapb, perfil_profesional, numero_contrato, objeto_contrato, fecha_contrato, "
    "fecha_finalizacion_contrato, valor_contrato, seguridad_social_url, datos_adicionales, fecha_solicitud"
)
CAMPOS_FECHA = ("fecha_nacimiento", "fecha_solicitud", "fecha_contrato", "fecha_finalizacion_contrato")


def _clave_valida(usuario_db, clave: str) -> bool:
    hash_guardado = str(usuario_db.get("password_hash") or "")
    if hash_guardado.startswith(("pbkdf2:", "scrypt:")):
        return check_password_hash(hash_guardado, clave)
    # Compatibilidad con cuentas antiguas sin hash (comparación en tiempo constante).
    plano = str(usuario_db.get("password") or usuario_db.get("clave") or hash_guardado)
    return bool(plano) and hmac.compare_digest(plano.encode(), clave.encode())


@accesos_bp.route("/api/auth/login", methods=["POST"])
@limiter.limit("10 per minute")
def api_login():
    datos = request.get_json(silent=True) or {}
    usuario, clave = str(datos.get("username", "")).strip(), str(datos.get("password", "")).strip()
    if not usuario or not clave:
        return error("Credenciales incompletas.")
    with engine.connect() as conn:
        fila = conn.execute(
            text("SELECT * FROM usuarios WHERE LOWER(TRANSLATE(username, 'áéíóúÁÉÍÓÚ', 'aeiouAEIOU')) = :u"),
            {"u": normalizar_cadena(usuario)},
        ).mappings().fetchone()
    if not fila or fila.get("activo") is False or not _clave_valida(fila, clave):
        logging.info("Intento de ingreso fallido para '%s' desde %s", usuario[:50], request.remote_addr)
        return error("Credenciales inválidas.", 401)
    rol = normalizar_rol(fila.get("rol"))
    nombre = fila.get("username") or usuario
    return ok("Bienvenido.", token=generar_token_jwt(nombre, rol), rol=rol, username=nombre)


@accesos_bp.route("/api/guardar_acceso", methods=["POST"])
@limiter.limit("10 per hour")
def api_guardar_acceso():
    fd = request.form.to_dict()
    if fd.get("validacion_bot_oculta", "") or not str(fd.get("correo", "")).strip():
        return error("Datos inválidos.")
    if procesar_y_guardar_solicitud(fd, request.files.get("seguridad_social")):
        notificar_nuevo_registro(
            "Formulario de Acceso",
            f"👤 *{fd.get('nombre_completo') or fd.get('numero_documento')}*\n📧 *{fd.get('correo')}*")
        return ok("Solicitud registrada.")
    return error("Error al guardar.", 500)


@accesos_bp.route("/api/descargar_pdf_acceso", methods=["POST"])
@limiter.limit("120 per hour")
def api_descargar_pdf_acceso():
    datos = request.get_json(silent=True) or {}
    documento = "".join(c for c in str(datos.get("numero_documento", "000")) if c.isalnum())[:20] or "000"
    return Response(generar_documento_pdf(datos), mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment;filename=Solicitud_{documento}.pdf"})


@accesos_bp.route("/api/listar_accesos", methods=["GET"])
@roles_requeridos(*GESTORES)
def api_listar_accesos(usuario):
    with engine.connect() as conn:
        filas = [dict(r) for r in conn.execute(
            text(f"SELECT {COLUMNAS_SOLICITUD} FROM solicitudes_acceso ORDER BY id DESC")).mappings()]
    for d in filas:
        for campo in CAMPOS_FECHA:
            d[campo] = str(d[campo]) if d.get(campo) else None
        extra = d.get("datos_adicionales")
        if extra:
            d.update(json.loads(extra) if isinstance(extra, str) else extra)
    return ok(data=filas)


def _solicitud(rid):
    with engine.connect() as conn:
        return conn.execute(
            text("SELECT correo, nombre_completo, primer_nombre FROM solicitudes_acceso WHERE id = :id"),
            {"id": rid}).mappings().fetchone()


@accesos_bp.route("/api/eliminar_acceso/<int:rid>", methods=["DELETE"])
@roles_requeridos(ADMIN)
def api_eliminar_acceso(rid, usuario):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM solicitudes_acceso WHERE id = :id"), {"id": rid})
    logging.info("Solicitud de acceso %s eliminada por %s", rid, usuario.nombre)
    return ok("Eliminado.")


@accesos_bp.route("/api/enviar_aval/<int:rid>", methods=["POST"])
@roles_requeridos(*GESTORES)
def api_enviar_aval(rid, usuario):
    sol = _solicitud(rid)
    if sol and enviar_correo_aval(sol["correo"], sol["nombre_completo"] or sol.get("primer_nombre", "")):
        return ok("Aval enviado.")
    return error("Error enviando correo.", 500)


@accesos_bp.route("/api/denegar_acceso/<int:rid>", methods=["POST"])
@roles_requeridos(*GESTORES)
def api_denegar_acceso(rid, usuario):
    sol = _solicitud(rid)
    if not sol or not sol["correo"]:
        return error("Registro no encontrado o sin correo.", 404)
    if not enviar_correo_denegacion(sol["correo"], sol["nombre_completo"] or sol.get("primer_nombre", "")):
        return error("Error enviando correo de denegación.", 500)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM solicitudes_acceso WHERE id = :id"), {"id": rid})
    return ok(f"Acceso denegado. Correo enviado a {sol['correo']} y registro eliminado.")
