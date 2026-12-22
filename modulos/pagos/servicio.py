# -*- coding: utf-8 -*-
"""Casos de uso del seguimiento de pagos: consultar, registrar, editar y papelera."""
import re
from datetime import date

from sqlalchemy.exc import IntegrityError

from modulos.nucleo.db import engine
from modulos.nucleo.texto import p_num, texto_corto
from modulos.pagos import calculos as calc
from modulos.pagos import repositorio as repo

MAX_MESES_ADICION = 60
MAX_DIAS_ADICION = 365


class ErrorNegocio(Exception):
    """Error de validación que se muestra tal cual al usuario."""

    def __init__(self, mensaje, status=400, **extra):
        super().__init__(mensaje)
        self.status, self.extra = status, extra


# --- Normalización y validación ------------------------------------------------------
def _url_segura(valor) -> str:
    url = texto_corto(valor, 1000)
    if url and not re.match(r"^https?://", url, re.I):
        raise ErrorNegocio("El link SECOP debe comenzar por http:// o https://")
    return url


def datos_contrato(d: dict) -> dict:
    """Campos del contrato (padre) normalizados y validados."""
    datos = {
        "nombre_completo": texto_corto(d.get("nombre_completo"), 200, mayus=True),
        "numero_documento": calc.clave_documento(d.get("numero_documento")),
        "contrato": calc.texto_contrato(d.get("contrato")),
        "fecha_inicio_contrato": calc.a_fecha(d.get("fecha_inicio_contrato")),
        "fecha_terminacion_inicial": calc.a_fecha(d.get("fecha_terminacion_contrato")),
        "link_secop": _url_segura(d.get("link_secop")),
        "numero_cdp": texto_corto(d.get("numero_cdp"), 50, mayus=True),
        "numero_rp": texto_corto(d.get("numero_rp"), 50, mayus=True),
        "nombre_supervisor": texto_corto(d.get("nombre_supervisor"), 200, mayus=True),
        "cedula_supervisor": calc.clave_documento(d.get("cedula_supervisor")),
        "valor_contrato": round(p_num(d.get("valor_contrato")), 2),
    }
    faltan = [etiqueta for campo, etiqueta in (
        ("numero_documento", "N° documento"), ("contrato", "N° contrato"), ("nombre_completo", "nombre"),
        ("fecha_inicio_contrato", "fecha de inicio"), ("fecha_terminacion_inicial", "fecha de terminación"),
        ("link_secop", "link SECOP"), ("numero_cdp", "N° CDP"), ("nombre_supervisor", "supervisor"),
    ) if not datos[campo]]
    if faltan:
        raise ErrorNegocio("Faltan datos del contrato: " + ", ".join(faltan) + ".")
    if len(datos["numero_documento"]) < 5:
        raise ErrorNegocio("El número de documento debe tener al menos 5 caracteres.")
    if datos["fecha_terminacion_inicial"] < datos["fecha_inicio_contrato"]:
        raise ErrorNegocio("La fecha de terminación no puede ser anterior a la de inicio.")
    if datos["valor_contrato"] <= 0:
        raise ErrorNegocio("El valor del contrato debe ser mayor que cero.")
    meses, dias = calc.duracion_comercial(datos["fecha_inicio_contrato"], datos["fecha_terminacion_inicial"])
    datos["numero_pagos"] = calc.texto_duracion(meses, dias)
    return datos


def _entero(valor, etiqueta: str, maximo: int) -> int:
    """Entero entre 0 y ``maximo``. Un decimal se rechaza: '1,5' no dice si son 5 días o medio mes."""
    numero = p_num(valor)
    if numero != int(numero):
        raise ErrorNegocio(f"{etiqueta}: use números enteros y escriba los meses y los días por separado.")
    if not 0 <= numero <= maximo:
        raise ErrorNegocio(f"{etiqueta}: debe estar entre 0 y {maximo}.")
    return int(numero)


