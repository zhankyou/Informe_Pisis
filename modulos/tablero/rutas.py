# -*- coding: utf-8 -*-
"""GET /api/tablero/resumen — público y en caché 5 minutos.

Solo cifras agregadas (conteos y porcentajes). Nunca nombres, documentos ni valores
en pesos. Si una tabla no existe en un ambiente, su cifra queda en 0.
"""
import logging
from datetime import date

from flask import Blueprint
from sqlalchemy import text

from modulos.nucleo.db import engine
from modulos.nucleo.extensiones import cache
from modulos.nucleo.respuestas import ok

tablero_bp = Blueprint("tablero", __name__)

CARACTERIZACION = {  # año → (tabla familias, tabla personas)
    "2024": ("aps_2024_familias", "aps_2024_integrantes"),
    "2025": ("caracterizacion_si_aps_familiar", "caracterizacion_si_aps_individual"),
    "2026": ("caracterizacion_si_aps_familiar_2026", "caracterizacion_si_aps_individual_2026"),
}
PLANES = {"familiares": ("plan_cuidado_2024", "plan_cuidado_2025"),
          "individuales": ("plan_cuidado_individual_2024", "plan_cuidado_integrantes_2025")}
VACUNACION = {  # fuente → (tabla, columna fecha, columna sexo)
    "PAI regular": ("vacunacion_pai_regular", "fecha_registro", "genero"),
    "Contingencia": ("vacunacion_contingencia", "fecha_registro", "genero"),
    "APS 2026": ("vacunacion_aps_2026", '"2_fecha_de_vacunacin"', '"20_sexo"'),
}


def _existe(conn, tabla) -> bool:
    return conn.execute(text("SELECT to_regclass(:t)"), {"t": tabla}).scalar() is not None


def _contar(conn, tabla, where="") -> int:
    return int(conn.execute(text(f'SELECT COUNT(*) FROM "{tabla}" {where}')).scalar() or 0) if _existe(conn, tabla) else 0


def _caracterizacion(conn):
    por_anio = {a: {"familias": _contar(conn, f), "personas": _contar(conn, p)} for a, (f, p) in CARACTERIZACION.items()}
    territorios = []
    if _existe(conn, "caracterizacion_si_aps_familiar_2026"):
        territorios = [{"territorio": r[0], "familias": r[1]} for r in conn.execute(text(
            'SELECT UPPER(TRIM("12_4_territorio")), COUNT(*) FROM caracterizacion_si_aps_familiar_2026 '
            'WHERE COALESCE(TRIM("12_4_territorio"), \'\') <> \'\' GROUP BY 1 ORDER BY 2 DESC LIMIT 12'))]
    return por_anio, territorios


def _vacunacion(conn):
    meses, sexo = {}, {}
    desde = date(date.today().year - 1, date.today().month, 1)
    for fuente, (tabla, col_fecha, col_sexo) in VACUNACION.items():
        if not _existe(conn, tabla):
            continue
        for mes, n in conn.execute(text(f"SELECT TO_CHAR({col_fecha}, 'YYYY-MM'), COUNT(*) FROM {tabla} "
                                        f"WHERE {col_fecha} >= :d GROUP BY 1"), {"d": desde}):
            if mes:
                meses.setdefault(mes, {})[fuente] = n
        for s, n in conn.execute(text(f"SELECT UPPER(LEFT(TRIM({col_sexo}), 1)), COUNT(*) FROM {tabla} GROUP BY 1")):
            clave = {"M": "Masculino", "H": "Masculino", "F": "Femenino"}.get(s or "", "Sin dato")
            sexo[clave] = sexo.get(clave, 0) + n
    totales = {f: _contar(conn, t) for f, (t, _, _) in VACUNACION.items()}
    return totales, dict(sorted(meses.items())), sexo


def _operacion(conn):
    hoy = date.today()
    mes = hoy.strftime("%Y-%m")
    actividades = equipos = duplas = territorios_ind = 0
    if _existe(conn, "cro_programacion"):
        actividades, equipos = conn.execute(text("SELECT COUNT(*), COUNT(DISTINCT territorio) FROM cro_programacion "
                                                 "WHERE TO_CHAR(fecha, 'YYYY-MM') = :m"), {"m": mes}).first()
    if _existe(conn, "cro_vacunacion"):
        duplas = _contar(conn, "cro_vacunacion", f"WHERE fecha = '{hoy.isoformat()}'")
    if _existe(conn, "indicadores_cobertura"):
        territorios_ind = conn.execute(text("SELECT COUNT(DISTINCT territorio) FROM indicadores_cobertura "
                                            "WHERE mes = :m"), {"m": mes}).scalar() or 0
    return {"mes": mes, "actividades_mes": actividades, "equipos_mes": equipos, "duplas_hoy": duplas,
            "territorios_con_indicadores": territorios_ind, "territorios_total": 64}


def _financiero(conn):
    """Solo porcentajes de ejecución por resolución (sin montos)."""
    if not _existe(conn, "ser_recursos"):
        return []
    from modulos.resolucion_2026.recursos import resumen_recursos
    return [{"recurso": r["descripcion"] or r["id_recurso"], "estado": r["estado"], "contratos": r["contratos"],
             "porcentaje_contratado": round(r["contratado"] / r["incorporado"] * 100, 1) if r["incorporado"] else 0,
             "porcentaje_pagado": r["porcentaje_pagado"]} for r in resumen_recursos(conn)]


@tablero_bp.get("/api/tablero/resumen")
@cache.cached(timeout=300)
def resumen():
    try:
        with engine.connect() as conn:
            caracterizacion, territorios = _caracterizacion(conn)
            vac_totales, vac_meses, vac_sexo = _vacunacion(conn)
            planes = {k: sum(_contar(conn, t) for t in ts) for k, ts in PLANES.items()}
            datos = {
                "caracterizacion": caracterizacion,
                "epicollect_total": {"familias": sum(v["familias"] for v in caracterizacion.values()),
                                     "personas": sum(v["personas"] for v in caracterizacion.values())},
                "territorios_2026": territorios,
                "planes_cuidado": planes,
                "vacunacion": {"totales": vac_totales, "por_mes": vac_meses, "por_sexo": vac_sexo},
                "operacion": _operacion(conn),
                "financiero": _financiero(conn),
                "actualizado": date.today().isoformat(),
            }
    except Exception:
        logging.exception("No se pudo armar el tablero")
        return ok("Sin datos por ahora.", data={})
    return ok(data=datos)
