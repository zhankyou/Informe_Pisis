// Cliente de la API v1 de pagos (usa el cliente común de static/js/comun/api.js).
import { descargar, formData, pedir } from '../comun/api.js';

export { ErrorApi, sesion } from '../comun/api.js';

const BASE = '/api/v1/pagos';

export const api = {
  contratos: (params) => pedir(`${BASE}/contratos`, { params }),
  contrato: (documento, contrato) => pedir(`${BASE}/contrato`, { params: { documento, contrato } }),
  crearCuenta: (datos) => pedir(`${BASE}/cuentas`, { metodo: 'POST', json: datos }),
  editarCuenta: (id, datos) => pedir(`${BASE}/cuentas/${id}`, { metodo: 'PUT', json: datos }),
  editarContrato: (datos) => pedir(`${BASE}/contrato`, { metodo: 'PUT', json: datos }),
  eliminarCuenta: (id) => pedir(`${BASE}/cuentas/${id}`, { metodo: 'DELETE' }),
  restaurarCuenta: (id) => pedir(`${BASE}/cuentas/${id}/restaurar`, { metodo: 'POST' }),
  papelera: () => pedir(`${BASE}/papelera`),
  revisarCargue: (archivo) => pedir(`${BASE}/cargue/previsualizar`, { metodo: 'POST', formulario: formData(archivo) }),
  confirmarCargue: (archivo) => pedir(`${BASE}/cargue/confirmar`, { metodo: 'POST', formulario: formData(archivo) }),
  descargar: (ruta, params, nombre) => descargar(BASE + ruta, params, nombre),
};