def datos_cuenta(d: dict) -> dict:
    """Campos de la cuenta (hijo) normalizados y validados."""
    datos = {
        "cuenta": int(p_num(d.get("cuenta"))) or None,
        "pago_mensual": round(p_num(d.get("pago_mensual")), 2),
        "pago_real": round(p_num(d.get("pago_real")), 2),
        "numero_egreso": texto_corto(d.get("numero_egreso"), 50, mayus=True),
        "adicion_contrato": _entero(d.get("adicion_contrato"), "Meses de adición", MAX_MESES_ADICION),
        "adicion_dias": _entero(d.get("adicion_dias"), "Días de adición", MAX_DIAS_ADICION),
        "observaciones": texto_corto(d.get("observaciones"), 500, mayus=True),
    }
    if not datos["numero_egreso"]:
        raise ErrorNegocio("El N° de egreso es obligatorio.")
    if datos["pago_mensual"] <= 0:
        raise ErrorNegocio("El pago mensual esperado debe ser mayor que cero.")
    if datos["pago_real"] < 0:
        raise ErrorNegocio("El pago real no puede ser negativo.")
    if datos["cuenta"] is not None and datos["cuenta"] < 1:
        raise ErrorNegocio("El número de cuenta debe ser 1 o mayor.")
    return datos


# --- Armado de la respuesta -----------------------------------------------------------
def armar_contrato(cuentas: list) -> dict:
    base = sorted(cuentas, key=lambda c: (int(c.get("cuenta") or 0), c.get("id") or 0))[0]
    resumen = calc.resumen_contrato(cuentas)
    campos = {k: base.get(k) for k in ("nombre_completo", "numero_documento", "contrato", "link_secop",
                                       "numero_cdp", "numero_rp", "nombre_supervisor", "cedula_supervisor",
                                       "valor_contrato", "numero_pagos", "fecha_inicio_contrato")}
    return {
        "clave": calc.clave(base["numero_documento"], base["contrato"]),
        **campos,
        "fecha_terminacion_inicial": resumen.get("fecha_terminacion_inicial"),
        "fecha_terminacion_vigente": resumen.get("fecha_terminacion_vigente"),
        "ultima_actividad": max(str(c.get("actualizado_en") or c.get("fecha_registro") or "") for c in cuentas),
        "resumen": resumen,
        "cuentas": calc.historial(cuentas, resumen.get("monto_total_contrato", 0)),
    }


def agrupar(filas: list) -> list:
    grupos = {}
    for f in filas:
        grupos.setdefault(calc.clave(f["numero_documento"], f["contrato"]), []).append(f)
    return [armar_contrato(c) for c in grupos.values()]


TOTALES = ("monto_total_contrato", "monto_total_pagado", "monto_no_cobrado", "saldo_sin_ejecutar",
           "pendiente_por_facturar", "cuentas_registradas", "cuentas_pendientes")


def totales(contratos: list) -> dict:
    t = {k: round(sum(c["resumen"][k] for c in contratos), 2) for k in TOTALES}
    t["contratos"] = len(contratos)
    t["contratos_cerrados"] = sum(1 for c in contratos if c["resumen"]["cerrado"])
    t["porcentaje_ejecucion"] = (round(t["monto_total_pagado"] / t["monto_total_contrato"] * 100, 2)
                                 if t["monto_total_contrato"] else 0.0)
    return t


# --- Consultas --------------------------------------------------------------------------
def marcar_egresos(contratos: list, repetidos: set) -> list:
    """Estado del N° de egreso por cuenta (OK, SIN EGRESO, REPETIDO) y resumen por contrato."""
    for k in contratos:
        for c in k["cuentas"]:
            clave = repo.clave_egreso(c.get("numero_egreso"))
            c["estado_egreso"] = "SIN EGRESO" if not clave else ("REPETIDO" if clave in repetidos else "OK")
        k["resumen"]["egresos"] = [c["numero_egreso"] for c in k["cuentas"] if c.get("numero_egreso")]
        k["resumen"]["cuentas_sin_egreso"] = sum(1 for c in k["cuentas"] if c["estado_egreso"] == "SIN EGRESO")
        k["resumen"]["egresos_repetidos"] = sum(1 for c in k["cuentas"] if c["estado_egreso"] == "REPETIDO")
    return contratos


