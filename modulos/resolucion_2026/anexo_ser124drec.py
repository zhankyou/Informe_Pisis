# -*- coding: utf-8 -*-
"""Anexo Técnico PISIS SER124DREC (Ministerio de Salud, CVSF05 v02) como datos.

Una sola definición alimenta: formularios, plantillas Excel, validación, cargue
masivo y generación del archivo plano TXT. Si el Ministerio cambia el anexo,
solo se edita este archivo.

Tipos de dato del anexo: A alfanumérico · N numérico · D decimal · F fecha · T texto.
"""
from dataclasses import dataclass, field

INDICADORES = {"I": "Insertar", "A": "Actualizar", "E": "Anular", "NA": "No aplica"}
ACTO_INCORPORACION = {"1": "Ordenanza", "2": "Acuerdo", "3": "Decreto", "4": "Resolución", "5": "Acta"}
ACTO_EJECUCION = {"1": "Contrato", "2": "Convenio", "3": "Nómina", "4": "Resolución", "5": "Oficio",
                  "6": "Acta", "7": "Factura"}
TIPO_ACTA = {"1": "Acta parcial de ejecución técnica y financiera", "2": "Acta final de ejecución técnica y financiera",
             "3": "Acta de liquidación técnica y financiera"}
ID_CONTRATISTA = {"CC": "Cédula de ciudadanía", "NI": "NIT", "DE": "Documento extranjero", "CE": "Cédula de extranjería",
                  "PE": "Permiso especial de permanencia", "PT": "Estatuto de protección temporal"}
ID_SUPERVISOR = {k: v for k, v in ID_CONTRATISTA.items() if k != "NI"}
ENTIDAD_REINTEGRO = {"1": "Dirección General del Crédito Público y Tesoro Nacional", "2": "ADRES"}
PORTAFOLIO = {"403": "Dirección del Tesoro Nacional MinHacienda", "496": "ADRES"}
TIPO_ID_ENTIDAD = {"DE": "Departamento", "DI": "Distrito", "MU": "Municipio", "NI": "NIT (otras beneficiarias)"}
FECHA_NO_APLICA = "1900-01-01"


@dataclass(frozen=True)
class Campo:
    columna: str          # columna en la base de datos
    etiqueta: str         # texto para pantallas y Excel
    largo: int            # longitud máxima del anexo
    tipo: str             # A, N, D, F, T
    requerido: bool = False   # obligatorio siempre (SI en el anexo)
    opciones: dict = field(default_factory=dict)
    ayuda: str = ""
    minimo: float = None
    maximo: float = None
    fecha_no_aplica: bool = False   # admite 1900-01-01 cuando no aplica


@dataclass(frozen=True)
class TipoRegistro:
    numero: str
    tabla: str
    clave: str            # nombre corto usado en URLs y Excel
    titulo: str
    hoja: str             # nombre de hoja en la herramienta del Ministerio
    indicador: str        # columna del código de indicador (I/A/E/NA)
    campos: tuple         # en el orden del archivo plano (campo 2 en adelante)
    unicos: tuple         # columnas que identifican el registro (no se repiten)


def _base(indicador, etiqueta_ind):
    return (
        Campo("id_recurso", "ID Recurso", 12, "A", True, ayuda="Tabla SERIDRecurso de SISPRO. Ej: ID2202623619"),
        Campo("nit_entidad", "NIT de la entidad que reporta", 9, "N", True, ayuda="Sin dígito de verificación."),
        Campo(indicador, etiqueta_ind, 2, "A", True, INDICADORES,
              "I nuevo · A corrige un reporte previo · E anula · NA ya reportado (campos vacíos)."),
    )


