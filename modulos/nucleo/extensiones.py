# -*- coding: utf-8 -*-
"""Extensiones Flask compartidas (una sola instancia para toda la app)."""
from flask_caching import Cache
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from modulos.nucleo.config import DIR_INSTANCIA

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["10000 per day", "1000 per hour"],
    storage_uri="memory://",
)

# Caché en disco: la comparten todos los workers de gunicorn (la de memoria no),
# así una previsualización de cargue sigue disponible al confirmar.
cache = Cache(config={
    "CACHE_TYPE": "FileSystemCache",
    "CACHE_DIR": str(DIR_INSTANCIA / "cache"),
    "CACHE_THRESHOLD": 500,
    "CACHE_DEFAULT_TIMEOUT": 60,
})
