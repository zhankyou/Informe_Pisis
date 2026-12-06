# -*- coding: utf-8 -*-
"""Configuración central de la aplicación (rutas, llaves y límites).

Todo lo que dependa del entorno se lee aquí una sola vez; el resto de módulos
importa estas constantes en lugar de leer ``os.environ`` por su cuenta.
"""
import os
import logging
import secrets
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("PGCLIENTENCODING", "utf-8")

# --- Rutas del proyecto -------------------------------------------------------
DIR_BASE = Path(__file__).resolve().parents[2]          # .../INFORME_PISIS
DIR_PAGINAS = DIR_BASE / "paginas"                      # HTML de cada vista
DIR_STATIC = DIR_BASE / "static"
DIR_INSTANCIA = DIR_BASE / "instancia"                  # datos locales, fuera de git

AMBIENTE = os.getenv("AMBIENTE", "local").strip().lower()
ES_PRODUCCION = AMBIENTE == "produccion"


def _leer_o_crear_secreto() -> str:
    """Devuelve SECRET_KEY del entorno o una llave aleatoria persistida en disco.

    Antes había una llave fija escrita en el código: cualquiera que leyera el
    repositorio podía firmar tokens de administrador. Ahora, si no hay variable
    de entorno, se genera una llave aleatoria y se guarda en ``instancia/``.
    """
    llave = os.getenv("SECRET_KEY", "").strip()
    if llave:
        return llave
    archivo = DIR_INSTANCIA / "secret_key"
    try:
        DIR_INSTANCIA.mkdir(exist_ok=True)
        if not archivo.exists():
            # O_EXCL evita que dos workers escriban llaves distintas a la vez.
            fd = os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(secrets.token_urlsafe(64))
        llave = archivo.read_text(encoding="utf-8").strip()
    except FileExistsError:
        llave = archivo.read_text(encoding="utf-8").strip()
    except OSError as exc:  # disco de solo lectura: llave efímera por proceso
        logging.warning("No se pudo persistir SECRET_KEY (%s). Se usa una llave temporal.", exc)
        llave = secrets.token_urlsafe(64)
    if ES_PRODUCCION:
        logging.warning("SECRET_KEY no está definida en producción: defínala en las variables de entorno.")
    return llave


SECRET_KEY = _leer_o_crear_secreto()
JWT_HORAS = int(os.getenv("JWT_HORAS", "12"))

# --- Límites ---------------------------------------------------------------------
MAX_CARGA_MB = int(os.getenv("MAX_CARGA_MB", "15"))
EXTENSIONES_CARGUE = {".csv", ".xlsx", ".xls", ".txt"}

# --- CORS e integración con otras páginas ------------------------------------
# Orígenes externos autorizados a consumir la API (separados por coma).
ORIGENES_CORS = [o.strip() for o in os.getenv("CORS_ORIGENES", "").split(",") if o.strip()]


def _leer_llaves_integracion() -> dict:
    """``INTEGRACION_API_KEYS="sistema_a:clave1,sistema_b:clave2"`` → {clave: sistema}."""
    llaves = {}
    for par in os.getenv("INTEGRACION_API_KEYS", "").split(","):
        if ":" in par:
            nombre, clave = par.split(":", 1)
            if nombre.strip() and len(clave.strip()) >= 24:
                llaves[clave.strip()] = nombre.strip()
            elif nombre.strip():
                logging.warning("Llave de integración '%s' ignorada: debe tener 24+ caracteres.", nombre.strip())
    return llaves


LLAVES_INTEGRACION = _leer_llaves_integracion()
