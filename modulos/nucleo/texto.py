# -*- coding: utf-8 -*-
"""Limpieza y conversión de textos, números y fechas (un único lugar)."""
import re
import unicodedata
from datetime import date, datetime

VACIOS = {"", "nan", "none", "null", "nat", "undefined"}


def es_vacio(valor) -> bool:
    return valor is None or str(valor).strip().lower() in VACIOS


def sin_tildes(texto) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(texto)) if unicodedata.category(c) != "Mn")


def normalizar_cadena(texto) -> str:
    """Minúsculas, sin tildes ni espacios a los lados (para comparar nombres)."""
    return "" if es_vacio(texto) else sin_tildes(texto).lower().strip()


def limpiar_ansi(texto) -> str:
    """Texto plano en mayúsculas apto para archivos PISIS separados por '|'."""
    if es_vacio(texto):
        return ""
    return re.sub(r"[^A-Za-z0-9 \-\.\,\;\:]", "", sin_tildes(str(texto).replace("|", ""))).strip().upper()


def sanitizar_pisis(texto, max_len=None) -> str:
    if es_vacio(texto):
        return ""
    val = sin_tildes(str(texto).upper()).replace("N°", "NO").replace("°", "NO").replace('"', "")
    val = re.sub(r"[^A-Z0-9\s/.,-]", "", val)
    val = re.sub(r"\s{2,}", " ", val).strip()
    return val[:max_len] if max_len else val


def p_num(valor, tipo=float):
    """Convierte '1.234.567,89', '1234567.89' o '$ 1,234' a número (0 si no se puede)."""
    if es_vacio(valor):
        return tipo(0)
    if isinstance(valor, (int, float)):
        return tipo(valor)
    s = re.sub(r"[^\d\.\,-]", "", str(valor)).strip()
    if "," in s and "." in s:
        # El separador que aparece de último es el decimal.
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        partes = s.split(",")
        s = s.replace(",", "") if len(partes[-1]) == 3 and len(partes) > 1 else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return tipo(float(s))
    except ValueError:
        return tipo(0)


def p_dat(valor):
    """Fecha en formato ISO 'AAAA-MM-DD' desde dd/mm/aaaa, aaaa-mm-dd o datetime."""
    if isinstance(valor, (date, datetime)):
        return valor.strftime("%Y-%m-%d")
    if es_vacio(valor):
        return None
    s = str(valor).strip().split(" ")[0].split("T")[0]
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})$", s)
    if m:
        s = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    m = re.match(r"^(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})$", s)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return None


def texto_corto(valor, limite: int, mayus: bool = False) -> str:
    """Texto recortado y sin espacios extremos; ``''`` si viene vacío."""
    if es_vacio(valor):
        return ""
    s = re.sub(r"\s+", " ", str(valor)).strip()
    return (s.upper() if mayus else s)[:limite]
