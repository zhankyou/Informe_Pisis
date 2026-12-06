# -*- coding: utf-8 -*-
"""Raíz de la aplicación INFORME APS.

Árbol (ver estructura.txt):
    app.py → modulos/nucleo (config, db, seguridad, guardia, vistas)
           → ramas de dominio: accesos, resolucion_2026, cronograma, indicadores,
             informes, ponderacion, pagos  (cada una expone ``registrar(app)``)
"""
import logging
import os

from flask import Flask
from flask_cors import CORS

from modulos import (accesos, cronograma, indicadores, informes, pagos, ponderacion, reportes, resolucion_2026,
                     tablero)
from modulos.nucleo.config import DIR_STATIC, ORIGENES_CORS
from modulos.nucleo.extensiones import cache, limiter
from modulos.nucleo.guardia import registrar_guardia
from modulos.nucleo.respuestas import ok
from modulos.nucleo.vistas import vistas_bp

logging.basicConfig(level=logging.INFO, format="%(asctime)s | [%(levelname)s] | %(message)s")

RAMAS = (accesos, resolucion_2026, cronograma, indicadores, informes, ponderacion, pagos, reportes, tablero)


def crear_app() -> Flask:
    app = Flask(__name__, static_folder=str(DIR_STATIC), static_url_path="/static")
    app.config["JSON_AS_ASCII"] = False
    app.json.ensure_ascii = False
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 3600     # estáticos versionados con ?v=

    # CORS solo para los orígenes configurados (antes: cualquier sitio, "*").
    if ORIGENES_CORS:
        CORS(app, resources={r"/api/*": {"origins": ORIGENES_CORS}})

    limiter.init_app(app)
    cache.init_app(app)
    registrar_guardia(app)

    app.register_blueprint(vistas_bp)
    for rama in RAMAS:
        rama.registrar(app)

    @app.get("/api/v1/salud")
    def salud():
        return ok("Servicio disponible.")

    return app


app = crear_app()

if __name__ == "__main__":
    puerto = int(os.getenv("PORT_INFORMES", "5050"))
    modo_debug = os.getenv("FLASK_ENV", "production") == "development"
    logging.info("Iniciado en http://0.0.0.0:%s | Modo Debug: %s", puerto, modo_debug)
    app.run(host="0.0.0.0", port=puerto, debug=modo_debug)
