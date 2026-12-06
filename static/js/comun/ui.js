// Utilidades de presentación compartidas por la vista de pagos.

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
/** Escapa texto antes de insertarlo como HTML (evita inyección de scripts). */
export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ESCAPES[c]);

const formatoMoneda = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
export const moneda = (n) => formatoMoneda.format(Number(n) || 0);
export const porcentaje = (n) => `${(Number(n) || 0).toLocaleString('es-CO', { maximumFractionDigits: 1 })}%`;

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
export function fecha(iso) {
  if (!iso) return '—';
  const [a, m, d] = String(iso).slice(0, 10).split('-');
  return d ? `${Number(d)} ${MESES[Number(m) - 1]} ${a}` : esc(iso);
}

/** Solo se enlazan URLs http(s): un "javascript:" guardado no se puede ejecutar. */
export const urlSegura = (u) => (/^https?:\/\//i.test(String(u || '').trim()) ? String(u).trim() : '');

export function retrasar(fn, ms = 300) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

function asegurar(id, crear) {
  return document.getElementById(id) || document.body.appendChild(Object.assign(crear(), { id }));
}

export function aviso(mensaje, tipo = 'info', ms = 4500) {
  const caja = asegurar('avisos', () => Object.assign(document.createElement('div'), { ariaLive: 'assertive' }));
  const el = document.createElement('div');
  const icono = { exito: 'fa-check-circle', error: 'fa-exclamation-circle', alerta: 'fa-exclamation-triangle' }[tipo] || 'fa-info-circle';
  el.className = `aviso ${tipo}`;
  el.innerHTML = `<i class="fas ${icono}"></i><span>${esc(mensaje)}</span>`;
  caja.appendChild(el);
  setTimeout(() => el.remove(), ms);
}

/** Diálogo de confirmación propio (accesible y con el estilo de la página). */
export function confirmar(texto, { titulo = 'Confirmar', boton = 'Confirmar' } = {}) {
  const dlg = asegurar('dlgConfirmar', () => {
    const d = document.createElement('dialog');
    d.className = 'chico';
    d.innerHTML = `<div class="dlg-cab"><h2 id="confirmarTitulo"></h2></div><div class="dlg-cuerpo"><p id="confirmarTexto"></p></div>
      <div class="dlg-pie"><button type="button" class="btn btn-sec" data-respuesta="no">Cancelar</button>
      <button type="button" class="btn btn-rojo" data-respuesta="si" id="confirmarSi">Confirmar</button></div>`;
    return d;
  });
  dlg.querySelector('#confirmarTitulo').textContent = titulo;
  dlg.querySelector('#confirmarTexto').textContent = texto;
  dlg.querySelector('#confirmarSi').textContent = boton;
  dlg.showModal();
  return new Promise((resolver) => {
    const responder = (e) => {
      const r = e.target.closest('[data-respuesta]');
      if (!r) return;
      dlg.removeEventListener('click', responder);
      dlg.close();
      resolver(r.dataset.respuesta === 'si');
    };
    dlg.addEventListener('click', responder);
    dlg.addEventListener('cancel', () => { dlg.removeEventListener('click', responder); resolver(false); }, { once: true });
  });
}

/** Cierra cualquier diálogo con los botones marcados con data-cerrar. */
export function activarCierreDialogos() {
  document.querySelectorAll('dialog').forEach((dlg) => {
    dlg.addEventListener('click', (e) => { if (e.target.closest('[data-cerrar]')) dlg.close(); });
  });
}

export function marcarCargando(el, si) { el.classList.toggle('cargando', si); el.setAttribute('aria-busy', si); }

/** Tabla de resultados de un cargue (revisión o confirmación). */
export function tablaResultadoCargue({ resumen, filas }, confirmado, columnas) {
  const titulo = confirmado ? 'Resultado del cargue' : 'Revisión (todavía no se ha guardado nada)';
  const visibles = filas.slice(0, 300);
  return `
    <div class="nota ${resumen.errores ? 'alerta' : 'ok'}"><i class="fas fa-clipboard-check"></i><span><b>${titulo}:</b>
      ${resumen.nuevas} ${confirmado ? 'cargadas' : 'nuevas'} · ${resumen.duplicadas} duplicadas (se omiten) · ${resumen.errores} con error</span></div>
    <div class="tabla-envoltura" style="max-height:340px;overflow:auto"><table class="tabla">
      <thead><tr><th>Estado</th>${columnas.map(([, t]) => `<th>${esc(t)}</th>`).join('')}<th>Detalle</th></tr></thead>
      <tbody>${visibles.map((f) => `<tr><td><span class="estado-fila ${esc(f.estado)}">${esc(f.estado)}</span></td>
        ${columnas.map(([c]) => `<td>${esc(f[c])}</td>`).join('')}<td>${esc(f.mensaje)}</td></tr>`).join('')}</tbody>
    </table></div>
    ${filas.length > visibles.length ? `<p class="ayuda-linea">Se muestran ${visibles.length} de ${filas.length} filas.</p>` : ''}`;
}

/** Activa una zona de archivo (clic o arrastrar). Llama a alElegir(archivo). */
export function zonaArchivo(zona, input, etiqueta, alElegir) {
  const elegir = (f) => { etiqueta.textContent = f ? f.name : etiqueta.dataset.vacio; alElegir(f || null); };
  etiqueta.dataset.vacio = etiqueta.textContent;
  input.addEventListener('change', () => elegir(input.files[0]));
  zona.addEventListener('dragover', (e) => { e.preventDefault(); zona.classList.add('sobre'); });
  zona.addEventListener('dragleave', () => zona.classList.remove('sobre'));
  zona.addEventListener('drop', (e) => { e.preventDefault(); zona.classList.remove('sobre'); elegir(e.dataTransfer.files[0]); });
  return () => { input.value = ''; elegir(null); };
}
