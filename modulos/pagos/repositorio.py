# -*- coding: utf-8 -*-
"""Acceso a datos de ``seguimientos_pagos`` (todo el SQL del módulo vive aquí)."""
from sqlalchemy import text

from modulos.pagos.esquema import SQL_CONTRATO, SQL_DOC, TABLA

COLUMNAS = (
    "id, nombre_completo, numero_documento, contrato, valor_contrato, numero_pagos, cuenta, pago_mensual, "
    "pago_real, fecha_registro, adicion_contrato, adicion_dias, observaciones, numero_egreso, fecha_inicio_contrato, "
    "fecha_terminacion_contrato, link_secop, numero_cdp, numero_rp, nombre_supervisor, cedula_supervisor, "
    "creado_por, actualizado_por, actualizado_en, eliminado_en, eliminado_por"
)
CAMPOS_CONTRATO = ("nombre_completo", "numero_documento", "contrato", "valor_contrato", "numero_pagos",
                   "fecha_inicio_contrato", "link_secop", "numero_cdp", "numero_rp", "nombre_supervisor",
                   "cedula_supervisor")
CAMPOS_CUENTA = ("cuenta", "pago_mensual", "pago_real", "numero_egreso", "adicion_contrato", "adicion_dias",
                 "observaciones",
                 "fecha_terminacion_contrato")
_ACTIVA = "eliminado_en IS NULL"


def _serializar(fila) -> dict:
    d = dict(fila)
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat(sep=" ", timespec="minutes") if hasattr(v, "hour") else v.isoformat()
        elif v is not None and type(v).__name__ == "Decimal":
            d[k] = float(v)
    return d


def listar(conn, texto="", documento="", contrato="", papelera=False) -> list:
    """Filas activas (o de la papelera) que coinciden con los filtros."""
    condiciones = ["eliminado_en IS NOT NULL" if papelera else _ACTIVA]
    params = {}
    if texto:
        condiciones.append("(nombre_completo ILIKE :q OR numero_documento ILIKE :q OR contrato ILIKE :q "
                           "OR numero_egreso ILIKE :q OR nombre_supervisor ILIKE :q)")
        params["q"] = f"%{texto}%"
    if documento:
        condiciones.append(f"{SQL_DOC} LIKE :doc")
        params["doc"] = f"%{documento}%"
    if contrato:
        condiciones.append(f"{SQL_CONTRATO} LIKE :con")
        params["con"] = f"%{contrato}%"
    sql = f"SELECT {COLUMNAS} FROM {TABLA} WHERE {' AND '.join(condiciones)} ORDER BY id"
    return [_serializar(f) for f in conn.execute(text(sql), params).mappings()]


def cuentas_de_contrato(conn, doc_clave: str, contrato_clave: str, bloquear=False) -> list:
    """Cuentas activas de un contrato (documento + contrato normalizados)."""
    sql = (f"SELECT {COLUMNAS} FROM {TABLA} WHERE {_ACTIVA} AND {SQL_DOC} = :doc AND {SQL_CONTRATO} = :con "
           "ORDER BY cuenta, id" + (" FOR UPDATE" if bloquear else ""))
    return [_serializar(f) for f in conn.execute(text(sql), {"doc": doc_clave, "con": contrato_clave}).mappings()]


def documentos_con_contrato(conn, contrato_clave: str) -> list:
    """Documentos distintos que ya usan ese número de contrato (para advertir posibles errores)."""
    sql = f"SELECT DISTINCT {SQL_DOC} FROM {TABLA} WHERE {_ACTIVA} AND {SQL_CONTRATO} = :con"
    return [r[0] for r in conn.execute(text(sql), {"con": contrato_clave})]


def obtener(conn, pid: int, incluir_eliminadas=False):
    sql = f"SELECT {COLUMNAS} FROM {TABLA} WHERE id = :id" + ("" if incluir_eliminadas else f" AND {_ACTIVA}")
    fila = conn.execute(text(sql), {"id": pid}).mappings().first()
    return _serializar(fila) if fila else None


def insertar(conn, datos: dict, usuario: str) -> int:
    campos = list(dict.fromkeys(CAMPOS_CONTRATO + CAMPOS_CUENTA))
    sql = (f"INSERT INTO {TABLA} ({', '.join(campos)}, creado_por) "
           f"VALUES ({', '.join(':' + c for c in campos)}, :usuario) RETURNING id")
    return conn.execute(text(sql), {**{c: datos.get(c) for c in campos}, "usuario": usuario}).scalar()


def actualizar(conn, pid: int, cambios: dict, usuario: str):
    if not cambios:
        return
    asignaciones = ", ".join(f"{c} = :{c}" for c in cambios)
    conn.execute(text(f"UPDATE {TABLA} SET {asignaciones}, actualizado_por = :usuario, "
                      f"actualizado_en = CURRENT_TIMESTAMP WHERE id = :id"),
                 {**cambios, "usuario": usuario, "id": pid})


def mover_a_papelera(conn, pid: int, usuario: str) -> bool:
    res = conn.execute(text(f"UPDATE {TABLA} SET eliminado_en = CURRENT_TIMESTAMP, eliminado_por = :u "
                            f"WHERE id = :id AND {_ACTIVA}"), {"u": usuario, "id": pid})
    return res.rowcount == 1


def restaurar(conn, pid: int, usuario: str) -> bool:
    res = conn.execute(text(f"UPDATE {TABLA} SET eliminado_en = NULL, eliminado_por = NULL, "
                            f"actualizado_por = :u, actualizado_en = CURRENT_TIMESTAMP "
                            f"WHERE id = :id AND eliminado_en IS NOT NULL"), {"u": usuario, "id": pid})
    return res.rowcount == 1


def clave_egreso(valor) -> str:
    """'eg- 345 ' → 'EG-345': así se comparan egresos escritos de forma distinta."""
    return "".join(str(valor or "").split()).upper()


def egresos_repetidos(conn) -> set:
    """Egresos usados en más de una cuenta activa (en cualquier contrato)."""
    sql = (f"SELECT UPPER(REGEXP_REPLACE(numero_egreso, '\\s+', '', 'g')) FROM {TABLA} "
           f"WHERE {_ACTIVA} AND COALESCE(TRIM(numero_egreso), '') <> '' GROUP BY 1 HAVING COUNT(*) > 1")
    return {r[0] for r in conn.execute(text(sql))}
