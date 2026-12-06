# -*- coding: utf-8 -*-
"""Indicadores de cobertura (por territorio) y de componentes (municipio), mes a mes.

El mes se guarda como 'AAAA-MM'. El servidor calcula el porcentaje (no se confía
en el navegador). Un territorio solo puede guardar sus propios indicadores.
"""
import hmac
import re
from datetime import date

from flask import Blueprint, Response, request
from sqlalchemy import text

from modulos.indicadores.catalogo import CATALOGOS, TERRITORIOS
from modulos.indicadores.reporte import excel_indicadores
from modulos.nucleo.db import engine
from modulos.nucleo.extensiones import limiter
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import GESTORES, generar_token_jwt, roles_requeridos, usuario_actual

indicadores_bp = Blueprint("indicadores", __name__)
MAX_INTENTOS = 3
TABLAS = {"cobertura": "indicadores_cobertura", "componentes": "indicadores_componentes"}


def _mes(valor) -> str:
    texto = str(valor or "").strip()[:7]
    return texto if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", texto) else ""


def _territorio(valor) -> str:
    texto = str(valor or "").strip().upper()
    return texto if texto in TERRITORIOS else ""


def leer_valores(conn, tipo: str, mes: str, territorio: str = "") -> dict:
    sql = f"SELECT id_indicador, numerador, denominador, porcentaje, observaciones FROM {TABLAS[tipo]} WHERE mes = :m"
    params = {"m": mes}
    if tipo == "cobertura":
        sql += " AND territorio = :t"
        params["t"] = territorio
    return {r["id_indicador"]: dict(r) for r in conn.execute(text(sql), params).mappings()}


@indicadores_bp.get("/api/indicadores_<tipo>/catalogo")
def catalogo(tipo):
    if tipo not in CATALOGOS:
        return error("Tipo de indicador no válido.", 404)
    return ok(data=CATALOGOS[tipo], territorios=TERRITORIOS if tipo == "cobertura" else [],
              mes_actual=date.today().strftime("%Y-%m"))


@indicadores_bp.post("/api/indicadores_cobertura/auth")
@limiter.limit("10 per minute")
def auth_ind_cob():
    datos = request.get_json(silent=True) or {}
    territorio, codigo = _territorio(datos.get("territorio")), str(datos.get("codigo", "")).strip()
    if not territorio:
        return error("Seleccione un territorio válido.")
    with engine.begin() as conn:
        fila = conn.execute(text("SELECT * FROM territorios_cobertura WHERE territorio = :t"),
                            {"t": territorio}).mappings().fetchone()
        if not fila:
            return error("El territorio no tiene código de ingreso asignado. Solicítelo a la coordinación.", 404)
        if fila["bloqueado"]:
            return error("El territorio está bloqueado por intentos fallidos. Pida a la coordinación que lo "
                         "desbloquee.", 403)
        if codigo and hmac.compare_digest(str(fila["codigo_ingreso"]), codigo):
            conn.execute(text("UPDATE territorios_cobertura SET intentos_fallidos = 0 WHERE territorio = :t"),
                         {"t": territorio})
            return ok("Código correcto.", token_sesion=generar_token_jwt(territorio, "territorio"),
                      territorio=territorio)
        intentos = (fila["intentos_fallidos"] or 0) + 1
        conn.execute(text("UPDATE territorios_cobertura SET intentos_fallidos = :i, bloqueado = :b WHERE territorio = :t"),
                     {"i": intentos, "b": intentos >= MAX_INTENTOS, "t": territorio})
    restantes = MAX_INTENTOS - intentos
    return error(f"Código incorrecto. Le quedan {restantes} intento(s)." if restantes > 0
                 else "Código incorrecto. El territorio quedó bloqueado.", 401)


@indicadores_bp.post("/api/indicadores_cobertura/desbloquear")
@roles_requeridos(*GESTORES)
def desbloquear(usuario):
    territorio = _territorio((request.get_json(silent=True) or {}).get("territorio"))
    with engine.begin() as conn:
        n = conn.execute(text("UPDATE territorios_cobertura SET bloqueado = FALSE, intentos_fallidos = 0 "
                              "WHERE territorio = :t"), {"t": territorio}).rowcount
    return ok(f"Territorio {territorio} desbloqueado.") if n else error("Territorio no encontrado.", 404)


@indicadores_bp.get("/api/indicadores_<tipo>/datos")
def datos(tipo):
    if tipo not in TABLAS:
        return error("Tipo de indicador no válido.", 404)
    mes, territorio = _mes(request.args.get("mes")), _territorio(request.args.get("territorio"))
    if not mes or (tipo == "cobertura" and not territorio):
        return error("Indique el mes" + (" y el territorio." if tipo == "cobertura" else "."))
    with engine.connect() as conn:
        return ok(data=list(leer_valores(conn, tipo, mes, territorio).values()))


