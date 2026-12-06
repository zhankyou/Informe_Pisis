# -*- coding: utf-8 -*-
"""Herramientas del cronograma: importar desde Excel, copiar un mes, despliegue EBS y Anexo 2.

Importar y copiar nunca duplican: si ya existe la misma actividad para el mismo
equipo y fecha, se omite. La revisión del Excel simula el cargue y lo deshace.
"""
import io
import re
from datetime import date

import pandas as pd
from flask import Blueprint, Response, request
from sqlalchemy import text

from modulos.cronograma import anexo2
from modulos.nucleo import parametros
from modulos.nucleo.db import engine
from modulos.nucleo.respuestas import error, ok
from modulos.nucleo.seguridad import GESTORES, roles_requeridos
from modulos.nucleo.texto import normalizar_cadena, p_dat

herramientas_bp = Blueprint("cronograma_herramientas", __name__, url_prefix="/api/cronograma")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
COLUMNAS = ["fecha", "equipo", "territorio", "actividad", "hora_inicio", "hora_fin"]


def _descarga(contenido, nombre):
    return Response(contenido, mimetype=XLSX, headers={"Content-Disposition": f"attachment; filename={nombre}"})


def _hora(valor, defecto):
    texto = str(valor or "").strip()
    m = re.match(r"^(\d{1,2}):(\d{2})", texto)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else defecto


def _equipo_territorio(fila) -> str:
    directo = str(fila.get("equipo_territorio") or "").strip().upper()
    if directo:
        return directo
    eq = re.sub(r"\D", "", str(fila.get("equipo") or "").split(".")[0])
    te = re.sub(r"\D", "", str(fila.get("territorio") or "").split(".")[0])
    return f"EQUIPO {int(eq)} / TERRITORIO {int(te)}" if eq and te else ""


def _existe(conn, fila) -> bool:
    return conn.execute(text("SELECT 1 FROM cro_programacion WHERE territorio = :t AND fecha = :f "
                             "AND UPPER(actividad_desc) = UPPER(:a) LIMIT 1"), fila).first() is not None


def _insertar(conn, fila):
    conn.execute(text("INSERT INTO cro_programacion (actividad_desc, territorio, fecha, hora_inicio, hora_fin) "
                      "VALUES (:a, :t, :f, :hi, :hf)"), fila)


@herramientas_bp.get("/plantilla.xlsx")
@roles_requeridos(*GESTORES)
def plantilla(usuario):
    salida = io.BytesIO()
    ejemplo = pd.DataFrame([["2026-07-06", 1, 54, "VISITAS DOMICILIARIAS", "07:00", "16:00"]], columns=COLUMNAS)
    with pd.ExcelWriter(salida, engine="openpyxl") as w:
        ejemplo.to_excel(w, index=False, sheet_name="Programacion")
        pd.DataFrame({"Indicaciones": [
            "Una fila por día y actividad. fecha: AAAA-MM-DD o DD/MM/AAAA.",
            "equipo y territorio: números (ej. 1 y 54 → EQUIPO 1 / TERRITORIO 54).",
            "hora_inicio y hora_fin: HH:MM (24 horas).",
            "Al cargar, primero se revisa: lo que ya exista (mismo equipo, fecha y actividad) se omite."]}
        ).to_excel(w, index=False, sheet_name="Instrucciones")
    return _descarga(salida.getvalue(), "Plantilla_Cronograma_Mensual.xlsx")


def _procesar(archivo, confirmar: bool, usuario: str) -> dict:
    nombre = (archivo.filename or "").lower()
    if not nombre.endswith((".xlsx", ".xls", ".csv")):
        raise ValueError("Use la plantilla Excel (.xlsx) o un CSV.")
    contenido = archivo.read()
    df = (pd.read_csv(io.BytesIO(contenido), sep=None, engine="python", dtype=str) if nombre.endswith(".csv")
          else pd.read_excel(io.BytesIO(contenido), dtype=str))
    df.columns = [normalizar_cadena(c).replace(" ", "_") for c in df.columns]
    filas, conteo = [], {"nuevas": 0, "duplicadas": 0, "errores": 0}
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            for n, crudo in enumerate(df.fillna("").to_dict("records"), start=2):
                fila = {"t": _equipo_territorio(crudo), "f": p_dat(crudo.get("fecha")),
                        "a": str(crudo.get("actividad") or "").strip().upper()[:300],
                        "hi": _hora(crudo.get("hora_inicio"), "07:00"), "hf": _hora(crudo.get("hora_fin"), "16:00")}
                item = {"fila": n, "equipo": fila["t"], "fecha": fila["f"], "actividad": fila["a"]}
                if not (fila["t"] and fila["f"] and fila["a"]):
                    item.update(estado="error", mensaje="Faltan fecha, equipo/territorio o actividad.")
                elif _existe(conn, fila):
                    item.update(estado="duplicada", mensaje="Ya existe. Se omite.")
                else:
                    _insertar(conn, fila)
                    item.update(estado="nueva", mensaje="Se cargará.")
                conteo[{"nueva": "nuevas", "duplicada": "duplicadas", "error": "errores"}[item["estado"]]] += 1
                filas.append(item)
            tx.commit() if confirmar else tx.rollback()
        except Exception:
            tx.rollback()
            raise
    return {"resumen": conteo, "filas": filas[:500]}


