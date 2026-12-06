// Diálogo para registrar una cuenta, editar una cuenta o editar los datos del contrato.
import { api } from './api.js';
import { aviso, esc, fecha, moneda, retrasar } from '../comun/ui.js';

const dlg = () => document.getElementById('dlgCuenta');
const form = () => document.getElementById('formCuenta');
const campo = (id) => document.getElementById(id);
const CABECERA = ['nombre_completo', 'fecha_inicio_contrato', 'fecha_terminacion_contrato', 'valor_contrato',
  'numero_cdp', 'numero_rp', 'nombre_supervisor', 'cedula_supervisor', 'link_secop'];
const CUENTA = ['cuenta', 'numero_egreso', 'pago_mensual', 'pago_real', 'adicion_contrato', 'observaciones'];

let estado = { modo: 'nueva', id: null, original: null, existente: null, alGuardar: () => {} };

// --- Cálculo de vista previa (el servidor recalcula y manda) -------------------------
function sumarMeses(iso, meses) {
  const [a, m, d] = iso.split('-').map(Number);
  const total = m - 1 + meses, anio = a + Math.floor(total / 12), mes = (total % 12) + 1;
  const ultimo = new Date(anio, mes, 0).getDate();
  return `${anio}-${String(mes).padStart(2, '0')}-${String(Math.min(d, ultimo)).padStart(2, '0')}`;
}
function duracion(ini, fin) {
  if (!ini || !fin || fin < ini) return [0, 0];
  const [a1, m1, d1] = ini.split('-').map(Number), [a2, m2, d2] = fin.split('-').map(Number);
  let meses = (a2 - a1) * 12 + (m2 - m1), dias = d2 - d1 + 1;
  if (dias <= 0) { meses -= 1; dias += 30; }
  if (dias >= 30) { meses += Math.floor(dias / 30); dias %= 30; }
  return [Math.max(meses, 0), dias];
}
function pintarPrevia() {
  const previa = campo('previa');
  const ini = campo('fecha_inicio_contrato').value, finIni = campo('fecha_terminacion_contrato').value;
  if (estado.modo === 'cuenta' || !ini || !finIni) { previa.innerHTML = ''; return; }
  const adicion = Number(campo('adicion_contrato').value) || 0;
  const [m, d] = duracion(ini, finIni);
  const mesesPactados = m + d / 30, valor = Number(campo('valor_contrato').value) || 0;
  const promedio = mesesPactados ? valor / mesesPactados : 0;
  const vigente = adicion ? sumarMeses(finIni, adicion) : finIni;
  const [mt, dt] = duracion(ini, vigente);
  previa.innerHTML = `
    <div>Duración pactada<b>${m} mes(es)${d ? ` y ${d} día(s)` : ''}</b></div>
    <div>Terminación vigente<b>${fecha(vigente)}</b></div>
    <div>Promedio mensual<b class="num">${moneda(promedio)}</b></div>
    <div>Monto total estimado<b class="num">${moneda(valor + promedio * adicion)}</b></div>
    <div>Cuentas proyectadas<b>${mt + (dt ? 1 : 0)}</b></div>`;
}

// --- Estado del formulario ------------------------------------------------------------
function nota(tipo, html) {
  const n = campo('notaFormulario');
  n.className = `nota ${tipo}`;
  n.innerHTML = html;
  n.classList.toggle('oculto', !html);
}
function bloquearCabecera(si) {
  CABECERA.forEach((id) => { campo(id).readOnly = si; });
}
function llenar(datos, ids) { ids.forEach((id) => { campo(id).value = datos?.[id] ?? ''; }); }

function llenarCabecera(k) {
  llenar(k, ['nombre_completo', 'numero_cdp', 'numero_rp', 'nombre_supervisor', 'cedula_supervisor', 'link_secop', 'valor_contrato']);
  campo('fecha_inicio_contrato').value = k.resumen.fecha_inicio || '';
  campo('fecha_terminacion_contrato').value = k.resumen.fecha_terminacion_inicial || '';
}

