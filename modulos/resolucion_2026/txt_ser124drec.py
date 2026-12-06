# -*- coding: utf-8 -*-
"""Archivo plano SER124DREC (capítulos 1 y 2 del anexo técnico).

Nombre: SER124DREC + AAAAMMDD (corte) + tipo id (2) + número id (12, ceros a la
izquierda) + ID recurso (12) + .txt  → 48 caracteres.
Contenido: un registro de control (tipo 1) y los registros de detalle 2 a 7,
separados por '|', ANSI, MAYÚSCULAS, ENTER como fin de registro.
"""
import calendar
from datetime import date

from modulos.nucleo.texto import p_dat
from modulos.resolucion_2026 import repositorio_ser as repo
from modulos.resolucion_2026.anexo_ser124drec import TIPOS
from modulos.resolucion_2026.validacion_ser import normalizar_fila, validar_conjunto

FIN_REGISTRO = "\r\n"


def periodo_corte(fecha_corte: str):
    """Primer y último día del mes de la fecha de corte."""
    d = date.fromisoformat(p_dat(fecha_corte) or date.today().isoformat())
    ultimo = calendar.monthrange(d.year, d.month)[1]
    return d.replace(day=1), d.replace(day=ultimo)


def nombre_archivo(fin: date, tipo_id: str, num_id: str, id_recurso: str) -> str:
    return f"SER124DREC{fin:%Y%m%d}{tipo_id}{str(num_id).zfill(12)}{id_recurso}.txt"


def _formato(campo, valor) -> str:
    if valor is None or valor == "":
        return ""
    if campo.tipo == "D":
        # Máximo 2 decimales con punto y sin ceros sobrantes: 100 cabe en los 5 caracteres del porcentaje.
        return f"{float(valor):.2f}".rstrip("0").rstrip(".")
    return str(valor)


def linea_detalle(tipo, fila: dict, consecutivo: int) -> str:
    return "|".join([tipo.numero, str(consecutivo)] + [_formato(c, fila.get(c.columna)) for c in tipo.campos])


def recolectar(conn, id_recurso: str, periodo: str = "") -> dict:
    """Filas normalizadas por tipo (y sus errores de campo) para un recurso y periodo."""
    datos = {}
    for numero, tipo in TIPOS.items():
        filas = []
        for crudo in repo.listar(conn, tipo, id_recurso=id_recurso, periodo=periodo):
            fila, errores, _ = normalizar_fila(tipo, crudo)
            fila["id"], fila["_errores"] = crudo["id"], errores
            filas.append(fila)
        datos[numero] = filas
    return datos


def generar(conn, id_recurso: str, fecha_corte: str, parametros: dict, solo_periodo=True):
    """Devuelve (nombre, bytes ANSI, resumen con conteos y hallazgos)."""
    inicio, fin = periodo_corte(fecha_corte)
    datos = recolectar(conn, id_recurso, f"{fin:%Y-%m}" if solo_periodo else "")
    tipo_id, num_id = parametros["pisis_tipo_id"], parametros["pisis_num_id"]
    detalle, consecutivo, errores = [], 0, []
    for numero, tipo in TIPOS.items():
        for fila in datos[numero]:
            consecutivo += 1
            detalle.append(linea_detalle(tipo, fila, consecutivo))
            errores += [{"tipo": numero, "fila": fila["id"], "mensaje": m} for m in fila["_errores"]]
    control = f"1|{tipo_id}|{int(num_id)}|{inicio.isoformat()}|{fin.isoformat()}|{len(detalle)}"
    contenido = FIN_REGISTRO.join([control] + detalle)
    hallazgos = errores + validar_conjunto(datos)
    resumen = {
        "nombre": nombre_archivo(fin, tipo_id, num_id, id_recurso),
        "registros": {TIPOS[n].titulo: len(f) for n, f in datos.items()},
        "total_detalle": len(detalle),
        "periodo": f"{inicio.isoformat()} a {fin.isoformat()}",
        "hallazgos": hallazgos,
    }
    return resumen["nombre"], contenido.encode("cp1252", errors="replace"), resumen


def leer_txt(contenido: str) -> dict:
    """Lee un TXT SER124DREC (para el cargue masivo). Devuelve {"2": [dict, ...], ...}."""
    filas = {n: [] for n in TIPOS}
    for numero_linea, linea in enumerate(contenido.splitlines(), start=1):
        partes = linea.strip().split("|")
        if len(partes) < 3 or partes[0] not in TIPOS:
            continue
        tipo = TIPOS[partes[0]]
        valores = partes[2:]
        fila = {c.columna: (valores[i] if i < len(valores) else "") for i, c in enumerate(tipo.campos)}
        fila["_origen"] = f"línea {numero_linea}"
        filas[partes[0]].append(fila)
    return filas
