// Diálogo para registrar una cuenta, editar una cuenta o editar los datos del contrato.
import { api } from './api.js';
import { aviso, esc, fecha, moneda, retrasar } from '../comun/ui.js';

const dlg = () => document.getElementById('dlgCuenta');
const form = () => document.getElementById('formCuenta');
const campo = (id) => document.getElementById(id);
const CABECERA = ['nombre_completo', 'fecha_inicio_contrato', 'plazo_meses', 'plazo_dias', 'fecha_terminacion_contrato', 'valor_contrato',
  'numero_cdp', 'numero_rp', 'nombre_supervisor', 'cedula_supervisor', 'link_secop'];
const CUENTA = ['cuenta', 'numero_egreso', 'pago_mensual', 'pago_real', 'adicion_contrato', 'adicion_dias', 'observaciones'];

// plazoManda: lo último que se escribió fue el plazo (y no la fecha de terminación).
let estado = { modo: 'nueva', plazoManda: false, id: null, original: null, existente: null, alGuardar: () => {} };

// --- Cálculo de vista previa (el servidor recalcula y manda) -------------------------
function sumarMeses(iso, meses) {
  const [a, m, d] = iso.split('-').map(Number);
  const total = m - 1 + meses, anio = a + Math.floor(total / 12), mes = (total % 12) + 1;
  const ultimo = new Date(anio, mes, 0).getDate();
  return `${String(anio).padStart(4, '0')}-${String(mes).padStart(2, '0')}-${String(Math.min(d, ultimo)).padStart(2, '0')}`;
}
const DIA = 86400000;
const sumarDias = (iso, dias) => new Date(Date.parse(iso) + dias * DIA).toISOString().slice(0, 10);
// Mismas reglas que calculos.duracion_comercial.
function duracion(ini, fin) {
  if (!ini || !fin || fin < ini) return [0, 0];
  const [a1, m1] = ini.split('-').map(Number), [a2, m2] = fin.split('-').map(Number);
  const limite = sumarDias(fin, 1);
  let meses = (a2 - a1) * 12 + m2 - m1 + 1;
  while (meses && sumarMeses(ini, meses) > limite) meses -= 1;
  const dias = Math.round((Date.parse(limite) - Date.parse(sumarMeses(ini, meses))) / DIA);
  return dias >= 30 ? [meses + 1, dias - 30] : [meses, dias];
}
function textoPlazo(meses, dias) {
  return [meses && `${meses} ${meses === 1 ? 'mes' : 'meses'}`, dias && `${dias} ${dias === 1 ? 'día' : 'días'}`]
    .filter(Boolean).join(' y ') || '0 días';
}
const entero = (id) => Math.max(Math.trunc(Number(campo(id).value)) || 0, 0);

function mostrarPlazo() {
  const [m, d] = duracion(campo('fecha_inicio_contrato').value, campo('fecha_terminacion_contrato').value);
  campo('plazo_meses').value = m || d ? m : '';
  campo('plazo_dias').value = m || d ? d : '';
}
// Plazo y terminación son el mismo dato: manda el último que se escribió. Al servidor solo va la fecha.
function sincronizarPlazo(e) {
  const id = e.target.id;
  if (id.startsWith('plazo_')) estado.plazoManda = true;
  if (id === 'fecha_terminacion_contrato') estado.plazoManda = false;
  if (!estado.plazoManda) { mostrarPlazo(); return; }
  const ini = campo('fecha_inicio_contrato').value, m = entero('plazo_meses'), d = entero('plazo_dias');
  campo('fecha_terminacion_contrato').value = ini && (m || d) ? sumarDias(sumarMeses(ini, m), d - 1) : '';
}
function pintarPrevia() {
  const previa = campo('previa');
  const ini = campo('fecha_inicio_contrato').value, finIni = campo('fecha_terminacion_contrato').value;
  if (estado.modo === 'cuenta' || !ini || !finIni) { previa.innerHTML = ''; return; }
  const am = entero('adicion_contrato'), ad = entero('adicion_dias'), adicion = am + ad / 30;
  const [m, d] = duracion(ini, finIni);
  const mesesPactados = m + d / 30, valor = Number(campo('valor_contrato').value) || 0;
  const promedio = mesesPactados ? valor / mesesPactados : 0;
  const vigente = sumarDias(sumarMeses(finIni, am), ad);
  const [mt, dt] = duracion(ini, vigente);
  previa.innerHTML = `
    <div>Duración pactada<b>${textoPlazo(m, d)}</b></div>
    ${adicion ? `<div>Adición<b>${textoPlazo(am, ad)}</b></div>` : ''}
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
  estado.plazoManda = false;
  mostrarPlazo();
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
      if (!entero('adicion_contrato') && !entero('adicion_dias')) {
        campo('adicion_contrato').value = r.meses_adicion; campo('adicion_dias').value = r.dias_adicion;
      }
      nota(r.cerrado ? 'alerta' : 'ok', r.cerrado
        ? `<i class="fas fa-lock"></i><span>El contrato <b>${esc(data.contrato)}</b> ya está ejecutado (${r.cuentas_registradas}/${r.cuentas_proyectadas} cuentas, ${moneda(r.monto_total_pagado)} pagados). Solo podrá registrar otra cuenta si aumenta la <b>adición</b> (meses o días).</span>`
        : `<i class="fas fa-check-circle"></i><span>Contrato existente de <b>${esc(data.nombre_completo)}</b>. Se registrará la cuenta N° <b>${r.siguiente_cuenta}</b> de ${r.cuentas_proyectadas}. Pagado hasta hoy: ${moneda(r.monto_total_pagado)} de ${moneda(r.monto_total_contrato)}.</span>`);
    }
    pintarPrevia();
  } catch (e) { nota('error', `<i class="fas fa-exclamation-circle"></i><span>${esc(e.message)}</span>`); }
}, 400);

function abrir(modo, titulo) {
  form().reset();
  form().querySelectorAll('.campo.error').forEach((c) => c.classList.remove('error'));
  estado = { ...estado, modo, plazoManda: false, existente: null };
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
    ['fecha_inicio_contrato', 'fecha_terminacion_contrato', 'plazo_meses', 'plazo_dias']
      .forEach((id) => campo(id).addEventListener('input', sincronizarPlazo));
    ['fecha_inicio_contrato', 'fecha_terminacion_contrato', 'plazo_meses', 'plazo_dias', 'valor_contrato', 'adicion_contrato', 'adicion_dias']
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
