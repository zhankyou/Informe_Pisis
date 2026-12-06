# -*- coding: utf-8 -*-
"""Consultas compartidas por los reportes (Item 13 y Anexo 3).

Un contrato aparece una sola vez: se toma su última versión vigente (I o A) y se
descartan los anulados (E). Lo pagado sale de las actas de seguimiento (tipo 5) y,
si el contrato aún no tiene actas, del módulo de Seguimiento de Pagos.
"""
import re
from collections import defaultdict

from sqlalchemy import text

_CONTRATOS = """
SELECT DISTINCT ON (UPPER(num_contrato)) c.*
FROM ser_contratos c
WHERE c.id_recurso = :rec AND c.ind_actualizacion IN ('I', 'A', 'E')
ORDER BY UPPER(num_contrato), c.id DESC
"""

# Perfiles que el objeto del contrato nombra de forma explícita.
_PERFILES = [
    (r"AUXILIAR|TECNIC", "AUXILIAR DE ENFERMERIA", r"ENFERMER"),
    (r"MEDIC", "PROFESIONAL EN MEDICINA", None),
    (r"ENFERMER", "PROFESIONAL EN ENFERMERIA", None),
    (r"PSICOLOG", "PROFESIONAL EN PSICOLOGIA", None),
    (r"NUTRICI", "PROFESIONAL EN NUTRICION", None),
    (r"FISIOTERAP", "PROFESIONAL EN FISIOTERAPIA", None),
    (r"TERAPIA RESPIRATORIA|TERAPEUTA RESPIRATORI", "PROFESIONAL EN TERAPIA RESPIRATORIA", None),
]


def perfil_desde_objeto(objeto: str) -> str:
    texto = str(objeto or "").upper()
    for patron, perfil, requiere in _PERFILES:
        if re.search(patron, texto) and (requiere is None or re.search(requiere, texto)):
            return perfil
    return ""


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def contratos_consolidados(conn, id_recurso: str) -> list:
    filas = [dict(r) for r in conn.execute(text(_CONTRATOS), {"rec": id_recurso}).mappings()]
    filas = [f for f in filas if f["ind_actualizacion"] != "E"]
    pagos_actas, actas, liquidados = defaultdict(float), defaultdict(int), set()
    for r in conn.execute(text("SELECT UPPER(num_contrato) AS c, cod_tipo_acta, valor_pagado FROM ser_seguimiento "
                               "WHERE id_recurso = :rec AND ind_seguimiento IN ('I','A')"), {"rec": id_recurso}):
        pagos_actas[r.c] += _num(r.valor_pagado)
        actas[r.c] += 1
        if str(r.cod_tipo_acta) == "3":
            liquidados.add(r.c)
    pagos_modulo, secop = defaultdict(float), {}
    for r in conn.execute(text("SELECT UPPER(REGEXP_REPLACE(contrato, '\\s+', '', 'g')) AS c, "
                               "SUM(pago_real) AS pagado, MAX(link_secop) AS secop FROM seguimientos_pagos "
                               "WHERE eliminado_en IS NULL GROUP BY 1")):
        pagos_modulo[r.c], secop[r.c] = _num(r.pagado), r.secop
    polizas = {}
    for r in conn.execute(text("SELECT UPPER(num_contrato) AS c, num_poliza, fecha_poliza FROM ser_polizas "
                               "WHERE id_recurso = :rec AND ind_poliza IN ('I','A') ORDER BY id"), {"rec": id_recurso}):
        polizas[r.c] = {"num_poliza": r.num_poliza, "fecha_poliza": r.fecha_poliza}
    perfiles_acceso = {r.doc: r.perfil for r in conn.execute(text(
        "SELECT numero_documento AS doc, MAX(perfil_profesional) AS perfil FROM solicitudes_acceso "
        "WHERE perfil_profesional IS NOT NULL GROUP BY 1"))}
    for f in filas:
        c = str(f["num_contrato"] or "").upper()
        compacto = re.sub(r"\s+", "", c)
        f["valor_pagado"] = pagos_actas.get(c) or pagos_modulo.get(compacto, 0.0)
        f["origen_pago"] = "Actas SER124DREC" if pagos_actas.get(c) else ("Seguimiento de pagos"
                                                                          if pagos_modulo.get(compacto) else "")
        f["actas"] = actas.get(c, 0)
        f["liquidado"] = c in liquidados
        f["poliza"] = polizas.get(c)
        f["link_secop"] = f.get("link_secop") or secop.get(compacto)
        f["perfil"] = (f.get("perfil") or perfiles_acceso.get(str(f.get("num_id_contratista") or ""))
                       or perfil_desde_objeto(f.get("objeto")))
        f["concepto_gasto"] = f.get("concepto_gasto") or ("TALENTO HUMANO" if f["perfil"] else "")
    return filas


def descripcion_recurso(conn, id_recurso: str) -> str:
    fila = conn.execute(text("SELECT descripcion FROM ser_recursos WHERE id_recurso = :id"),
                        {"id": id_recurso}).first()
    return f"{fila[0]} ({id_recurso})" if fila and fila[0] else id_recurso


def incorporaciones(conn, id_recurso: str) -> list:
    return [dict(r) for r in conn.execute(text(
        "SELECT fecha_incorporacion, valor_incorporado, num_acto FROM ser_incorporacion "
        "WHERE id_recurso = :rec AND ind_incorporacion IN ('I','A') ORDER BY fecha_incorporacion"),
        {"rec": id_recurso}).mappings()]