def consultar(texto="", documento="", contrato="", estado="todos", papelera=False):
    with engine.connect() as conn:
        filas = repo.listar(conn, texto_corto(texto, 100), calc.clave_documento(documento),
                            calc.clave_contrato(contrato), papelera)
        repetidos = set() if papelera else repo.egresos_repetidos(conn)
    if papelera:
        return filas, {}
    contratos = marcar_egresos(agrupar(filas), repetidos)
    if estado in ("activo", "cerrado"):
        contratos = [c for c in contratos if c["resumen"]["estado"] == estado]
    contratos.sort(key=lambda c: c["ultima_actividad"], reverse=True)
    return contratos, totales(contratos)


def obtener_contrato(documento, contrato):
    with engine.connect() as conn:
        cuentas = repo.cuentas_de_contrato(conn, calc.clave_documento(documento), calc.clave_contrato(contrato))
        repetidos = repo.egresos_repetidos(conn) if cuentas else set()
    return marcar_egresos([armar_contrato(cuentas)], repetidos)[0] if cuentas else None


# --- Escrituras --------------------------------------------------------------------------
def _fila_nueva(contrato: dict, cuenta: dict) -> dict:
    fila = {k: v for k, v in contrato.items() if k != "fecha_terminacion_inicial"}
    fila.update(cuenta)
    fila["fecha_terminacion_contrato"] = calc.sumar_plazo(contrato["fecha_terminacion_inicial"],
                                                          *calc.adicion_de(cuenta))
    return fila


def contrato_de_cuentas(cuentas: list) -> dict:
    """Datos del contrato ya registrado (para que una cuenta nueva no los cambie)."""
    base = sorted(cuentas, key=lambda c: (int(c.get("cuenta") or 0), c.get("id") or 0))[0]
    resumen = calc.resumen_contrato(cuentas)
    datos = {k: base.get(k) for k in repo.CAMPOS_CONTRATO}
    datos["fecha_inicio_contrato"] = calc.a_fecha(base.get("fecha_inicio_contrato"))
    datos["fecha_terminacion_inicial"] = calc.a_fecha(resumen.get("fecha_terminacion_inicial")) or date.today()
    datos["numero_pagos"] = resumen.get("duracion_pactada") or datos.get("numero_pagos") or "0"
    return datos


def preparar_cuenta(conn, payload: dict, bloquear=False):
    """Valida una cuenta nueva y devuelve (fila_lista_para_insertar, advertencias)."""
    doc = calc.clave_documento(payload.get("numero_documento"))
    con = calc.clave_contrato(payload.get("contrato"))
    if not doc or not con:
        raise ErrorNegocio("El N° de documento y el N° de contrato son obligatorios.")
    cuenta = datos_cuenta(payload)
    existentes = repo.cuentas_de_contrato(conn, doc, con, bloquear=bloquear)
    advertencias = []
    if existentes:
        contrato = contrato_de_cuentas(existentes)
        resumen = calc.resumen_contrato(existentes, adicion_extra=calc.adicion_de(cuenta))
        numero = cuenta["cuenta"] or resumen["siguiente_cuenta"]
        if any(int(c["cuenta"]) == numero for c in existentes):
            raise ErrorNegocio(f"La cuenta N° {numero} ya está registrada para el contrato {contrato['contrato']} "
                               f"del documento {doc}.", 409)
        if resumen["cerrado"]:
            raise ErrorNegocio("El contrato ya está ejecutado (100% o todas sus cuentas registradas). "
                               "Si hubo una adición, indique sus meses y/o días.", 409)
    else:
        contrato = datos_contrato(payload)
        numero = cuenta["cuenta"] or 1
        otros = [d for d in repo.documentos_con_contrato(conn, con) if d != doc]
        if otros:
            advertencias.append(f"El contrato {contrato['contrato']} también está registrado con otro documento "
                                f"({', '.join(otros)}). Se guardó como un contrato distinto.")
    cuenta["cuenta"] = numero
    return _fila_nueva(contrato, cuenta), advertencias


