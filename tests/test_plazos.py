# -*- coding: utf-8 -*-
"""Plazos y adiciones en meses, días o ambos. Ejecutar: python -m pytest tests"""
from datetime import date, timedelta

import pytest

from modulos.pagos import calculos as c
from modulos.pagos.servicio import ErrorNegocio, datos_cuenta


def _cuenta(n, fin, meses=0, dias=0):
    return {"id": n, "cuenta": n, "fecha_inicio_contrato": "2026-02-01", "fecha_terminacion_contrato": fin,
            "valor_contrato": 4_500_000, "pago_mensual": 1_000_000, "pago_real": 1_000_000,
            "adicion_contrato": meses, "adicion_dias": dias}


def test_duracion_de_fecha_a_fecha():
    casos = {("2026-03-01", "2026-08-31"): (6, 0), ("2026-01-01", "2026-12-31"): (12, 0),
             ("2026-02-02", "2026-07-01"): (5, 0), ("2026-02-01", "2026-02-28"): (1, 0),
             ("2026-01-16", "2026-06-30"): (5, 15), ("2026-01-20", "2026-02-10"): (0, 22),
             ("2026-03-05", "2026-03-05"): (0, 1), ("2026-03-05", "2026-03-04"): (0, 0)}
    for (ini, fin), esperado in casos.items():
        assert c.duracion_comercial(c.a_fecha(ini), c.a_fecha(fin)) == esperado, (ini, fin)


def test_plazo_escrito_se_lee_igual():
    for dia in range(365):
        inicio = date(2026, 1, 1) + timedelta(days=dia)
        for plazo in ((0, 20), (1, 0), (4, 15), (11, 27)):
            fin = c.sumar_plazo(inicio, plazo[0], plazo[1]) - timedelta(days=1)
            assert c.duracion_comercial(inicio, fin) == plazo, (inicio, plazo)


def test_adicion_en_meses_y_dias():
    # 1-feb a 15-jun = 4 meses y 15 días por 4.500.000 → 1.000.000 al mes.
    r = c.resumen_contrato([_cuenta(1, "2026-06-15"), _cuenta(2, "2026-07-30", 1, 15)])
    assert r["duracion_texto"] == "4 meses y 15 días" and r["adicion_texto"] == "1 mes y 15 días"
    assert r["fecha_terminacion_inicial"] == "2026-06-15" and r["fecha_terminacion_vigente"] == "2026-07-30"
    assert r["valor_adiciones"] == 1_500_000 and r["cuentas_proyectadas"] == 6


def test_adicion_solo_en_dias_y_sin_adicion():
    r = c.resumen_contrato([_cuenta(1, "2026-06-15")], adicion_extra=(0, 10))
    assert r["fecha_terminacion_vigente"] == "2026-06-25" and r["valor_adiciones"] == 333_333.33
    assert c.resumen_contrato([_cuenta(1, "2026-06-15")])["adicion_texto"] == ""


def test_adicion_con_decimales_o_negativa_se_rechaza():
    base = {"numero_egreso": "EG-1", "pago_mensual": 1, "pago_real": 1}
    assert datos_cuenta({**base, "adicion_contrato": "1", "adicion_dias": "15"})["adicion_dias"] == 15
    assert datos_cuenta(base)["adicion_dias"] == 0
    for malo in ({"adicion_contrato": "1,5"}, {"adicion_dias": "-3"}, {"adicion_dias": "400"}):
        with pytest.raises(ErrorNegocio):
            datos_cuenta({**base, **malo})
