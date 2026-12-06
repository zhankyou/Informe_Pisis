# -*- coding: utf-8 -*-
"""Tokens JWT, identidad del usuario y control de roles (única implementación)."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import g, request

from modulos.nucleo.config import SECRET_KEY, JWT_HORAS
from modulos.nucleo.respuestas import error
from modulos.nucleo.texto import normalizar_cadena

ADMIN = "administrador"
COORDINADOR = "coordinador"
GESTORES = (ADMIN, COORDINADOR)


@dataclass(frozen=True)
class Usuario:
    nombre: str
    rol: str

    @property
    def es_admin(self) -> bool:
        return self.rol == ADMIN


def normalizar_rol(rol) -> str:
    r = normalizar_cadena(rol)
    if "admin" in r:
        return ADMIN
    if "coordin" in r:
        return COORDINADOR
    return r or "publico"


def generar_token_jwt(usuario: str, rol: str) -> str:
    ahora = datetime.now(timezone.utc)
    carga = {"sub": str(usuario), "rol": str(rol), "iat": ahora, "exp": ahora + timedelta(hours=JWT_HORAS)}
    return jwt.encode(carga, SECRET_KEY, algorithm="HS256")


def token_de_peticion():
    cabecera = request.headers.get("Authorization", "")
    partes = cabecera.split()
    if len(partes) == 2 and partes[0].lower() == "bearer" and partes[1] not in ("null", "undefined"):
        return partes[1]
    return None


def decodificar_token(token):
    """Devuelve el ``Usuario`` del token o ``None`` si falta, expiró o fue alterado."""
    if not token:
        return None
    try:
        datos = jwt.decode(token, SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        return None
    return Usuario(nombre=str(datos["sub"]), rol=normalizar_rol(datos.get("rol")))


def usuario_actual():
    """Usuario autenticado de la petición (lo deja la guardia en ``g``)."""
    if "usuario" not in g:
        g.usuario = decodificar_token(token_de_peticion())
    return g.usuario


def token_requerido(funcion):
    """Exige sesión. Mantiene la firma antigua ``f(usuario, rol, *args)``."""
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        usuario = usuario_actual()
        if not usuario:
            return error("Sesión no válida o expirada. Inicie sesión nuevamente.", 401)
        return funcion(usuario.nombre, usuario.rol, *args, **kwargs)
    return envoltura


def roles_requeridos(*roles, inyectar=True):
    """Exige sesión y que el rol esté en ``roles``.

    Con ``inyectar=True`` la vista recibe ``usuario`` como argumento con nombre.
    """
    def decorador(funcion):
        @wraps(funcion)
        def envoltura(*args, **kwargs):
            usuario = usuario_actual()
            if not usuario:
                return error("Sesión no válida o expirada. Inicie sesión nuevamente.", 401)
            if usuario.rol not in roles:
                return error("No tiene permisos para esta acción.", 403)
            if inyectar:
                kwargs["usuario"] = usuario
            return funcion(*args, **kwargs)
        return envoltura
    return decorador
