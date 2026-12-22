# -*- coding: utf-8 -*-
"""Esquema de ``seguimientos_pagos``: solo cambios aditivos e idempotentes.

* Identidad del contrato = número de documento + número de contrato (una persona
  puede tener varios contratos y un número de contrato no basta).
* Una cuenta (pago) es única por documento + contrato + número de cuenta.
* Eliminar nunca borra: la fila pasa a la papelera (``eliminado_en``).
"""
import logging

from sqlalchemy import text

from modulos.nucleo.db import engine

TABLA = "seguimientos_pagos"

# Expresiones SQL de la clave normalizada (mismas reglas que calculos.clave_*).
SQL_DOC = "upper(regexp_replace(numero_documento, '[^0-9A-Za-z]', '', 'g'))"
SQL_CONTRATO = "upper(regexp_replace(contrato, '\\s+', '', 'g'))"

_DDL = [
    f"""CREATE TABLE IF NOT EXISTS {TABLA} (
        id SERIAL PRIMARY KEY,
        nombre_completo VARCHAR(200) NOT NULL,
        numero_documento VARCHAR(20) NOT NULL,
        contrato VARCHAR(50) NOT NULL,
        valor_contrato NUMERIC(16,2) NOT NULL,
        numero_pagos VARCHAR(20) NOT NULL,
        cuenta INTEGER NOT NULL,
        pago_mensual NUMERIC(16,2) NOT NULL,
        pago_real NUMERIC(16,2) NOT NULL,
        fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        adicion_contrato INTEGER DEFAULT 0,
        observaciones VARCHAR(500) DEFAULT '',
        numero_egreso VARCHAR(50),
        fecha_inicio_contrato DATE,
        fecha_terminacion_contrato DATE,
        link_secop TEXT,
        numero_cdp VARCHAR(50),
        numero_rp VARCHAR(50),
        nombre_supervisor VARCHAR(200),
        cedula_supervisor VARCHAR(20)
    )""",
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS adicion_dias INTEGER DEFAULT 0",   # adicion_contrato = meses
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS creado_por VARCHAR(100)",
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS actualizado_por VARCHAR(100)",
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS actualizado_en TIMESTAMP",
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS eliminado_en TIMESTAMP",
    f"ALTER TABLE {TABLA} ADD COLUMN IF NOT EXISTS eliminado_por VARCHAR(100)",
    f"CREATE INDEX IF NOT EXISTS ix_seg_pagos_clave ON {TABLA} (({SQL_DOC}), ({SQL_CONTRATO}))",
    f"CREATE INDEX IF NOT EXISTS ix_seg_pagos_eliminado ON {TABLA} (eliminado_en)",
]

_UNICO = (f"CREATE UNIQUE INDEX IF NOT EXISTS ux_seg_pagos_doc_contrato_cuenta ON {TABLA} "
          f"(({SQL_DOC}), ({SQL_CONTRATO}), cuenta) WHERE eliminado_en IS NULL")

_DUPLICADOS = f"""
    SELECT {SQL_DOC} AS documento, {SQL_CONTRATO} AS contrato, cuenta, COUNT(*) AS veces
    FROM {TABLA} WHERE eliminado_en IS NULL
    GROUP BY 1, 2, 3 HAVING COUNT(*) > 1
"""


def asegurar_esquema() -> list:
    """Crea columnas e índices que falten. Devuelve los duplicados que impiden el índice único."""
    duplicados = []
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("SET lock_timeout = '5s'"))   # nunca bloquear al servidor en vivo
            for sentencia in _DDL:
                conn.execute(text(sentencia))
            duplicados = [dict(r) for r in conn.execute(text(_DUPLICADOS)).mappings()]
            if duplicados:
                logging.warning("[PAGOS] %s cuentas duplicadas (documento+contrato+cuenta); no se crea el índice "
                                "único hasta corregirlas: %s", len(duplicados), duplicados[:10])
            else:
                conn.execute(text(_UNICO))
    except Exception:
        logging.exception("[PAGOS] No se pudo verificar el esquema de %s", TABLA)
    return duplicados
