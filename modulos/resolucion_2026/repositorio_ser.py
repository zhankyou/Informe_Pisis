# -*- coding: utf-8 -*-
"""SQL de las tablas SER124DREC (ser_*): esquema aditivo, consultas, escrituras y papelera."""
import json
import logging

from sqlalchemy import text

from modulos.nucleo.db import engine
from modulos.resolucion_2026.anexo_ser124drec import EXTRAS, TIPOS, TipoRegistro

TRAZA = ("periodo", "creado_por", "actualizado_por", "actualizado_en")


def asegurar_esquema():
    """Columnas de trazabilidad y papelera. Solo agrega; nunca borra ni cambia datos."""
    sentencias = []
    for t in TIPOS.values():
        sentencias += [
            f"ALTER TABLE {t.tabla} ADD COLUMN IF NOT EXISTS periodo VARCHAR(7)",
            f"ALTER TABLE {t.tabla} ADD COLUMN IF NOT EXISTS creado_por VARCHAR(100)",
            f"ALTER TABLE {t.tabla} ADD COLUMN IF NOT EXISTS actualizado_por VARCHAR(100)",
            f"ALTER TABLE {t.tabla} ADD COLUMN IF NOT EXISTS actualizado_en TIMESTAMP",
            f"UPDATE {t.tabla} SET periodo = TO_CHAR(created_at, 'YYYY-MM') WHERE periodo IS NULL AND created_at IS NOT NULL",
            f"CREATE INDEX IF NOT EXISTS ix_{t.tabla}_recurso ON {t.tabla} (id_recurso, periodo)",
            # Si los datos se cargaron con id explícito la secuencia queda atrás y todo INSERT falla.
            f"SELECT setval(pg_get_serial_sequence('{t.tabla}', 'id'), COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) "
            f"FROM {t.tabla}",
        ]
    sentencias += [
        "ALTER TABLE ser_contratos ADD COLUMN IF NOT EXISTS perfil VARCHAR(100)",
        "ALTER TABLE ser_contratos ADD COLUMN IF NOT EXISTS concepto_gasto VARCHAR(40)",
        "ALTER TABLE ser_contratos ADD COLUMN IF NOT EXISTS link_secop TEXT",
        """CREATE TABLE IF NOT EXISTS ser_papelera (
               id SERIAL PRIMARY KEY, tabla VARCHAR(40) NOT NULL, registro_id INTEGER NOT NULL,
               datos JSONB NOT NULL, eliminado_por VARCHAR(100), eliminado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
    ]
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("SET lock_timeout = '5s'"))
            for s in sentencias:
                conn.execute(text(s))
    except Exception:
        logging.exception("[SER124DREC] No se pudo verificar el esquema")


def columnas(tipo: TipoRegistro, con_extras=True) -> list:
    extra = list(EXTRAS.get(tipo.tabla, ())) if con_extras else []
    return [c.columna for c in tipo.campos] + extra


def _serializar(fila) -> dict:
    d = dict(fila)
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat()[:16].replace("T", " ") if hasattr(v, "hour") else v.isoformat()
        elif v is not None and type(v).__name__ == "Decimal":
            d[k] = float(v)
    return d


def listar(conn, tipo: TipoRegistro, id_recurso="", periodo="", texto="", limite=None) -> list:
    condiciones, params = [], {}
    if id_recurso:
        condiciones.append("id_recurso = :rec")
        params["rec"] = id_recurso
    if periodo:
        condiciones.append("periodo = :per")
        params["per"] = periodo
    if texto:
        buscables = [c for c in ("num_contrato", "num_acto", "num_poliza", "num_acta", "nombre_contratista",
                                 "num_id_contratista", "objeto") if c in columnas(tipo)]
        condiciones.append("(" + " OR ".join(f"{c} ILIKE :q" for c in buscables) + ")")
        params["q"] = f"%{texto}%"
    where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    sql = (f"SELECT id, {', '.join(columnas(tipo))}, {', '.join(TRAZA)}, created_at FROM {tipo.tabla} {where} "
           f"ORDER BY id" + (f" LIMIT {int(limite)}" if limite else ""))
    return [_serializar(f) for f in conn.execute(text(sql), params).mappings()]


def obtener(conn, tipo: TipoRegistro, rid: int):
    fila = conn.execute(text(f"SELECT * FROM {tipo.tabla} WHERE id = :id"), {"id": rid}).mappings().first()
    return _serializar(fila) if fila else None


def existe(conn, tipo: TipoRegistro, fila: dict, excluir_id=None) -> bool:
    """Misma clave única del anexo y mismo indicador → duplicado."""
    cols = list(tipo.unicos) + [tipo.indicador]
    cond = " AND ".join(f"{c} IS NOT DISTINCT FROM :{c}" for c in cols)
    params = {c: fila.get(c) for c in cols}
    if excluir_id:
        cond += " AND id <> :excluir"
        params["excluir"] = excluir_id
    return conn.execute(text(f"SELECT 1 FROM {tipo.tabla} WHERE {cond} LIMIT 1"), params).first() is not None


def insertar(conn, tipo: TipoRegistro, fila: dict, usuario: str, periodo: str, resolucion: str) -> int:
    cols = [c for c in columnas(tipo) if c in fila]
    params = {**{c: fila[c] for c in cols}, "periodo": periodo, "usuario": usuario, "res": resolucion}
    sql = (f"INSERT INTO {tipo.tabla} ({', '.join(cols)}, periodo, creado_por, resolucion_origen) "
           f"VALUES ({', '.join(':' + c for c in cols)}, :periodo, :usuario, :res) RETURNING id")
    return conn.execute(text(sql), params).scalar()


def actualizar(conn, tipo: TipoRegistro, rid: int, fila: dict, usuario: str, periodo=None) -> bool:
    cols = [c for c in columnas(tipo) if c in fila]
    extra = ", periodo = :periodo" if periodo else ""
    sql = (f"UPDATE {tipo.tabla} SET {', '.join(f'{c} = :{c}' for c in cols)}{extra}, actualizado_por = :usuario, "
           f"actualizado_en = CURRENT_TIMESTAMP WHERE id = :id")
    return conn.execute(text(sql), {**{c: fila[c] for c in cols}, "periodo": periodo, "usuario": usuario,
                                    "id": rid}).rowcount == 1


def a_papelera(conn, tipo: TipoRegistro, rid: int, usuario: str) -> bool:
    fila = obtener(conn, tipo, rid)
    if not fila:
        return False
    conn.execute(text("INSERT INTO ser_papelera (tabla, registro_id, datos, eliminado_por) "
                      "VALUES (:t, :id, CAST(:d AS JSONB), :u)"),
                 {"t": tipo.tabla, "id": rid, "d": json.dumps(fila, default=str), "u": usuario})
    conn.execute(text(f"DELETE FROM {tipo.tabla} WHERE id = :id"), {"id": rid})
    return True


def papelera(conn, limite=300) -> list:
    sql = ("SELECT id, tabla, registro_id, datos, eliminado_por, eliminado_en FROM ser_papelera "
           "ORDER BY eliminado_en DESC LIMIT :l")
    return [_serializar(f) for f in conn.execute(text(sql), {"l": limite}).mappings()]


def restaurar(conn, pid: int):
    """Vuelve a insertar el registro con su mismo id. Devuelve (tipo, datos) o None."""
    item = conn.execute(text("SELECT * FROM ser_papelera WHERE id = :id"), {"id": pid}).mappings().first()
    if not item:
        return None
    tipo = next(t for t in TIPOS.values() if t.tabla == item["tabla"])
    datos = item["datos"] if isinstance(item["datos"], dict) else json.loads(item["datos"])
    vivas = set(columnas(tipo)) | set(TRAZA) | {"id", "resolucion_origen", "created_at"}
    cols = [c for c in datos if c in vivas]
    conn.execute(text(f"INSERT INTO {tipo.tabla} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"),
                 {c: datos[c] for c in cols})
    conn.execute(text("DELETE FROM ser_papelera WHERE id = :id"), {"id": pid})
    return tipo, datos


def recursos(conn) -> list:
    sql = "SELECT id_recurso, descripcion, estado FROM ser_recursos ORDER BY created_at DESC NULLS LAST"
    return [dict(r) for r in conn.execute(text(sql)).mappings()]


def estado_recurso(conn, id_recurso):
    return conn.execute(text("SELECT estado FROM ser_recursos WHERE id_recurso = :id"), {"id": id_recurso}).scalar()


def resolucion_de(conn, id_recurso) -> str:
    """Resolución de origen usada por los registros previos del recurso (compatibilidad)."""
    for t in TIPOS.values():
        r = conn.execute(text(f"SELECT resolucion_origen FROM {t.tabla} WHERE id_recurso = :id AND "
                              f"resolucion_origen IS NOT NULL LIMIT 1"), {"id": id_recurso}).scalar()
        if r:
            return r
    return "RES_" + (id_recurso or "")[2:6]
