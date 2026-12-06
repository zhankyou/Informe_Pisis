// API SER124DREC y recursos (compartida por Financiero y Consultas).
import { descargar, formData, pedir } from '../comun/api.js';

const B = '/api/ser124drec';
let cacheSpec = null;

export const apiSer = {
  async especificacion() { cacheSpec = cacheSpec || await pedir(`${B}/especificacion`); return cacheSpec; },
  resumen: (params) => pedir(`${B}/resumen`, { params }),
  registros: (tipo, params) => pedir(`${B}/registros/${tipo}`, { params }),
  crear: (tipo, datos) => pedir(`${B}/registros/${tipo}`, { metodo: 'POST', json: datos }),
  editar: (tipo, id, datos) => pedir(`${B}/registros/${tipo}/${id}`, { metodo: 'PUT', json: datos }),
  eliminar: (tipo, id) => pedir(`${B}/registros/${tipo}/${id}`, { metodo: 'DELETE' }),
  papelera: () => pedir(`${B}/papelera`),
  restaurar: (id) => pedir(`${B}/papelera/${id}/restaurar`, { metodo: 'POST' }),
  validar: (params) => pedir(`${B}/validar`, { params }),
  cargue: (accion, archivo, extra) => pedir(`${B}/cargue/${accion}`, { metodo: 'POST', formulario: formData(archivo, extra) }),
  descargar: (ruta, params, nombre) => descargar(ruta.startsWith('/api') ? ruta : B + ruta, params, nombre),
  recursos: () => pedir('/api/recursos/resumen'),
  crearRecurso: (datos) => pedir('/api/recursos', { metodo: 'POST', json: datos }),
  estadoRecurso: (id_recurso, estado) => pedir('/api/recursos/toggle', { metodo: 'POST', json: { id_recurso, estado } }),
};

/** Último día del mes de un 'AAAA-MM'. */
export function finDeMes(periodo) {
  const [a, m] = periodo.split('-').map(Number);
  return `${periodo}-${String(new Date(a, m, 0).getDate()).padStart(2, '0')}`;
}
