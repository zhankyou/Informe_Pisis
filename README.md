# INFORME APS · Sistema de información y anexos PISIS

Aplicación web (Flask + PostgreSQL) de la E.S.E. para el programa de **Atención Primaria en Salud (APS)** y los
**Equipos Básicos de Salud (EBS)**: registro y validación de la ejecución de recursos (**SER124DREC**),
indicadores, cronograma, seguimiento de pagos y los formatos que pide el Ministerio de Salud.

## Páginas

| Página | Quién la usa | Qué hace |
|---|---|---|
| `/` Inicio | Todos (público) | Cifras y gráficos generales. Solo totales: sin datos de personas ni montos. |
| `/financiero` | Administrador / coordinador | SER124DREC: registro individual, cargue masivo (Excel de la herramienta del Ministerio o TXT), validación y descarga TXT/Excel. |
| `/consultas` | Administrador / coordinador | Consultar por tipo de registro, corregir lo que PISIS rechazaría, papelera, Excel de validación e Item 13. |
| `/indicadores_cobertura` | Territorios (con su código) y coordinación | Indicadores del mes por territorio, porcentaje automático, avance de los 64 territorios. |
| `/indicadores_componentes` | Coordinación | Indicadores municipales del mes. |
| `/cronograma` | Todos (ver) · coordinación (editar) | Programación mensual, vacunación diaria, importación desde Excel, copiar mes, Anexo 2 y PDF. |
| `/ponderacion` | Administrador / coordinador | Matriz de ponderación por perfil, PDF y reportes Excel. |
| `/seguimiento_pagos` | Administrador / coordinador | Contratos (documento + contrato), cuentas, informe Excel, cargue y papelera. |
| `/reportes` | Administrador / coordinador | Todos los formatos en un solo lugar y paquete ZIP. |
| `/formulario_acceso`, `/consulta_acceso`, `/informe` | Según rol | Solicitudes de acceso PISIS e informe de entidades. |

## Formatos del Ministerio que genera

- **SER124DREC** (Anexo Técnico PISIS CVSF05 v02): TXT con el nombre oficial de 48 caracteres, registro de
  control y registros 2 a 7; Excel con las mismas hojas de la herramienta de apoyo y una hoja de hallazgos.
- **Item 13 · Ejecución financiera V3** (relación de contratación).
- **Anexo 3 · Ejecución financiera - técnica PISIS V2** (4 hojas).
- **Anexo 2 · Cronograma mensual de despliegue territorial EBS**.

Las plantillas oficiales (sin datos) están en `modulos/reportes/plantillas/`.

## Estructura

Árbol raíz → ramas → hojas; ningún archivo de código supera 700 líneas. El mapa completo está en
[`estructura.txt`](estructura.txt) y la API de pagos en [`docs/API_PAGOS.md`](docs/API_PAGOS.md).

```
app.py                 crea la app y registra las ramas
modulos/nucleo/        configuración, base de datos, seguridad (JWT), guardia de la API, vistas
modulos/<rama>/        accesos, resolucion_2026, cronograma, indicadores, informes, ponderacion,
                       pagos, reportes, tablero  (cada una con registrar(app))
paginas/               HTML de cada vista
static/                css/ (app.css común) y js/ (comun/, ser/, pagos/ y scripts de cada vista)
scripts/               utilidades manuales (no las importa la app)
```

## Seguridad

- Toda ruta `/api/*` exige sesión (JWT) salvo una lista blanca explícita (`modulos/nucleo/guardia.py`).
- Roles: administrador (todo), coordinador (consulta y registro), territorio (solo sus indicadores).
- Eliminar nunca borra: los registros van a una papelera y se pueden restaurar.
- Cargues masivos: primero se revisan (simulación que se deshace) y al confirmar solo entran registros nuevos.
- Sin claves en el código: todo se lee de variables de entorno.

## Variables de entorno

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Firma de las sesiones. **Obligatoria en producción.** |
| `AMBIENTE` | `produccion` para usar la base en la nube (en Render se detecta solo). |
| `DATABASE_URL` o `DB_*_AIVEN` | Conexión de producción. |
| `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` | Conexión local. |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN` | Correos de aval/denegación. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Avisos de nuevas solicitudes. |
| `CORS_ORIGENES`, `INTEGRACION_API_KEYS` | API de integración con otras páginas (opcional). |
| `JWT_HORAS`, `MAX_CARGA_MB`, `PORT_INFORMES` | Opcionales. |

## Ejecución local

```bash
pip install -r requirements.txt
python app.py            # http://localhost:5050
```

En producción: `gunicorn app:app`. Al iniciar, la app agrega (sin borrar nada) las columnas e índices que
necesita: periodo de reporte y papelera en `ser_*`, clave única de pagos y tabla de parámetros de la entidad.
