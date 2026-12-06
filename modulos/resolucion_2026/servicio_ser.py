# -*- coding: utf-8 -*-
"""Casos de uso SER124DREC: registro individual, edición, papelera y cargue masivo."""
import re
from datetime import date

from modulos.nucleo.db import engine
from modulos.nucleo.texto import texto_corto
from modulos.resolucion_2026 import repositorio_ser as repo
from modulos.resolucion_2026.anexo_ser124drec import CONCEPTOS_GASTO, EXTRAS, TIPOS, tipo as buscar_tipo
from modulos.resolucion_2026.validacion_ser import clave_unica, normalizar_fila


class ErrorSer(Exception):
    def __init__(self, mensaje, status=400, errores=None):
        super().__init__(mensaje)
        self.status, self.errores = status, errores or []


def tipo_o_error(identificador):
    t = buscar_tipo(identificador)
    if not t:
        raise ErrorSer("Tipo de registro no reconocido.", 404)
    return t


def periodo_valido(valor) -> str:
    texto = str(valor or "").strip()[:7]
    return texto if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])", texto) else date.today().strftime("%Y-%m")


def _extras(tipo, datos) -> dict:
    extra = {}
    for col in EXTRAS.get(tipo.tabla, ()):
        if col not in datos:
            continue
        valor = texto_corto(datos.get(col), 1000 if col == "link_secop" else 100, mayus=col != "link_secop")
        if col == "concepto_gasto" and valor and valor not in CONCEPTOS_GASTO:
            raise ErrorSer(f"Concepto de gasto no válido. Opciones: {', '.join(CONCEPTOS_GASTO)}.")
        if col == "link_secop" and valor and not re.match(r"^https?://", valor, re.I):
            raise ErrorSer("El link SECOP debe empezar por http:// o https://")
        extra[col] = valor or None
    return extra


def _validar(conn, tipo, datos, excluir_id=None):
    fila, errores, avisos = normalizar_fila(tipo, datos)
    if errores:
        raise ErrorSer("El registro no cumple el anexo técnico.", 422, errores)
    if repo.estado_recurso(conn, fila["id_recurso"]) == "FINALIZADA":
        raise ErrorSer("La resolución de este ID Recurso está FINALIZADA: no admite cambios.", 403)
    if repo.existe(conn, tipo, fila, excluir_id):
        raise ErrorSer("Ya existe un registro con la misma clave del anexo (" + ", ".join(tipo.unicos) +
                       ") y el mismo indicador.", 409)
    fila.update(_extras(tipo, datos))
    return fila, avisos


def registrar(identificador, datos: dict, usuario: str):
    tipo = tipo_o_error(identificador)
    with engine.begin() as conn:
        fila, avisos = _validar(conn, tipo, datos)
        rid = repo.insertar(conn, tipo, fila, usuario, periodo_valido(datos.get("periodo")),
                            repo.resolucion_de(conn, fila["id_recurso"]))
    return rid, avisos


def editar(identificador, rid: int, datos: dict, usuario: str):
    tipo = tipo_o_error(identificador)
    with engine.begin() as conn:
        actual = repo.obtener(conn, tipo, rid)
        if not actual:
            raise ErrorSer("El registro no existe.", 404)
        if repo.estado_recurso(conn, actual["id_recurso"]) == "FINALIZADA":
            raise ErrorSer("La resolución de este ID Recurso está FINALIZADA: no admite cambios.", 403)
        fila, avisos = _validar(conn, tipo, {**actual, **datos}, excluir_id=rid)
        repo.actualizar(conn, tipo, rid, fila, usuario,
                        periodo_valido(datos["periodo"]) if datos.get("periodo") else None)
    return avisos


def eliminar(identificador, rid: int, usuario: str):
    tipo = tipo_o_error(identificador)
    with engine.begin() as conn:
        actual = repo.obtener(conn, tipo, rid)
        if not actual:
            raise ErrorSer("El registro no existe.", 404)
        if repo.estado_recurso(conn, actual["id_recurso"]) == "FINALIZADA":
            raise ErrorSer("La resolución de este ID Recurso está FINALIZADA: no admite cambios.", 403)
        repo.a_papelera(conn, tipo, rid, usuario)


def restaurar(pid: int):
    with engine.begin() as conn:
        res = repo.restaurar(conn, pid)
        if not res:
            raise ErrorSer("El elemento ya no está en la papelera.", 404)
        tipo, datos = res
        if repo.existe(conn, tipo, datos, excluir_id=datos.get("id")):
            raise ErrorSer("No se puede restaurar: ya existe un registro con la misma clave.", 409)


# --- Cargue masivo --------------------------------------------------------------------
def analizar(conn, filas_por_tipo: dict, usuario: str, periodo: str, defectos: dict) -> dict:
    """Valida e inserta (en la transacción de ``conn``) solo filas nuevas y válidas."""
    resultado, conteo, vistas = [], {"nuevas": 0, "duplicadas": 0, "errores": 0}, set()
    estados = {}
    for numero, filas in filas_por_tipo.items():
        tipo = TIPOS[numero]
        for crudo in filas:
            datos = {k: v for k, v in crudo.items() if not k.startswith("_")}
            for col, valor in defectos.items():
                if datos.get(col) in (None, ""):
                    datos[col] = valor
            fila, errores, avisos = normalizar_fila(tipo, datos)
            item = {"tipo": numero, "titulo": tipo.titulo, "origen": crudo.get("_origen", ""),
                    "referencia": fila.get("num_contrato") or fila.get("num_acto") or fila.get("num_poliza") or ""}
            llave = (numero,) + clave_unica(tipo, fila)
            recurso = fila.get("id_recurso")
            if recurso and recurso not in estados:
                estados[recurso] = repo.estado_recurso(conn, recurso)
            if not errores and estados.get(recurso) == "FINALIZADA":
                errores = ["La resolución de este ID Recurso está FINALIZADA."]
            if errores:
                item.update(estado="error", mensaje=" ".join(errores))
            elif llave in vistas or repo.existe(conn, tipo, fila):
                item.update(estado="duplicada", mensaje="Ya existe (misma clave del anexo e indicador). Se omite.")
            else:
                vistas.add(llave)
                repo.insertar(conn, tipo, fila, usuario, periodo, repo.resolucion_de(conn, recurso))
                item.update(estado="nueva", mensaje=" ".join(avisos) or "Se cargará.")
            conteo[{"nueva": "nuevas", "duplicada": "duplicadas", "error": "errores"}[item["estado"]]] += 1
            resultado.append(item)
    return {"resumen": conteo, "filas": resultado}


def cargar(filas_por_tipo: dict, usuario: str, periodo: str, defectos: dict, confirmar: bool) -> dict:
    """Revisión (deshace al final) o confirmación (guarda)."""
    if not any(filas_por_tipo.values()):
        raise ErrorSer("El archivo no tiene registros reconocibles. Use la plantilla o un TXT SER124DREC.")
    with engine.connect() as conn:
        transaccion = conn.begin()
        try:
            resultado = analizar(conn, filas_por_tipo, usuario, periodo, defectos)
            transaccion.commit() if confirmar else transaccion.rollback()
            return resultado
        except Exception:
            transaccion.rollback()
            raise
