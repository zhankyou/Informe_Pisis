# -*- coding: utf-8 -*-
"""Guardia global: autenticación de /api, cabeceras de seguridad y errores JSON.

Regla: toda ruta ``/api/...`` exige sesión (JWT), salvo la lista blanca de
``RUTAS_PUBLICAS``. Así una ruta nueva nace protegida aunque se olvide el
decorador. La API de integración (``/api/v1/integracion``) usa su propia llave.
"""
import logging
import re

from flask import g, request
from werkzeug.exceptions import HTTPException

from modulos.nucleo.config import MAX_CARGA_MB
from modulos.nucleo.respuestas import DATO_INVALIDO, error, error_interno
from modulos.nucleo.seguridad import decodificar_token, token_de_peticion

# (métodos, patrón) que se pueden usar sin iniciar sesión.
RUTAS_PUBLICAS = [
    ({"POST"}, r"/api/auth/login"),
    ({"POST"}, r"/api/guardar_acceso"),                       # formulario público de acceso
    ({"POST"}, r"/api/descargar_pdf_acceso"),                 # PDF de la solicitud recién diligenciada
    ({"POST"}, r"/api/indicadores_cobertura/auth"),           # ingreso con código del territorio
    ({"GET"}, r"/api/indicadores_(cobertura|componentes)/datos"),
    ({"GET"}, r"/api/cronograma(/.*)?"),                      # cronograma visible para todos
    ({"GET"}, r"/api/tablero/resumen"),                       # tablero público (solo cifras agregadas)
    ({"GET"}, r"/api/indicadores_(cobertura|componentes)/catalogo"),
    ({"GET", "POST"}, r"/api/informe_entidades/(datos|pdf)"),
    ({"GET"}, r"/api/cargador/plantilla/[\w-]+"),             # plantillas vacías de ejemplo
    ({"GET"}, r"/api/v1/salud"),
]
_PUBLICAS = [(metodos, re.compile(rf"^{patron}$")) for metodos, patron in RUTAS_PUBLICAS]
PREFIJO_INTEGRACION = "/api/v1/integracion/"

# Solo el propio sitio y las librerías que ya usan las páginas. 'unsafe-inline' se mantiene porque las
# páginas antiguas usan scripts y onclick en línea; frame-ancestors/object-src/base-uri sí cierran vías de ataque.
CSP = ("default-src 'self'; "
       "script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; "
       "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://fonts.googleapis.com; "
       "font-src 'self' data: https://cdnjs.cloudflare.com https://fonts.gstatic.com; "
       "img-src 'self' data: blob: https://images.unsplash.com; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


def _es_publica(ruta: str, metodo: str) -> bool:
    metodo = "GET" if metodo == "HEAD" else metodo
    return any(metodo in metodos and patron.match(ruta) for metodos, patron in _PUBLICAS)


def registrar_guardia(app):
    app.config["MAX_CONTENT_LENGTH"] = MAX_CARGA_MB * 1024 * 1024

    @app.before_request
    def _verificar_acceso():
        ruta = request.path
        if not ruta.startswith("/api/") or request.method == "OPTIONS":
            return None
        # Un byte nulo nunca es un dato legítimo en texto y PostgreSQL lo rechaza con error 500.
        if any("\x00" in v for v in (*request.args.values(), *request.form.values())) \
                or (request.is_json and b"\\u0000" in request.get_data(cache=True)):
            return error(DATO_INVALIDO, 400)
        if ruta.startswith(PREFIJO_INTEGRACION):
            return None  # la valida modulos.pagos.integracion con X-API-Key
        g.usuario = decodificar_token(token_de_peticion())
        if _es_publica(ruta, request.method):
            return None
        if not g.usuario:
            return error("Sesión no válida o expirada. Inicie sesión nuevamente.", 401)
        # El token de territorio solo sirve para los indicadores de cobertura.
        if g.usuario.rol == "territorio" and not ruta.startswith("/api/indicadores_cobertura/"):
            return error("No tiene permisos para esta acción.", 403)
        return None

    @app.after_request
    def _cabeceras(respuesta):
        h = respuesta.headers
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        h.setdefault("Content-Security-Policy", CSP)
        if request.is_secure:
            h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.path.startswith("/api/"):
            h.setdefault("Cache-Control", "no-store")   # datos personales: nunca en caché
        elif request.path.startswith("/static/") and request.path.endswith((".js", ".css")):
            # Siempre se revalida (304 si no cambió): los módulos que importa cada página no llevan ?v=.
            h["Cache-Control"] = "no-cache"
        return respuesta

    @app.errorhandler(HTTPException)
    def _error_http(exc):
        if not request.path.startswith("/api/"):
            return exc
        mensajes = {
            400: "Solicitud inválida.", 401: "Sesión no válida.", 403: "No tiene permisos para esta acción.",
            404: "Recurso no encontrado.", 405: "Método no permitido.",
            413: f"El archivo supera el límite de {MAX_CARGA_MB} MB.",
            429: "Demasiadas solicitudes. Intente de nuevo en un momento.",
        }
        return error(mensajes.get(exc.code, exc.description or "Error."), exc.code or 500)

    @app.errorhandler(Exception)
    def _error_no_controlado(exc):
        if request.path.startswith("/api/"):
            return error_interno(exc, "Ocurrió un error interno. Intente de nuevo o contacte al administrador.")
        logging.exception("Error no controlado en %s %s", request.method, request.path)
        return "Error interno del servidor.", 500
