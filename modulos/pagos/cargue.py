# -*- coding: utf-8 -*-
"""Cargue masivo de pagos: primero se revisa, luego se confirma.

Regla: solo entra lo que falta. Si documento + contrato + cuenta ya existe (en la
base o más arriba en el mismo archivo) la fila se omite; nada existente se
modifica ni se borra. La confirmación repite la revisión dentro de la
transacción, así dos cargues simultáneos no duplican.
"""
import io
import re

import pandas as pd

from modulos.nucleo.db import engine
from modulos.nucleo.texto import normalizar_cadena
from modulos.pagos import calculos as calc
from modulos.pagos import repositorio as repo
from modulos.pagos.servicio import ErrorNegocio, preparar_cuenta

MAX_FILAS = 5000
ALIAS = {
    "numero_documento": ["numero_documento", "documento", "cedula", "num_documento", "nro_documento", "cc", "n_documento"],
    "nombre_completo": ["nombre_completo", "nombre", "contratista"],
    "contrato": ["contrato", "numero_contrato", "num_contrato", "no_contrato", "n_contrato", "nro_contrato"],
    "fecha_inicio_contrato": ["fecha_inicio_contrato", "fecha_inicio"],
    "fecha_terminacion_contrato": ["fecha_terminacion_contrato", "fecha_terminacion", "fecha_fin"],
    "link_secop": ["link_secop", "secop"],
    "numero_cdp": ["numero_cdp", "cdp"], "numero_rp": ["numero_rp", "rp"],
    "nombre_supervisor": ["nombre_supervisor", "supervisor"],
    "cedula_supervisor": ["cedula_supervisor", "cc_supervisor"],
    "valor_contrato": ["valor_contrato", "valor"], "cuenta": ["cuenta", "numero_cuenta", "n_cuenta", "cuenta_n", "nro_cuenta"],
    "pago_mensual": ["pago_mensual", "pago_esperado"], "pago_real": ["pago_real", "valor_pagado"],
    "numero_egreso": ["numero_egreso", "egreso"], "adicion_contrato": ["adicion_contrato", "adicion", "meses_adicion", "meses_de_adicion"],
    "adicion_dias": ["adicion_dias", "dias_adicion", "dias_de_adicion"],
    "observaciones": ["observaciones", "observacion"],
}
def _clave_columna(nombre) -> str:
    """'N° egreso (Tesorería)' → 'negresotesoreria': solo letras y números."""
    return re.sub(r"[^a-z0-9]", "", normalizar_cadena(nombre))


_INDICE_ALIAS = {_clave_columna(a): campo for campo, alias in ALIAS.items() for a in alias}


def _columna(nombre) -> str:
    clave = _clave_columna(nombre)
    if clave in _INDICE_ALIAS:
        return _INDICE_ALIAS[clave]
    if "egreso" in clave:                 # "N° egreso (Tesorería)", "Comprobante de egreso"…
        return "numero_egreso"
    return clave


def leer_archivo(archivo) -> list:
    nombre = (archivo.filename or "").lower()
    contenido = archivo.read()
    if nombre.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(contenido), dtype=str)
    elif nombre.endswith((".csv", ".txt")):
        texto = contenido.decode("utf-8-sig", errors="replace")
        separador = ";" if texto.split("\n", 1)[0].count(";") >= texto.split("\n", 1)[0].count(",") else ","
        df = pd.read_csv(io.StringIO(texto), sep=separador, dtype=str)
    else:
        raise ErrorNegocio("Formato no soportado. Use la plantilla Excel (.xlsx) o CSV separado por ';'.")
    df = df.fillna("")
    df.columns = [_columna(c) for c in df.columns]
    faltan = [c for c in ("numero_documento", "contrato", "pago_real") if c not in df.columns]
    if faltan:
        raise ErrorNegocio("Al archivo le faltan columnas: " + ", ".join(faltan) + ". Use la plantilla.")
    filas = df.to_dict("records")
    if len(filas) > MAX_FILAS:
        raise ErrorNegocio(f"El archivo tiene {len(filas)} filas; el máximo por cargue es {MAX_FILAS}.")
    return filas


def analizar(conn, filas: list, usuario: str) -> dict:
    """Clasifica cada fila e inserta las nuevas en la transacción de ``conn``.

    Insertar a medida que se avanza hace que las filas siguientes de un mismo
    contrato tomen sus datos y su siguiente número de cuenta.
    """
    resultado, vistas = [], set()
    conteo = {"nuevas": 0, "duplicadas": 0, "errores": 0}
    for n, fila in enumerate(filas, start=2):          # fila 1 = encabezados
        doc, con = calc.clave_documento(fila.get("numero_documento")), calc.clave_contrato(fila.get("contrato"))
        item = {"fila": n, "numero_documento": doc, "contrato": calc.texto_contrato(fila.get("contrato")),
                "cuenta": fila.get("cuenta") or "", "pago_real": fila.get("pago_real", "")}
        try:
            preparada, avisos = preparar_cuenta(conn, fila)
            clave_fila = (doc, con, preparada["cuenta"])
            if clave_fila in vistas:
                raise ErrorNegocio("Repetida dentro del mismo archivo.", 409)
            vistas.add(clave_fila)
            item.update(estado="nueva", cuenta=preparada["cuenta"], mensaje=" ".join(avisos) or "Se cargará.")
            conteo["nuevas"] += 1
            repo.insertar(conn, preparada, usuario)
        except ErrorNegocio as exc:
            duplicada = exc.status == 409 and ("ya está registrada" in str(exc) or "Repetida" in str(exc))
            item.update(estado="duplicada" if duplicada else "error", mensaje=str(exc))
            conteo["duplicadas" if duplicada else "errores"] += 1
        resultado.append(item)
    return {"resumen": conteo, "filas": resultado}


def previsualizar(archivo, usuario: str) -> dict:
    """Simula el cargue completo y lo deshace: muestra exactamente lo que pasaría."""
    filas = leer_archivo(archivo)
    with engine.connect() as conn:
        transaccion = conn.begin()
        try:
            return analizar(conn, filas, usuario)
        finally:
            transaccion.rollback()


def confirmar(archivo, usuario: str) -> dict:
    filas = leer_archivo(archivo)
    with engine.begin() as conn:
        return analizar(conn, filas, usuario)
