# -*- coding: utf-8 -*-
"""Parámetros de la entidad que reporta (nombre, NIT, identificación PISIS, municipio).

Se guardan en la tabla ``app_parametros`` y los edita el administrador en /reportes.
Se usan en el TXT SER124DREC, el Item 13, los Anexos 2 y 3 y los informes.
"""
import logging
import re

from sqlalchemy import text

from modulos.nucleo.db import engine
from modulos.nucleo.extensiones import cache

DEFECTOS = {
    "entidad_nombre": "E.S.E. MUNICIPAL DE VILLAVICENCIO",
    "entidad_nit": "822002459",
    "pisis_tipo_id": "NI",
    "pisis_num_id": "822002459",
    "municipio": "VILLAVICENCIO",
    "departamento": "META",
}
ETIQUETAS = {
    "entidad_nombre": "Nombre de la entidad",
    "entidad_nit": "NIT (9 dígitos, sin dígito de verificación)",
    "pisis_tipo_id": "Tipo de identificación PISIS (DE, DI, MU o NI)",
    "pisis_num_id": "Número de identificación PISIS (NIT o código DANE)",
    "municipio": "Municipio",
    "departamento": "Departamento",
}
_REGLAS = {
    "entidad_nit": (r"\d{9}", "El NIT debe tener 9 dígitos."),
    "pisis_tipo_id": (r"DE|DI|MU|NI", "Use DE, DI, MU o NI."),
    "pisis_num_id": (r"\d{1,12}", "Máximo 12 dígitos."),
}


def asegurar_esquema():
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS app_parametros ("
                              "clave VARCHAR(60) PRIMARY KEY, valor TEXT, actualizado_por VARCHAR(100), "
                              "actualizado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"))
    except Exception:
        logging.exception("No se pudo crear app_parametros")


@cache.memoize(timeout=300)
def obtener() -> dict:
    valores = dict(DEFECTOS)
    try:
        with engine.connect() as conn:
            for clave, valor in conn.execute(text("SELECT clave, valor FROM app_parametros")):
                if clave in valores and valor:
                    valores[clave] = valor
    except Exception:
        logging.exception("No se pudieron leer los parámetros; se usan los valores por defecto")
    return valores


def guardar(cambios: dict, usuario: str) -> list:
    """Valida y guarda. Devuelve la lista de errores (vacía si todo quedó bien)."""
    limpios, errores = {}, []
    for clave, valor in cambios.items():
        if clave not in DEFECTOS:
            continue
        valor = re.sub(r"\s+", " ", str(valor or "")).strip().upper()
        if clave in ("entidad_nit", "pisis_num_id"):
            valor = re.sub(r"\D", "", valor)
        patron = _REGLAS.get(clave)
        if patron and not re.fullmatch(patron[0], valor):
            errores.append(f"{ETIQUETAS[clave]}: {patron[1]}")
        limpios[clave] = valor
    if errores:
        return errores
    with engine.begin() as conn:
        for clave, valor in limpios.items():
            conn.execute(text("INSERT INTO app_parametros (clave, valor, actualizado_por) VALUES (:c, :v, :u) "
                              "ON CONFLICT (clave) DO UPDATE SET valor = :v, actualizado_por = :u, "
                              "actualizado_en = CURRENT_TIMESTAMP"), {"c": clave, "v": valor, "u": usuario})
    cache.delete_memoized(obtener)
    return []