@herramientas_bp.post("/importar/<accion>")
@roles_requeridos(*GESTORES)
def importar(accion, usuario):
    archivo = request.files.get("archivo")
    if accion not in ("previsualizar", "confirmar") or not archivo:
        return error("Seleccione un archivo.")
    try:
        resultado = _procesar(archivo, accion == "confirmar", usuario.nombre)
    except ValueError as exc:
        return error(str(exc))
    msg = ("Revisión lista: todavía no se ha guardado nada." if accion == "previsualizar"
           else f"Importación terminada: {resultado['resumen']['nuevas']} actividades nuevas.")
    return ok(msg, **resultado)


@herramientas_bp.post("/copiar_mes")
@roles_requeridos(*GESTORES)
def copiar_mes(usuario):
    datos = request.get_json(silent=True) or {}
    origen, destino = str(datos.get("origen", ""))[:7], str(datos.get("destino", ""))[:7]
    if not all(re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", m) for m in (origen, destino)) or origen == destino:
        return error("Indique dos meses distintos (AAAA-MM).")
    anio, mes = map(int, destino.split("-"))
    copiadas = omitidas = 0
    with engine.begin() as conn:
        for r in conn.execute(text("SELECT territorio, fecha, actividad_desc, hora_inicio, hora_fin FROM "
                                   "cro_programacion WHERE TO_CHAR(fecha, 'YYYY-MM') = :m"), {"m": origen}).all():
            try:
                nueva = date(anio, mes, r.fecha.day)
            except ValueError:            # 31 → mes de 30 días
                omitidas += 1
                continue
            fila = {"t": r.territorio, "f": nueva, "a": r.actividad_desc, "hi": str(r.hora_inicio or "07:00")[:5],
                    "hf": str(r.hora_fin or "16:00")[:5]}
            if _existe(conn, fila):
                omitidas += 1
            else:
                _insertar(conn, fila)
                copiadas += 1
    return ok(f"Se copiaron {copiadas} actividades a {destino}; {omitidas} ya existían o no aplican.",
              copiadas=copiadas, omitidas=omitidas)


# --- Despliegue EBS (fases del Anexo 2) ---------------------------------------------------
@herramientas_bp.get("/despliegue")
@roles_requeridos(*GESTORES)
def listar_despliegue(usuario):
    with engine.begin() as conn:
        anexo2.asegurar_esquema(conn)
        filas = conn.execute(text("SELECT id, equipo, fase, fecha_inicio, fecha_fin, observaciones FROM "
                                  "cro_despliegue ORDER BY equipo, fecha_inicio")).mappings().all()
        lista = anexo2.equipos(conn)
    return ok(data=[{**dict(f), "fecha_inicio": str(f["fecha_inicio"]), "fecha_fin": str(f["fecha_fin"])}
                    for f in filas], equipos=lista, fases={k: v[0] for k, v in anexo2.FASES.items()})


@herramientas_bp.post("/despliegue")
@roles_requeridos(*GESTORES)
def guardar_despliegue(usuario):
    d = request.get_json(silent=True) or {}
    equipo = str(d.get("equipo", "")).strip().upper()[:120]
    fase, ini, fin = str(d.get("fase", "")).upper(), p_dat(d.get("fecha_inicio")), p_dat(d.get("fecha_fin"))
    if not equipo or fase not in anexo2.FASES or not ini or not fin or fin < ini:
        return error("Indique equipo, fase y un rango de fechas válido (fin ≥ inicio).")
    equipos = [e.strip().upper() for e in d.get("equipos", []) if str(e).strip()] or [equipo]
    with engine.begin() as conn:
        anexo2.asegurar_esquema(conn)
        for e in equipos:
            conn.execute(text("INSERT INTO cro_despliegue (equipo, fase, fecha_inicio, fecha_fin, observaciones, "
                              "creado_por) VALUES (:e, :f, :i, :x, :o, :u)"),
                         {"e": e[:120], "f": fase, "i": ini, "x": fin, "o": str(d.get("observaciones", ""))[:300],
                          "u": usuario.nombre})
    return ok(f"Fase registrada para {len(equipos)} equipo(s).", 201)


@herramientas_bp.delete("/despliegue/<int:did>")
@roles_requeridos(*GESTORES)
def borrar_despliegue(did, usuario):
    with engine.begin() as conn:
        n = conn.execute(text("DELETE FROM cro_despliegue WHERE id = :id"), {"id": did}).rowcount
    return ok("Fase eliminada.") if n else error("No existe.", 404)


@herramientas_bp.get("/anexo2.xlsx")
@roles_requeridos(*GESTORES)
def exportar_anexo2(usuario):
    anio = int(request.args.get("anio") or date.today().year)
    params = {**parametros.obtener(), "resolucion": request.args.get("resolucion", "")[:150]}
    with engine.begin() as conn:
        anexo2.asegurar_esquema(conn)
        contenido = anexo2.generar(conn, anio, params)
    return _descarga(contenido, f"Anexo2_Cronograma_Despliegue_EBS_{anio}.xlsx")
