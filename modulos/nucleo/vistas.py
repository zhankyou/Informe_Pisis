# -*- coding: utf-8 -*-
"""Rutas de las páginas HTML (un solo lugar; antes estaban repetidas en 5 módulos).

Las páginas son plantillas estáticas: los datos llegan por la API, que exige sesión.
"""
from flask import Blueprint, abort, redirect, send_from_directory

from modulos.nucleo.config import DIR_PAGINAS

vistas_bp = Blueprint("vistas", __name__)

# URL → archivo en /paginas
PAGINAS = {
    "/": "index.html",
    "/login": "login.html",
    "/financiero": "financiero.html",
    "/consultas": "consultas.html",
    "/consultas_ui": "consultas.html",
    "/ponderacion": "ponderacion.html",
    "/cronograma": "cronograma.html",
    "/informe": "informe_entidades.html",
    "/formulario_acceso": "formulario_acceso.html",
    "/consulta_acceso": "consulta_acceso.html",
    "/indicadores_cobertura": "indicadores_cobertura.html",
    "/indicadores_componentes": "indicadores_componentes.html",
    "/seguimiento_pagos": "seguimiento_pagos.html",
    "/reportes": "reportes.html",
}


def _servir(archivo: str):
    if not (DIR_PAGINAS / archivo).is_file():
        abort(404)
    respuesta = send_from_directory(DIR_PAGINAS, archivo)
    respuesta.headers["Cache-Control"] = "no-cache"   # siempre la versión más reciente
    return respuesta


for _url, _archivo in PAGINAS.items():
    vistas_bp.add_url_rule(_url, endpoint="pagina" + (_url.replace("/", "_") if _url != "/" else "_inicio"),
                           view_func=lambda a=_archivo: _servir(a))


@vistas_bp.route("/logout")
def logout():
    return redirect("/")