def registrar_cuenta(payload: dict, usuario: str):
    try:
        with engine.begin() as conn:
            fila, advertencias = preparar_cuenta(conn, payload, bloquear=True)
            repo.insertar(conn, fila, usuario)
    except IntegrityError:
        raise ErrorNegocio("Esa cuenta ya existe para este documento y contrato.", 409)
    return obtener_contrato(fila["numero_documento"], fila["contrato"]), advertencias


def editar_cuenta(pid: int, payload: dict, usuario: str):
    cambios = datos_cuenta(payload)
    try:
        with engine.begin() as conn:
            actual = repo.obtener(conn, pid)
            if not actual:
                raise ErrorNegocio("La cuenta no existe o está en la papelera.", 404)
            hermanas = repo.cuentas_de_contrato(conn, calc.clave_documento(actual["numero_documento"]),
                                                calc.clave_contrato(actual["contrato"]), bloquear=True)
            cambios["cuenta"] = cambios["cuenta"] or actual["cuenta"]
            if any(int(c["cuenta"]) == cambios["cuenta"] and c["id"] != pid for c in hermanas):
                raise ErrorNegocio(f"La cuenta N° {cambios['cuenta']} ya existe en este contrato.", 409)
            inicial = calc.a_fecha(calc.resumen_contrato(hermanas)["fecha_terminacion_inicial"])
            if inicial:
                cambios["fecha_terminacion_contrato"] = calc.sumar_plazo(inicial, *calc.adicion_de(cambios))
            repo.actualizar(conn, pid, cambios, usuario)
    except IntegrityError:
        raise ErrorNegocio("Esa cuenta ya existe para este documento y contrato.", 409)
    return obtener_contrato(actual["numero_documento"], actual["contrato"])


def editar_contrato(documento, contrato, payload: dict, usuario: str):
    """Cambia los datos del contrato en todas sus cuentas (incluido documento o número)."""
    nuevos = datos_contrato(payload)
    try:
        with engine.begin() as conn:
            cuentas = repo.cuentas_de_contrato(conn, calc.clave_documento(documento),
                                               calc.clave_contrato(contrato), bloquear=True)
            if not cuentas:
                raise ErrorNegocio("El contrato no existe.", 404)
            nueva_clave = calc.clave(nuevos["numero_documento"], nuevos["contrato"])
            if nueva_clave != calc.clave(documento, contrato) and repo.cuentas_de_contrato(
                    conn, calc.clave_documento(nuevos["numero_documento"]), calc.clave_contrato(nuevos["contrato"])):
                raise ErrorNegocio("Ya existe otro contrato con ese documento y número. No se unen contratos "
                                   "automáticamente.", 409)
            inicial = nuevos.pop("fecha_terminacion_inicial")
            for c in cuentas:
                cambios = {**nuevos, "fecha_terminacion_contrato":
                           calc.sumar_plazo(inicial, *calc.adicion_de(c))}
                repo.actualizar(conn, c["id"], cambios, usuario)
    except IntegrityError:
        raise ErrorNegocio("El cambio generaría cuentas duplicadas.", 409)
    return obtener_contrato(nuevos["numero_documento"], nuevos["contrato"])


def eliminar_cuenta(pid: int, usuario: str):
    with engine.begin() as conn:
        if not repo.mover_a_papelera(conn, pid, usuario):
            raise ErrorNegocio("La cuenta no existe o ya estaba en la papelera.", 404)


def restaurar_cuenta(pid: int, usuario: str):
    with engine.begin() as conn:
        fila = repo.obtener(conn, pid, incluir_eliminadas=True)
        if not fila or not fila.get("eliminado_en"):
            raise ErrorNegocio("La cuenta no está en la papelera.", 404)
        activas = repo.cuentas_de_contrato(conn, calc.clave_documento(fila["numero_documento"]),
                                           calc.clave_contrato(fila["contrato"]))
        if any(int(c["cuenta"]) == int(fila["cuenta"]) for c in activas):
            raise ErrorNegocio(f"No se puede restaurar: la cuenta N° {fila['cuenta']} ya fue registrada de nuevo "
                               "en ese contrato.", 409)
        repo.restaurar(conn, pid, usuario)
