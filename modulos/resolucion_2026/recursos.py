# -*- coding: utf-8 -*-
"""ID Recurso (resoluciones de asignación): listado, alta, estado y resumen de ejecución."""
import re

from flask import Blueprint, request
from sqlalchemy import text

from modulos.nucleo.db import engine
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import ADMIN, GESTORES, roles_requeridos

recursos_bp = Blueprint("recursos", __name__)

# Totales por recurso. Solo cuentan los registros vigentes (I o A).
_RESUMEN = """
SELECT r.id_recurso, r.descripcion, r.estado,
  COALESCE((SELECT SUM(valor_incorporado) FROM ser_incorporacion i
            WHERE i.id_recurso = r.id_recurso AND ind_incorporacion IN ('I','A')), 0) AS incorporado,
  COALESCE((SELECT SUM(valor_contrato) FROM ser_contratos c
            WHERE c.id_recurso = r.id_recurso AND ind_actualizacion IN ('I','A')), 0) AS contratado,
  (SELECT COUNT(*) FROM ser_contratos c WHERE c.id_recurso = r.id_recurso
            AND ind_actualizacion IN ('I','A')) AS contratos,
  (SELECT COUNT(*) FROM ser_polizas p WHERE p.id_recurso = r.id_recurso AND ind_poliza IN ('I','A')) AS polizas,
  (SELECT COUNT(*) FROM ser_seguimiento s WHERE s.id_recurso = r.id_recurso
            AND ind_seguimiento IN ('I','A')) AS actas,
  COALESCE((SELECT SUM(valor_ejecutado) FROM ser_seguimiento s WHERE s.id_recurso = r.id_recurso
            AND ind_seguimiento IN ('I','A')), 0) AS obligado,
  COALESCE((SELECT SUM(valor_pagado) FROM ser_seguimiento s WHERE s.id_recurso = r.id_recurso
            AND ind_seguimiento IN ('I','A')), 0) AS pagado,
  COALESCE((SELECT SUM(valor_reintegrado) FROM ser_reintegro_no_ejecutado x WHERE x.id_recurso = r.id_recurso
            AND ind_reintegro IN ('I','A')), 0) AS reintegro_no_ejecutado,
  COALESCE((SELECT SUM(valor_reintegrado) FROM ser_reintegro_rendimientos x WHERE x.id_recurso = r.id_recurso
            AND ind_reintegro IN ('I','A')), 0) AS reintegro_rendimientos
FROM ser_recursos r ORDER BY r.created_at
"""


def resumen_recursos(conn) -> list:
    filas = []
    for f in conn.execute(text(_RESUMEN)).mappings():
        d = {k: (float(v) if type(v).__name__ == "Decimal" else v) for k, v in f.items()}
        d["porcentaje_pagado"] = round(d["pagado"] / d["incorporado"] * 100, 2) if d["incorporado"] else 0.0
        filas.append(d)
    return filas


@recursos_bp.get("/api/recursos")
@roles_requeridos(*GESTORES, inyectar=False)
def listar():
    with engine.connect() as conn:
        filas = conn.execute(text("SELECT id_recurso, descripcion, estado FROM ser_recursos "
                                  "ORDER BY created_at DESC NULLS LAST")).mappings().all()
    return ok(data=[dict(f) for f in filas])


@recursos_bp.get("/api/recursos/resumen")
@roles_requeridos(*GESTORES, inyectar=False)
def resumen():
    with engine.connect() as conn:
        return ok(data=resumen_recursos(conn))


@recursos_bp.post("/api/recursos")
@roles_requeridos(ADMIN, inyectar=False)
def crear():
    datos = request.get_json(silent=True) or {}
    id_recurso = str(datos.get("id_recurso", "")).strip().upper()
    if not re.fullmatch(r"ID[0-9A-Z]{10}", id_recurso):
        return error("El ID Recurso debe tener 12 caracteres y empezar por 'ID' (tabla SERIDRecurso).")
    with engine.begin() as conn:
        if conn.execute(text("SELECT 1 FROM ser_recursos WHERE id_recurso = :id"), {"id": id_recurso}).first():
            return error("Ese ID Recurso ya existe.", 409)
        conn.execute(text("INSERT INTO ser_recursos (id_recurso, descripcion, estado) VALUES (:id, :d, 'ACTIVA')"),
                     {"id": id_recurso, "d": str(datos.get("descripcion", "")).strip()[:150]})
    return ok("ID Recurso registrado.", 201)


@recursos_bp.post("/api/recursos/toggle")
@roles_requeridos(ADMIN, inyectar=False)
def cambiar_estado():
    datos = request.get_json(silent=True) or {}
    if datos.get("estado") not in ("ACTIVA", "FINALIZADA"):
        return error("Estado no válido.")
    with engine.begin() as conn:
        n = conn.execute(text("UPDATE ser_recursos SET estado = :e WHERE id_recurso = :id"),
                         {"e": datos["estado"], "id": datos.get("id_recurso")}).rowcount
    return ok("Estado actualizado.") if n else error("ID Recurso no encontrado.", 404)
