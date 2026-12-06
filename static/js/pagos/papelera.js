// Papelera: cuentas eliminadas (nunca se borran) con opción de restaurar.
import { api } from './api.js';
import { aviso, esc, moneda } from '../comun/ui.js';

const cont = () => document.getElementById('contenidoPapelera');
let alRestaurar = () => {};

async function cargar() {
  cont().innerHTML = '<p class="ayuda">Cargando…</p>';
  try {
    const { data } = await api.papelera();
    cont().innerHTML = data.length ? `
      <div class="tabla-envoltura"><table class="cuentas">
        <thead><tr><th>Eliminada</th><th>Por</th><th>Documento</th><th>Nombre</th><th>Contrato</th><th>Cuenta</th><th class="d">Pago real</th><th></th></tr></thead>
        <tbody>${data.map((f) => `<tr>
          <td>${esc(f.eliminado_en)}</td><td>${esc(f.eliminado_por || '')}</td><td>${esc(f.numero_documento)}</td>
          <td>${esc(f.nombre_completo)}</td><td>${esc(f.contrato)}</td><td><span class="n-cuenta">${esc(f.cuenta)}</span></td>
          <td class="d num">${moneda(f.pago_real)}</td>
          <td><button class="btn btn-sec btn-chico" data-restaurar="${f.id}"><i class="fas fa-undo"></i> Restaurar</button></td>
        </tr>`).join('')}</tbody></table></div>`
      : '<div class="vacio"><i class="fas fa-trash"></i>La papelera está vacía.</div>';
  } catch (e) { cont().innerHTML = `<div class="nota error">${esc(e.message)}</div>`; }
}

export const papelera = {
  iniciar(callback) {
    alRestaurar = callback;
    cont().addEventListener('click', async (e) => {
      const b = e.target.closest('[data-restaurar]');
      if (!b) return;
      b.disabled = true;
      try { aviso((await api.restaurarCuenta(b.dataset.restaurar)).message, 'exito'); await cargar(); alRestaurar(); }
      catch (err) { aviso(err.message, 'error'); b.disabled = false; }
    });
  },
  abrir() { document.getElementById('dlgPapelera').showModal(); cargar(); },
};
