# API de seguimiento de pagos

Todas las respuestas son JSON con la forma `{"status": "success" | "error", "message": "...", ...}`.

**Identidad del contrato:** `numero_documento` + `contrato`. Una persona puede tener varios
contratos. Una cuenta (pago) es única por documento + contrato + número de cuenta.
El documento se compara sin puntos ni espacios y el contrato sin espacios ni mayúsculas/minúsculas
(`1.000.000.001` = `1000000001`; `270 - 2026` = `270-2026`).

## 1. API interna `/api/v1/pagos` (sesión JWT)

Cabecera: `Authorization: Bearer <token>` (lo entrega `POST /api/auth/login`).
Roles: administrador y coordinador leen y registran; solo el administrador elimina, restaura y hace cargues.

| Método | Ruta | Uso |
|---|---|---|
| GET | `/contratos?q=&documento=&contrato=&estado=todos\|activo\|cerrado&pagina=1&tamano=10\|todos` | Contratos con resumen e historial, `totales` del filtro y paginación |
| GET | `/contrato?documento=&contrato=` | Un contrato (`existe: false` si no está) |
| POST | `/cuentas` | Registra una cuenta. Si el contrato existe, sus datos se toman de la base |
| PUT | `/cuentas/<id>` | Edita los datos de una cuenta |
| PUT | `/contrato` | Edita los datos del contrato en todas sus cuentas. Cuerpo: datos nuevos + `original: {numero_documento, contrato}` |
| DELETE | `/cuentas/<id>` | Envía la cuenta a la papelera (no se borra) |
| POST | `/cuentas/<id>/restaurar` | Restaura (se rechaza si duplicaría) |
| GET | `/papelera` | Cuentas en la papelera |
| GET | `/informe.xlsx?` (mismos filtros) | Informe Excel |
| GET | `/plantilla.xlsx` | Plantilla del cargue |
| POST | `/cargue/previsualizar` (form-data `archivo`) | Revisión: simula y revierte, no guarda |
| POST | `/cargue/confirmar` (form-data `archivo`) | Guarda solo las cuentas nuevas |

### Resumen de cada contrato (`resumen`)

| Campo | Cálculo |
|---|---|
| `valor_inicial` | Valor del contrato |
| `valor_mensual_promedio` | valor inicial ÷ meses pactados (meses + días/30) |
| `duracion_texto` | plazo pactado en palabras: «4 meses y 15 días» (`duracion_pactada` conserva el formato `4,15`) |
| `meses_adicion`, `dias_adicion`, `adicion_texto` | adición vigente (la mayor registrada en sus cuentas) |
| `valor_adiciones` | promedio × (meses de adición + días de adición/30) |
| `monto_total_contrato` | valor inicial + adiciones |
| `monto_total_pagado` | Σ pago real |
| `monto_no_cobrado` | Σ (pago esperado − pago real) |
| `saldo_sin_ejecutar` | monto total − pagado |
| `pendiente_por_facturar` | monto total − Σ pago esperado |
| `cuentas_proyectadas` | meses entre inicio y terminación vigente (+1 si sobran días) |
| `cerrado` | todas las cuentas registradas o pagado ≥ monto total |

Cada cuenta del historial trae además `no_cobrado`, `pagado_acumulado`, `saldo_contrato` y `porcentaje_acumulado`.

## 2. API de integración `/api/v1/integracion` (otras páginas)

Solo lectura. Cabecera `X-API-Key: <llave>`. Límite: 60 consultas por minuto por llave.

Configuración en `.env`:

```
INTEGRACION_API_KEYS=pagina_talento_humano:<llave de 24+ caracteres>
CORS_ORIGENES=https://otra-pagina.ejemplo.gov.co
```

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/salud` | Estado del servicio (sin llave) |
| GET | `/pagos/contratos?documento=&contrato=&estado=&historial=1` | Contratos que coinciden (máx. 200) y `totales` |
| GET | `/pagos/contrato?documento=&contrato=` | Un contrato con `resumen` e `historial` |

Ejemplo:

```
curl -H "X-API-Key: <llave>" "https://<servidor>/api/v1/integracion/pagos/contrato?documento=1000000001&contrato=270-2026"
```
