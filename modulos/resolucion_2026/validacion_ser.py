# -*- coding: utf-8 -*-
"""Normaliza y valida registros SER124DREC con las reglas del anexo técnico.

Capítulo 2 del anexo: MAYÚSCULAS, sin tildes ni caracteres especiales, sin '|',
decimales con punto y sin separador de miles, fechas AAAA-MM-DD.
"""
import re
from collections import defaultdict
from datetime import date

from modulos.nucleo.texto import es_vacio, p_dat, p_num, sin_tildes
from modulos.resolucion_2026.anexo_ser124drec import FECHA_NO_APLICA, TIPOS, Campo, TipoRegistro

_BASE = ("id_recurso", "nit_entidad")


def _codigo(valor) -> str:
    """'1- Contrato' → '1'; 'NA- No aplica' → 'NA'; ' cc ' → 'CC'."""
    texto = sin_tildes(str(valor)).strip().upper()
    return re.split(r"[\s\-–.:]+", texto, maxsplit=1)[0] if texto else ""


def _texto(valor, permitir_especiales: bool) -> str:
    texto = sin_tildes(str(valor)).upper().replace("|", " ").replace('"', "").replace("“", "").replace("”", "")
    texto = re.sub(r"[\r\n\t]+", " ", texto)
    if not permitir_especiales:
        texto = re.sub(r"[^A-Z0-9 \-_/.]", "", texto)
    return re.sub(r"\s{2,}", " ", texto).strip()


def normalizar_campo(campo: Campo, valor):
    """Devuelve (valor_normalizado | None, error | None, advertencia | None)."""
    if es_vacio(valor) or str(valor).strip() == "":
        if campo.tipo == "F" and campo.fecha_no_aplica:
            return FECHA_NO_APLICA, None, None
        return None, None, None
    if campo.opciones:
        codigo = _codigo(valor)
        if codigo not in campo.opciones:
            return None, f"{campo.etiqueta}: '{valor}' no es válido. Opciones: {', '.join(campo.opciones)}.", None
        return codigo, None, None
    if campo.tipo == "N":
        texto = str(valor).strip()
        texto = texto.split("-")[0] if campo.columna in ("nit_entidad", "nit_banco") else texto
        if re.fullmatch(r"\d+\.0+", texto):           # Excel convierte 123 en 123.0
            texto = texto.split(".")[0]
        digitos = re.sub(r"[\s.,]", "", texto)
        if not digitos.isdigit():
            return None, f"{campo.etiqueta}: solo se permiten números.", None
        if len(digitos) > campo.largo:
            return None, f"{campo.etiqueta}: máximo {campo.largo} dígitos.", None
        return digitos, None, None
    if campo.tipo == "D":
        numero = round(p_num(valor), 2)
        if campo.minimo is not None and numero < campo.minimo:
            return None, f"{campo.etiqueta}: debe ser mayor que {0 if campo.minimo < 1 else campo.minimo}.", None
        if campo.maximo is not None and numero > campo.maximo:
            return None, f"{campo.etiqueta}: máximo {campo.maximo:g}.", None
        return numero, None, None
    if campo.tipo == "F":
        iso = p_dat(valor)
        return (iso, None, None) if iso else (None, f"{campo.etiqueta}: fecha inválida (use AAAA-MM-DD).", None)
    texto = _texto(valor, permitir_especiales=campo.tipo == "T")
    if len(texto) > campo.largo:
        if campo.tipo == "T":
            return texto[:campo.largo], None, f"{campo.etiqueta}: se recortó a {campo.largo} caracteres."
        return None, f"{campo.etiqueta}: máximo {campo.largo} caracteres.", None
    return texto or None, None, None


