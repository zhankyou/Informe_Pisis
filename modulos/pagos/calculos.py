# -*- coding: utf-8 -*-
"""Reglas de negocio puras (sin base de datos) del seguimiento de pagos.

Antes estas cuentas estaban copiadas tres veces en el HTML; ahora el servidor es
la única fuente de verdad y la página solo muestra el resultado.
"""
import calendar
import re
from datetime import date
from decimal import Decimal

from modulos.nucleo.texto import p_dat

TOLERANCIA_PESOS = 1.0   # diferencias de redondeo que no se consideran saldo


# --- Clave del contrato ------------------------------------------------------------
def clave_documento(valor) -> str:
    """Solo letras y dígitos, en mayúscula: '1.000.000.001' → '1000000001'."""
    return re.sub(r"[^0-9A-Za-z]", "", str(valor or "")).upper()[:20]


def clave_contrato(valor) -> str:
    """Sin espacios y en mayúscula: ' 270 - 2026 ' → '270-2026'."""
    return re.sub(r"\s+", "", str(valor or "")).upper()[:50]


def texto_contrato(valor) -> str:
    """Forma en que se guarda/muestra: ' cps  270 - 2026 ' → 'CPS 270-2026'."""
    texto = re.sub(r"\s+", " ", str(valor or "")).strip().upper()
    return re.sub(r"\s*([-/])\s*", lambda m: m.group(1), texto)[:50]


def clave(documento, contrato) -> str:
    return f"{clave_documento(documento)}|{clave_contrato(contrato)}"


# --- Fechas (meses comerciales de 30 días) ---------------------------------------
def a_fecha(valor):
    """date desde date, 'AAAA-MM-DD' o 'DD/MM/AAAA' (None si no es válida)."""
    if isinstance(valor, date):
        return valor
    iso = p_dat(valor)
    return date.fromisoformat(iso) if iso else None


def sumar_meses(fecha: date, meses: int) -> date:
    """Suma meses sin desbordar el día (31-ene + 1 mes = 28/29-feb)."""
    total = fecha.month - 1 + meses
    anio, mes = fecha.year + total // 12, total % 12 + 1
    return date(anio, mes, min(fecha.day, calendar.monthrange(anio, mes)[1]))


def duracion_comercial(inicio: date, fin: date):
    """(meses, días) entre dos fechas incluyendo ambas, con meses de 30 días."""
    if not inicio or not fin or fin < inicio:
        return 0, 0
    meses = (fin.year - inicio.year) * 12 + (fin.month - inicio.month)
    dias = fin.day - inicio.day + 1
    if dias <= 0:
        meses -= 1
        dias += 30
    if dias >= 30:
        meses += dias // 30
        dias %= 30
    return max(meses, 0), dias


def texto_duracion(meses: int, dias: int) -> str:
    """Formato histórico de ``numero_pagos``: '5' o '5,12' (meses,días)."""
    return f"{meses},{dias}" if dias else str(meses)


def leer_duracion(texto):
    partes = str(texto or "0").replace(".", ",").split(",")
    try:
        return int(partes[0] or 0), int(partes[1]) if len(partes) > 1 and partes[1] else 0
    except ValueError:
        return 0, 0


def _num(valor) -> float:
    if isinstance(valor, Decimal):
        return float(valor)
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