_REINTEGRO = (
    Campo("cod_tipo_acto", "Código del tipo de acto administrativo", 1, "N", opciones=ACTO_INCORPORACION),
    Campo("num_acto", "Número de acto administrativo", 20, "A"),
    Campo("fecha_acto", "Fecha del acto administrativo", 10, "F"),
    Campo("cod_entidad_reintegro", "Código de la entidad a la que se reintegra", 1, "N", opciones=ENTIDAD_REINTEGRO),
    Campo("nit_banco", "NIT del banco", 9, "N", ayuda="Sin dígito de verificación (tabla SERIDBancos)."),
    Campo("num_cuenta", "Número de cuenta bancaria", 12, "N"),
    Campo("valor_reintegrado", "Valor reintegrado", 17, "D", minimo=0.01,
          ayuda="Una fila por consignación. Punto decimal, sin separador de miles."),
    Campo("fecha_consignacion", "Fecha de la consignación", 10, "F"),
    Campo("portafolio", "Portafolio", 3, "N", opciones=PORTAFOLIO),
)

TIPOS = {
    "2": TipoRegistro("2", "ser_incorporacion", "incorporacion", "Incorporación de recursos", "Incorporacion",
                      "ind_incorporacion", _base("ind_incorporacion", "Código del indicador de incorporación") + (
                          Campo("cod_tipo_acto", "Código del tipo de acto de incorporación", 1, "N",
                                opciones=ACTO_INCORPORACION),
                          Campo("num_acto", "Número del acto de incorporación", 20, "A", ayuda="Ej: ORD-123256"),
                          Campo("fecha_incorporacion", "Fecha de incorporación", 10, "F"),
                          Campo("valor_incorporado", "Valor incorporado", 17, "D", minimo=0.01),
                      ), ("id_recurso", "nit_entidad", "cod_tipo_acto", "num_acto", "fecha_incorporacion")),
    "3": TipoRegistro("3", "ser_contratos", "contratos", "Contratos y actos administrativos", "Contratos",
                      "ind_actualizacion", _base("ind_actualizacion", "Indicador de actualización") + (
                          Campo("cod_tipo_contrato", "Código del tipo de contrato o acto", 1, "N",
                                opciones=ACTO_EJECUCION),
                          Campo("num_contrato", "Número de contrato o acto", 20, "A",
                                ayuda="Ej: CPS-000123. Subcontratistas: CPS-000123-1, -2…"),
                          Campo("fecha_contrato", "Fecha del contrato", 10, "F", fecha_no_aplica=True),
                          Campo("fecha_terminacion", "Fecha de terminación", 10, "F", fecha_no_aplica=True,
                                ayuda="Debe ser posterior a la fecha del contrato."),
                          Campo("objeto", "Objeto", 500, "T"),
                          Campo("valor_contrato", "Valor del contrato o acto", 17, "D", minimo=0.01),
                          Campo("tipo_id_contratista", "Tipo de identificación del contratista", 2, "A",
                                opciones=ID_CONTRATISTA),
                          Campo("num_id_contratista", "Número de identificación del contratista", 17, "A"),
                          Campo("nombre_contratista", "Nombre o razón social del contratista", 100, "T"),
                          Campo("tipo_id_supervisor", "Tipo de identificación del supervisor", 2, "A",
                                opciones=ID_SUPERVISOR),
                          Campo("num_id_supervisor", "Número de identificación del supervisor", 17, "A"),
                          Campo("nombre_supervisor", "Nombre del supervisor o interventor", 100, "T"),
                      ), ("id_recurso", "nit_entidad", "cod_tipo_contrato", "num_contrato")),
    "4": TipoRegistro("4", "ser_polizas", "polizas", "Pólizas", "Polizas",
                      "ind_poliza", _base("ind_poliza", "Código del indicador de pólizas") + (
                          Campo("cod_tipo_contrato", "Código del tipo de contrato o acto", 1, "N",
                                opciones=ACTO_EJECUCION),
                          Campo("num_contrato", "Número de contrato o acto", 20, "A"),
                          Campo("num_poliza", "Número de póliza", 20, "A"),
                          Campo("fecha_poliza", "Fecha de la póliza", 10, "F"),
                      ), ("id_recurso", "nit_entidad", "cod_tipo_contrato", "num_contrato", "num_poliza")),
    "5": TipoRegistro("5", "ser_seguimiento", "seguimiento", "Seguimiento técnico y financiero", "Seguimiento",
                      "ind_seguimiento", _base("ind_seguimiento", "Código del indicador de seguimiento") + (
                          Campo("cod_tipo_contrato", "Código del tipo de contrato o acto", 1, "N",
                                opciones=ACTO_EJECUCION),
                          Campo("num_contrato", "Número de contrato o acto", 20, "A"),
                          Campo("cod_tipo_acta", "Código del tipo de acta", 1, "N", opciones=TIPO_ACTA),
                          Campo("num_acta", "Número del acta", 20, "A"),
                          Campo("fecha_acta", "Fecha del acta", 10, "F", fecha_no_aplica=True),
                          Campo("valor_ejecutado", "Valor obligado en el periodo", 17, "D", minimo=0.01,
                                ayuda="Del periodo, no acumulado."),
                          Campo("valor_pagado", "Valor pagado en el periodo", 17, "D", minimo=0.01,
                                ayuda="Del periodo, no acumulado."),
                          Campo("porcentaje_ejecucion", "Porcentaje de ejecución técnica (acumulado)", 5, "D",
                                minimo=0, maximo=100, ayuda="Sin el símbolo %. Entre 0 y 100."),
                          Campo("conclusiones", "Conclusiones del acta", 500, "T"),
                      ), ("id_recurso", "nit_entidad", "cod_tipo_contrato", "num_contrato", "cod_tipo_acta",
                          "num_acta", "fecha_acta")),
    "6": TipoRegistro("6", "ser_reintegro_no_ejecutado", "reintegro_no_ejecutado",
                      "Reintegro de recursos no ejecutados", "ReintegroRecNoEjecutados",
                      "ind_reintegro", _base("ind_reintegro", "Código del indicador de reintegro") + _REINTEGRO,
                      ("id_recurso", "nit_entidad", "cod_tipo_acto", "num_acto", "fecha_acto")),
    "7": TipoRegistro("7", "ser_reintegro_rendimientos", "reintegro_rendimientos",
                      "Reintegro de rendimientos financieros", "ReintegroRendimientos",
                      "ind_reintegro", _base("ind_reintegro", "Código del indicador de reintegro") + _REINTEGRO,
                      ("id_recurso", "nit_entidad", "cod_tipo_acto", "num_acto", "fecha_acto")),
}
POR_CLAVE = {t.clave: t for t in TIPOS.values()}
POR_TABLA = {t.tabla: t for t in TIPOS.values()}