def normalizar_fila(tipo: TipoRegistro, datos: dict):
    """Fila lista para guardar + errores (bloquean) + advertencias (no bloquean)."""
    fila, errores, avisos = {}, [], []
    for campo in tipo.campos:
        valor, error, aviso = normalizar_campo(campo, datos.get(campo.columna))
        fila[campo.columna] = valor
        errores += [error] if error else []
        avisos += [aviso] if aviso else []
    indicador = fila.get(tipo.indicador)
    for campo in tipo.campos:
        if campo.requerido and fila[campo.columna] in (None, ""):
            errores.append(f"{campo.etiqueta} es obligatorio.")
    if indicador == "NA":
        # Con NA el anexo exige los campos de detalle vacíos.
        for campo in tipo.campos[3:]:
            fila[campo.columna] = None
        return fila, errores, avisos
    if indicador:
        faltan = [c.etiqueta for c in tipo.campos[3:] if fila[c.columna] in (None, "")]
        if faltan:
            errores.append("Con indicador I, A o E se deben diligenciar: " + ", ".join(faltan) + ".")
    if fila.get("id_recurso") and not re.fullmatch(r"ID[0-9A-Z]{10}", fila["id_recurso"]):
        errores.append("ID Recurso debe tener 12 caracteres y empezar por 'ID' (ej: ID2202623619).")
    if fila.get("nit_entidad") and len(fila["nit_entidad"]) != 9:
        errores.append("El NIT de la entidad debe tener 9 dígitos, sin dígito de verificación.")
    errores += _reglas_cruzadas(tipo, fila)
    return fila, errores, avisos


def _reglas_cruzadas(tipo, fila) -> list:
    errores = []
    if tipo.numero == "3":
        ini, fin = fila.get("fecha_contrato"), fila.get("fecha_terminacion")
        if ini and fin and FECHA_NO_APLICA not in (ini, fin) and fin <= ini:
            errores.append("La fecha de terminación debe ser posterior a la fecha del contrato.")
    if tipo.numero == "5":
        if (fila.get("valor_pagado") or 0) > 0 and (fila.get("valor_ejecutado") or 0) == 0:
            errores.append("Si hay valor pagado debe existir valor obligado en el periodo.")
    return errores


def clave_unica(tipo: TipoRegistro, fila: dict) -> tuple:
    return tuple(str(fila.get(c) or "") for c in tipo.unicos) + (fila.get(tipo.indicador) or "",)


def validar_conjunto(filas_por_tipo: dict) -> list:
    """Reglas entre registros (para el TXT): sumas, contratos inexistentes, duplicados.

    ``filas_por_tipo``: {"2": [filas], "3": [...], ...}. Devuelve [{"tipo", "fila", "mensaje"}].
    """
    hallazgos = []
    vivas = {n: [f for f in filas if f.get(_indicador(n)) in ("I", "A")] for n, filas in filas_por_tipo.items()}
    incorporado = defaultdict(float)
    for f in vivas.get("2", []):
        incorporado[f["id_recurso"]] += float(f.get("valor_incorporado") or 0)
    contratado, valor_contrato = defaultdict(float), {}
    for f in vivas.get("3", []):
        contratado[f["id_recurso"]] += float(f.get("valor_contrato") or 0)
        valor_contrato[(f["id_recurso"], f["num_contrato"])] = float(f.get("valor_contrato") or 0)
    for recurso, total in contratado.items():
        if incorporado.get(recurso) and total > incorporado[recurso] + 0.5:
            hallazgos.append({"tipo": "3", "fila": None, "mensaje":
                              f"{recurso}: la suma de contratos ({total:,.2f}) supera el valor incorporado "
                              f"({incorporado[recurso]:,.2f})."})
    pagado = defaultdict(float)
    for n in ("4", "5"):
        for f in vivas.get(n, []):
            llave = (f["id_recurso"], f["num_contrato"])
            if valor_contrato and llave not in valor_contrato:
                hallazgos.append({"tipo": n, "fila": f.get("id"), "mensaje":
                                  f"El contrato {f['num_contrato']} no está reportado en el registro tipo 3."})
            if n == "5":
                pagado[llave] += float(f.get("valor_pagado") or 0)
    for llave, total in pagado.items():
        if llave in valor_contrato and total > valor_contrato[llave] + 0.5:
            hallazgos.append({"tipo": "5", "fila": None, "mensaje":
                              f"Contrato {llave[1]}: lo pagado ({total:,.2f}) supera el valor del contrato "
                              f"({valor_contrato[llave]:,.2f})."})
    return hallazgos


def _indicador(numero: str) -> str:
    return TIPOS[numero].indicador


def periodo_de(fecha_corte: str) -> str:
    """'2026-07-31' → '2026-07'."""
    iso = p_dat(fecha_corte) or date.today().isoformat()
    return iso[:7]