def _numero(valor, etiqueta):
    """Obligatorio y mayor o igual a 0 (0 es un valor válido; vacío no)."""
    if valor is None or str(valor).strip() == "":
        raise ValueError(f"{etiqueta}: no puede quedar vacío (use 0 si no aplica).")
    numero = float(str(valor).replace(",", "."))
    if numero < 0:
        raise ValueError(f"{etiqueta}: no se permiten valores negativos.")
    return numero


def _calcular(indicador, fila):
    nombre = f"Indicador {indicador['id']}"
    num = _numero(fila.get("num"), f"{nombre} ({'cantidad' if indicador['absoluto'] else 'numerador'})")
    if indicador["absoluto"]:
        return num, None, None
    den = _numero(fila.get("den"), f"{nombre} (denominador)")
    if den == 0 and num > 0:
        raise ValueError(f"{nombre}: con denominador 0 el numerador también debe ser 0.")
    return num, den, round(num / den * 100, 2) if den else 0.0


@indicadores_bp.post("/api/indicadores_<tipo>/guardar")
def guardar(tipo):
    if tipo not in TABLAS:
        return error("Tipo de indicador no válido.", 404)
    usuario = usuario_actual()
    datos_in = request.get_json(silent=True) or {}
    mes, territorio = _mes(datos_in.get("mes")), _territorio(datos_in.get("territorio"))
    if not usuario:
        return error("Sesión no válida. Ingrese de nuevo.", 401)
    if tipo == "componentes" and usuario.rol not in GESTORES:
        return error("Solo la coordinación diligencia los indicadores de componentes.", 403)
    if tipo == "cobertura" and usuario.rol == "territorio" and usuario.nombre.upper() != territorio:
        return error("Solo puede guardar los indicadores de su territorio.", 403)
    if tipo == "cobertura" and usuario.rol not in GESTORES + ("territorio",):
        return error("No tiene permisos para esta acción.", 403)
    if not mes or (tipo == "cobertura" and not territorio):
        return error("Indique el mes" + (" y el territorio." if tipo == "cobertura" else "."))
    por_id = {i["id"]: i for i in CATALOGOS[tipo]}
    filas = []
    recibidos = {}
    for f in datos_in.get("indicadores", []):
        try:
            recibidos[int(f.get("id", 0))] = f
        except (TypeError, ValueError):
            continue
    faltan = [str(i) for i in por_id if i not in recibidos]
    if faltan:
        return error("Diligencie todos los indicadores (use 0 si no aplica). Faltan: " + ", ".join(faltan) + ".")
    try:
        for ind_id, ind in por_id.items():
            f = recibidos[ind_id]
            num, den, porc = _calcular(ind, f)
            filas.append({"id_indicador": ind_id, "numerador": num, "denominador": den, "porcentaje": porc,
                          "observaciones": str(f.get("obs") or "").strip()[:500]})
    except (ValueError, TypeError) as exc:
        return error(str(exc))
    tabla = TABLAS[tipo]
    clave = {"mes": mes, **({"territorio": territorio} if tipo == "cobertura" else {})}
    where = " AND ".join(f"{k} = :{k}" for k in clave)
    cols = list(clave) + ["id_indicador", "numerador", "denominador", "porcentaje", "observaciones"]
    with engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {tabla} WHERE {where}"), clave)
        for f in filas:
            conn.execute(text(f"INSERT INTO {tabla} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"),
                         {**clave, **f})
    return ok(f"Se guardaron {len(filas)} indicadores.", guardados=len(filas))


@indicadores_bp.get("/api/indicadores_cobertura/avance")
@roles_requeridos(*GESTORES)
def avance(usuario):
    """Cuántos indicadores lleva cada territorio en el mes (tablero de la coordinación)."""
    mes = _mes(request.args.get("mes"))
    with engine.connect() as conn:
        filas = dict(conn.execute(text("SELECT territorio, COUNT(numerador) FROM indicadores_cobertura "
                                       "WHERE mes = :m GROUP BY territorio"), {"m": mes}).fetchall())
        bloqueados = {r[0] for r in conn.execute(text("SELECT territorio FROM territorios_cobertura WHERE bloqueado"))}
    total = len(CATALOGOS["cobertura"])
    return ok(data=[{"territorio": t, "diligenciados": filas.get(t, 0), "total": total, "bloqueado": t in bloqueados}
                    for t in TERRITORIOS])


@indicadores_bp.get("/api/indicadores/reporte.xlsx")
@roles_requeridos(*GESTORES)
def reporte(usuario):
    mes = _mes(request.args.get("mes")) or date.today().strftime("%Y-%m")
    with engine.connect() as conn:
        contenido = excel_indicadores(conn, mes)
    return Response(contenido, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=Indicadores_APS_{mes}.xlsx"})