# --- Resumen de un contrato --------------------------------------------------------
def resumen_contrato(cuentas: list, adicion_extra: int = 0) -> dict:
    """Totales de un contrato a partir de sus cuentas (filas de la tabla).

    ``adicion_extra`` permite simular una nueva adición antes de guardarla.
    """
    if not cuentas:
        return {}
    ordenadas = sorted(cuentas, key=lambda c: (int(c.get("cuenta") or 0), c.get("id") or 0))
    base = ordenadas[0]
    inicio = a_fecha(base.get("fecha_inicio_contrato"))
    adicion = max([int(c.get("adicion_contrato") or 0) for c in ordenadas] + [adicion_extra])
    fines = [f for f in (a_fecha(c.get("fecha_terminacion_contrato")) for c in ordenadas) if f]
    adicion_registrada = max(int(c.get("adicion_contrato") or 0) for c in ordenadas)
    fin_vigente_registrado = max(fines) if fines else None
    fin_inicial = sumar_meses(fin_vigente_registrado, -adicion_registrada) if fin_vigente_registrado else None
    fin_vigente = sumar_meses(fin_inicial, adicion) if fin_inicial else None

    if inicio and fin_inicial:
        meses, dias = duracion_comercial(inicio, fin_inicial)
    else:
        meses, dias = leer_duracion(base.get("numero_pagos"))
    meses_pactados = meses + dias / 30
    if inicio and fin_vigente:
        m_tot, d_tot = duracion_comercial(inicio, fin_vigente)
        cuentas_proyectadas = m_tot + (1 if d_tot else 0)
    else:
        cuentas_proyectadas = meses + (1 if dias else 0) + adicion

    valor_inicial = _num(base.get("valor_contrato"))
    promedio = valor_inicial / meses_pactados if meses_pactados else 0.0
    valor_adiciones = round(promedio * adicion, 2)
    monto_total = round(valor_inicial + valor_adiciones, 2)

    total_pagado = round(sum(_num(c.get("pago_real")) for c in ordenadas), 2)
    total_esperado = round(sum(_num(c.get("pago_mensual")) for c in ordenadas), 2)
    no_cobrado = round(total_esperado - total_pagado, 2)
    registradas = len(ordenadas)
    pendientes = max(cuentas_proyectadas - registradas, 0)
    cerrado = registradas >= cuentas_proyectadas > 0 or total_pagado >= monto_total - TOLERANCIA_PESOS > 0

    return {
        "fecha_inicio": inicio.isoformat() if inicio else None,
        "fecha_terminacion_inicial": fin_inicial.isoformat() if fin_inicial else None,
        "fecha_terminacion_vigente": fin_vigente.isoformat() if fin_vigente else None,
        "duracion_pactada": texto_duracion(meses, dias),
        "meses_adicion": adicion,
        "valor_inicial": valor_inicial,
        "valor_mensual_promedio": round(promedio, 2),
        "valor_adiciones": valor_adiciones,
        "monto_total_contrato": monto_total,
        "monto_total_pagado": total_pagado,
        "monto_esperado_cuentas": total_esperado,
        "monto_no_cobrado": no_cobrado,
        "saldo_sin_ejecutar": round(max(monto_total - total_pagado, 0), 2),
        "pendiente_por_facturar": round(max(monto_total - total_esperado, 0), 2),
        "porcentaje_ejecucion": round(total_pagado / monto_total * 100, 2) if monto_total else 0.0,
        "cuentas_registradas": registradas,
        "cuentas_proyectadas": cuentas_proyectadas,
        "cuentas_pendientes": pendientes,
        "cuentas_con_egreso": sum(1 for c in ordenadas if str(c.get("numero_egreso") or "").strip()),
        "siguiente_cuenta": max(int(c.get("cuenta") or 0) for c in ordenadas) + 1,
        "pago_sugerido": _num(ordenadas[-1].get("pago_mensual")) or round(promedio, 2),
        "cerrado": bool(cerrado),
        "estado": "cerrado" if cerrado else "activo",
    }


def historial(cuentas: list, monto_total: float) -> list:
    """Cuentas en orden con diferencia, pagado acumulado y saldo tras cada pago."""
    acumulado, salida = 0.0, []
    for c in sorted(cuentas, key=lambda x: (int(x.get("cuenta") or 0), x.get("id") or 0)):
        esperado, real = _num(c.get("pago_mensual")), _num(c.get("pago_real"))
        acumulado = round(acumulado + real, 2)
        salida.append({
            **c,
            "pago_mensual": esperado,
            "pago_real": real,
            "no_cobrado": round(esperado - real, 2),
            "pagado_acumulado": acumulado,
            "saldo_contrato": round(max(monto_total - acumulado, 0), 2),
            "porcentaje_acumulado": round(acumulado / monto_total * 100, 2) if monto_total else 0.0,
        })
    return salida
