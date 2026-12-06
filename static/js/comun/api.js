// Cliente HTTP común: agrega el token, interpreta errores JSON y descarga archivos.

export const sesion = {
  token: () => sessionStorage.getItem('token') || localStorage.getItem('token') || '',
  rol: () => (sessionStorage.getItem('rol_usuario') || localStorage.getItem('rol_usuario') || '')
    .toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, ''),
  esAdmin() { return this.rol().includes('admin'); },
  puedeGestionar() { return this.esAdmin() || this.rol().includes('coordinador'); },
};

export class ErrorApi extends Error {
  constructor(mensaje, status, datos = {}) { super(mensaje); this.status = status; this.datos = datos; }
}

/** pedir('/api/x', { metodo, json, formulario, params, token }) → JSON o Response (archivos). */
export async function pedir(ruta, { metodo = 'GET', json, formulario, params, token } = {}) {
  const url = new URL(ruta, location.origin);
  Object.entries(params || {}).forEach(([k, v]) => { if (v !== '' && v != null) url.searchParams.set(k, v); });
  const t = token || sesion.token();
  const opciones = { method: metodo, headers: t ? { Authorization: `Bearer ${t}` } : {} };
  if (json !== undefined) { opciones.headers['Content-Type'] = 'application/json'; opciones.body = JSON.stringify(json); }
  if (formulario) opciones.body = formulario;
  let respuesta;
  try { respuesta = await fetch(url, opciones); }
  catch { throw new ErrorApi('No hay conexión con el servidor. Revise su red e intente de nuevo.', 0); }
  const tipo = respuesta.headers.get('Content-Type') || '';
  if (!tipo.includes('application/json')) {
    if (!respuesta.ok) throw new ErrorApi(`Error ${respuesta.status} del servidor.`, respuesta.status);
    return respuesta;
  }
  const datos = await respuesta.json();
  if (!respuesta.ok || datos.status === 'error') {
    throw new ErrorApi(datos.message || datos.msg || 'No se pudo completar la acción.', respuesta.status, datos);
  }
  return datos;
}

/** Descarga un archivo de la API respetando el nombre que envía el servidor. */
export async function descargar(ruta, params, nombrePorDefecto) {
  const respuesta = await pedir(ruta, { params });
  const nombre = (respuesta.headers.get('Content-Disposition') || '').match(/filename=([^;]+)/)?.[1] || nombrePorDefecto;
  const enlace = Object.assign(document.createElement('a'), {
    href: URL.createObjectURL(await respuesta.blob()), download: nombre.trim(),
  });
  document.body.appendChild(enlace); enlace.click(); enlace.remove();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 4000);
}

export function formData(archivo, extra = {}) {
  const f = new FormData();
  f.append('archivo', archivo);
  Object.entries(extra).forEach(([k, v]) => { if (v) f.append(k, v); });
  return f;
}