# Columnas propias de la app (no van al TXT): trazabilidad y datos para Item 13 / Anexo 3.
EXTRAS = {
    "ser_contratos": ("perfil", "concepto_gasto", "link_secop"),
}
CONCEPTOS_GASTO = ("TALENTO HUMANO", "DISPOSITIVOS MEDICOS", "TRANSPORTE", "COSTOS INDIRECTOS")


def tipo(identificador: str):
    """Acepta '3', 'contratos', 'ser_contratos'."""
    ident = str(identificador or "").strip().lower()
    return TIPOS.get(ident) or POR_CLAVE.get(ident) or POR_TABLA.get(ident) or POR_CLAVE.get(ident.replace("ser_", ""))


def como_json() -> dict:
    """Especificación para el navegador (formularios dinámicos)."""
    return {n: {"numero": t.numero, "clave": t.clave, "titulo": t.titulo, "indicador": t.indicador,
                "unicos": list(t.unicos), "extras": list(EXTRAS.get(t.tabla, ())),
                "campos": [{"columna": c.columna, "etiqueta": c.etiqueta, "largo": c.largo, "tipo": c.tipo,
                            "requerido": c.requerido, "opciones": c.opciones, "ayuda": c.ayuda,
                            "minimo": c.minimo, "maximo": c.maximo} for c in t.campos]}
            for n, t in TIPOS.items()} | {"_tipo_id_entidad": TIPO_ID_ENTIDAD, "_conceptos": list(CONCEPTOS_GASTO)}