const buscarContrato = retrasar(async () => {
  if (estado.modo !== 'nueva') return;
  const doc = campo('numero_documento').value.trim(), con = campo('contrato').value.trim();
  if (doc.length < 5 || !con) { estado.existente = null; bloquearCabecera(false); nota('', ''); return; }
  try {
    const { data } = await api.contrato(doc, con);
    estado.existente = data;
    if (!data) {
      bloquearCabecera(false);
      nota('info', '<i class="fas fa-file-signature"></i><span><b>Contrato nuevo.</b> Complete los datos del contrato; esta será su primera cuenta.</span>');
    } else {
      const r = data.resumen;
      llenarCabecera(data); bloquearCabecera(true);
      campo('cuenta').placeholder = `Siguiente: ${r.siguiente_cuenta}`;
      if (!campo('pago_mensual').value) campo('pago_mensual').value = Math.round(r.pago_sugerido);
      if (!Number(campo('adicion_contrato').value)) campo('adicion_contrato').value = r.meses_adicion;
      nota(r.cerrado ? 'alerta' : 'ok', r.cerrado
        ? `<i class="fas fa-lock"></i><span>El contrato <b>${esc(data.contrato)}</b> ya está ejecutado (${r.cuentas_registradas}/${r.cuentas_proyectadas} cuentas, ${moneda(r.monto_total_pagado)} pagados). Solo podrá registrar otra cuenta si aumenta los <b>meses de adición</b>.</span>`
        : `<i class="fas fa-check-circle"></i><span>Contrato existente de <b>${esc(data.nombre_completo)}</b>. Se registrará la cuenta N° <b>${r.siguiente_cuenta}</b> de ${r.cuentas_proyectadas}. Pagado hasta hoy: ${moneda(r.monto_total_pagado)} de ${moneda(r.monto_total_contrato)}.</span>`);
    }
    pintarPrevia();
  } catch (e) { nota('error', `<i class="fas fa-exclamation-circle"></i><span>${esc(e.message)}</span>`); }
}, 400);

function abrir(modo, titulo) {
  form().reset();
  form().querySelectorAll('.campo.error').forEach((c) => c.classList.remove('error'));
  estado = { ...estado, modo, existente: null };
  campo('dlgCuentaTitulo').textContent = titulo;
  campo('grupoCuenta').classList.toggle('oculto', modo === 'contrato');
  campo('numero_documento').readOnly = campo('contrato').readOnly = modo === 'cuenta';
  bloquearCabecera(modo === 'cuenta');
  campo('cuenta').placeholder = '';
  nota('', '');
  campo('previa').innerHTML = '';
  dlg().showModal();
}

export const formulario = {
  iniciar(alGuardar) {
    estado.alGuardar = alGuardar;
    ['numero_documento', 'contrato'].forEach((id) => campo(id).addEventListener('input', buscarContrato));
    ['fecha_inicio_contrato', 'fecha_terminacion_contrato', 'valor_contrato', 'adicion_contrato']
      .forEach((id) => campo(id).addEventListener('input', pintarPrevia));
    form().addEventListener('submit', guardar);
  },
  nueva(documento = '', contrato = '') {
    abrir('nueva', 'Registrar cuenta de cobro');
    campo('numero_documento').value = documento; campo('contrato').value = contrato;
    if (documento && contrato) { buscarContrato(); campo('numero_egreso').focus(); } else campo('numero_documento').focus();
  },
  editarCuenta(cuenta, contrato) {
    abrir('cuenta', `Editar cuenta N° ${cuenta.cuenta} · contrato ${contrato.contrato}`);
    estado.id = cuenta.id;
    llenar(contrato, ['numero_documento', 'contrato']); llenarCabecera(contrato); llenar(cuenta, CUENTA);
    nota('info', '<i class="fas fa-info-circle"></i><span>Los datos del contrato se cambian con el botón <b>Editar contrato</b> de la tarjeta (se aplican a todas sus cuentas).</span>');
    campo('pago_real').focus();
  },
  editarContrato(contrato) {
    abrir('contrato', `Editar contrato ${contrato.contrato}`);
    estado.original = { numero_documento: contrato.numero_documento, contrato: contrato.contrato };
    llenar(contrato, ['numero_documento', 'contrato']); llenarCabecera(contrato);
    nota('alerta', `<i class="fas fa-exclamation-triangle"></i><span>Los cambios se aplicarán a las <b>${contrato.cuentas.length}</b> cuentas de este contrato.</span>`);
    pintarPrevia();
  },
};

function validar() {
  let primero = null;
  form().querySelectorAll('[required]').forEach((el) => {
    const visible = !el.closest('.oculto') && !el.readOnly;
    const falta = visible && !String(el.value).trim();
    el.closest('.campo').classList.toggle('error', falta);
    if (falta && !primero) primero = el;
  });
  if (primero) { primero.focus(); aviso('Complete los campos marcados en rojo.', 'error'); }
  return !primero;
}

async function guardar(e) {
  e.preventDefault();
  if (!validar()) return;
  const datos = Object.fromEntries(new FormData(form()).entries());
  const boton = campo('btnGuardar');
  boton.disabled = true;
  try {
    let r;
    if (estado.modo === 'cuenta') r = await api.editarCuenta(estado.id, datos);
    else if (estado.modo === 'contrato') r = await api.editarContrato({ ...datos, original: estado.original });
    else r = await api.crearCuenta(datos);
    (r.advertencias || []).forEach((a) => aviso(a, 'alerta', 9000));
    aviso(r.message, 'exito');
    dlg().close();
    estado.alGuardar(r.data);
  } catch (err) {
    nota('error', `<i class="fas fa-exclamation-circle"></i><span>${esc(err.message)}</span>`);
    campo('notaFormulario').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } finally { boton.disabled = false; }
}
