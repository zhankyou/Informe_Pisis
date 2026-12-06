// Indicadores de cobertura (territorio) y de componentes (municipio): un solo script para ambas páginas.
import { descargar, pedir, sesion } from './comun/api.js';
import { activarCierreDialogos, aviso, esc } from './comun/ui.js';

const $ = (id) => document.getElementById(id);
const TIPO = document.body.dataset.tipo;              // 'cobertura' | 'componentes'
const API = `/api/indicadores_${TIPO}`;
const LLAVE = 'token_territorio';
const estado = { catalogo: [], editando: false, token: null, territorio: '' };

const mes = () => $('selMes').value;
const territorio = () => (TIPO === 'cobertura' ? $('selTerritorio').value : '');
const fmt = (n) => (n == null ? '—' : `${Number(n).toLocaleString('es-CO', { maximumFractionDigits: 2 })}%`);

function paso(n) {
  document.querySelectorAll('#pasos li').forEach((li, i) => { li.className = i < n ? 'hecho' : (i === n ? 'actual' : ''); });
}

function tarjeta(ind) {
  return `<article class="ind" data-id="${ind.id}">
    <div class="ind-cab"><span class="ind-num">${ind.id}</span>
      <div><h3>${esc(ind.nombre)}</h3><details><summary>¿Cómo se calcula?</summary>
        <p>${esc(ind.descripcion)}</p><p><b>Fórmula:</b> ${esc(ind.formula)}</p><p><b>Fuente:</b> ${esc(ind.fuente)}</p></details></div></div>
    <div class="ind-valores">
      <div class="campo"><label>${ind.absoluto ? 'Cantidad' : 'Numerador'}</label><input type="number" min="0" step="any" required placeholder="Obligatorio" data-campo="num" disabled></div>
      ${ind.absoluto ? '<div></div>' : '<div class="campo"><label>Denominador</label><input type="number" min="0" step="any" required placeholder="Obligatorio" data-campo="den" disabled></div>'}
      <div class="ind-resultado"><strong data-resultado>${ind.absoluto ? '—' : '—'}</strong><small>${ind.absoluto ? 'número' : 'resultado'}</small></div>
    </div>
    ${ind.absoluto ? '' : '<div class="medidor"><i data-medidor style="width:0"></i></div>'}
    <div class="aviso-campo" data-aviso></div>
    <div class="campo"><textarea rows="1" maxlength="500" placeholder="Observaciones (opcional)" data-campo="obs" disabled></textarea></div>
  </article>`;
}

function pintarCatalogo() {
  const grupos = estado.catalogo.reduce((g, i) => { (g[i.seccion] = g[i.seccion] || []).push(i); return g; }, {});
  $('grupos').innerHTML = Object.entries(grupos).map(([s, inds]) =>
    `<section class="grupo"><h2>${esc(s)}</h2><div class="indicadores">${inds.map(tarjeta).join('')}</div></section>`).join('');
}

function recalcular(art) {
  const ind = estado.catalogo.find((i) => String(i.id) === art.dataset.id);
  const num = art.querySelector('[data-campo="num"]').value;
  const denEl = art.querySelector('[data-campo="den"]');
  const den = denEl ? denEl.value : '';
  let texto = '—';
  let alerta = '';
  let bloquea = false;
  const vacios = ind.absoluto ? [num] : [num, den];
  if (vacios.some((v) => v !== '' && Number(v) < 0)) { alerta = 'No se permiten valores negativos.'; bloquea = true; }
  else if (vacios.some((v) => v === '')) {
    bloquea = true;
    if (estado.mostrarVacios) alerta = 'Obligatorio: escriba un valor (0 si no aplica).';
  } else if (ind.absoluto) texto = Number(num).toLocaleString('es-CO');
  else if (Number(den) === 0) {
    if (Number(num) > 0) { alerta = 'Con denominador 0 el numerador también debe ser 0.'; bloquea = true; }
    else texto = fmt(0);
  } else {
    const p = (Number(num) / Number(den)) * 100;
    texto = fmt(p);
    art.querySelector('[data-medidor]').style.width = `${Math.min(p, 100)}%`;
    if (p > 100) alerta = 'El numerador es mayor que el denominador: verifique los datos.';
  }
  art.querySelector('[data-resultado]').textContent = texto;
  art.querySelector('[data-aviso]').textContent = alerta;
  art.classList.toggle('lleno', !bloquea);
  art.classList.toggle('alerta', !!alerta);
  art.classList.toggle('bloquea', bloquea);
  progreso();
}

function progreso() {
  const total = estado.catalogo.length;
  const llenos = document.querySelectorAll('.ind.lleno').length;
  $('lblProgreso').textContent = `${llenos} de ${total}`;
  $('barraProgreso').style.width = `${total ? (llenos / total) * 100 : 0}%`;
}

async function cargarValores() {
  document.querySelectorAll('.ind').forEach((a) => a.querySelectorAll('[data-campo]').forEach((el) => { el.value = ''; }));
  if (!mes() || (TIPO === 'cobertura' && !territorio())) { document.querySelectorAll('.ind').forEach(recalcular); return; }
  try {
    const { data } = await pedir(`${API}/datos`, { params: { mes: mes(), territorio: territorio() } });
    data.forEach((v) => {
      const art = document.querySelector(`.ind[data-id="${v.id_indicador}"]`);
      if (!art) return;
      art.querySelector('[data-campo="num"]').value = v.numerador ?? '';
      const den = art.querySelector('[data-campo="den"]');
      if (den) den.value = v.denominador ?? '';
      art.querySelector('[data-campo="obs"]').value = v.observaciones || '';
    });
  } catch (e) { aviso(e.message, 'error'); }
  document.querySelectorAll('.ind').forEach(recalcular);
  if (!estado.editando) paso(mes() && (TIPO === 'componentes' || territorio()) ? 1 : 0);
}

function modoEdicion(activo) {
  estado.editando = activo;
  document.querySelectorAll('[data-campo]').forEach((el) => { el.disabled = !activo; });
  $('btnGuardar').disabled = !activo;
  $('btnCeros').classList.toggle('oculto', !activo);
  estado.mostrarVacios = false;
  $('btnHabilitar').classList.toggle('oculto', activo);
  $('btnSalir').classList.toggle('oculto', !activo);
  if ($('selTerritorio')) $('selTerritorio').disabled = activo && !sesion.puedeGestionar();
  $('estadoAcceso').innerHTML = activo ? `<span class="estado ok"><i class="fas fa-pen"></i> Editando ${esc(territorio() || 'municipio')}</span>`
    : '<span class="estado neutro">Solo lectura</span>';
  const listo = mes() && (TIPO === 'componentes' || territorio());
  paso(activo ? 2 : (listo ? 1 : 0));
}

async function habilitar() {
  if (!mes() || (TIPO === 'cobertura' && !territorio())) return aviso(TIPO === 'cobertura' ? 'Elija el territorio y el mes.' : 'Elija el mes.', 'alerta');
  if (sesion.puedeGestionar()) { estado.token = null; return modoEdicion(true); }
  if (TIPO === 'componentes') return aviso('Solo la coordinación diligencia estos indicadores. Inicie sesión.', 'alerta');
  $('notaCodigo').classList.add('oculto');
  $('inputCodigo').value = '';
  $('dlgCodigo').showModal();
}

async function validarCodigo(e) {
  e.preventDefault();
  try {
    const r = await pedir(`${API}/auth`, { metodo: 'POST', json: { territorio: territorio(), codigo: $('inputCodigo').value.trim() } });
    estado.token = r.token_sesion;
    sessionStorage.setItem(LLAVE, JSON.stringify({ token: r.token_sesion, territorio: r.territorio }));
    $('dlgCodigo').close();
    aviso(`Edición habilitada para ${r.territorio}.`, 'exito');
    modoEdicion(true);
  } catch (err) {
    $('notaCodigo').textContent = err.message;
    $('notaCodigo').classList.remove('oculto');
  }
}

async function guardar() {
  estado.mostrarVacios = true;
  document.querySelectorAll('.ind').forEach(recalcular);
  const pendiente = document.querySelector('.ind.bloquea');
  if (pendiente) {
    pendiente.scrollIntoView({ behavior: 'smooth', block: 'center' });
    pendiente.querySelector('[data-campo]:not([disabled])')?.focus();
    return aviso(`Faltan ${document.querySelectorAll('.ind.bloquea').length} indicador(es) por diligenciar o corregir. Ningún campo puede quedar vacío: use 0 si no aplica.`, 'alerta', 7000);
  }
  const indicadores = [...document.querySelectorAll('.ind')].map((a) => ({
    id: Number(a.dataset.id), num: a.querySelector('[data-campo="num"]').value,
    den: a.querySelector('[data-campo="den"]')?.value ?? '', obs: a.querySelector('[data-campo="obs"]').value,
  }));
  $('btnGuardar').disabled = true;
  try {
    const r = await pedir(`${API}/guardar`, { metodo: 'POST', token: estado.token || undefined,
      json: { mes: mes(), territorio: territorio(), indicadores } });
    aviso(r.message, 'exito');
    paso(4);
    if (sesion.puedeGestionar()) cargarAvance();
  } catch (e) {
    aviso(e.status === 401 ? 'El código del territorio expiró. Vuelva a habilitar la edición.' : e.message, 'error');
    if (e.status === 401) { sessionStorage.removeItem(LLAVE); modoEdicion(false); }
  } finally { $('btnGuardar').disabled = !estado.editando; }
}

async function cargarAvance() {
  if (TIPO !== 'cobertura' || !sesion.puedeGestionar() || !mes()) return;
  try {
    const { data } = await pedir(`${API}/avance`, { params: { mes: mes() } });
    const completos = data.filter((t) => t.diligenciados >= t.total).length;
    $('lblAvance').textContent = `· ${completos} de ${data.length} completos en ${mes()}`;
    $('avance').innerHTML = data.map((t) => {
      const clase = t.bloqueado ? 'bloqueado' : t.diligenciados >= t.total ? 'completo' : t.diligenciados ? 'parcial' : '';
      return `<button class="${clase}" data-territorio="${t.territorio}" title="${t.bloqueado ? 'Bloqueado: clic para desbloquear' : 'Ver territorio'}">
        <b>${t.territorio}</b>${t.bloqueado ? '<i class="fas fa-lock"></i> bloqueado' : `${t.diligenciados}/${t.total}`}</button>`;
    }).join('');
  } catch (e) { aviso(e.message, 'error'); }
}

async function alClic(e) {
  const b = e.target.closest('[data-accion], [data-territorio]');
  if (!b) return;
  if (b.dataset.territorio) {
    if (b.classList.contains('bloqueado')) {
      try { aviso((await pedir(`${API}/desbloquear`, { metodo: 'POST', json: { territorio: b.dataset.territorio } })).message, 'exito'); cargarAvance(); }
      catch (err) { aviso(err.message, 'error'); }
      return;
    }
    $('selTerritorio').value = b.dataset.territorio;
    cargarValores();
    window.scrollTo({ top: $('grupos').offsetTop - 80, behavior: 'smooth' });
    return;
  }
  const a = b.dataset.accion;
  if (a === 'habilitar') habilitar();
  if (a === 'salir') { sessionStorage.removeItem(LLAVE); estado.token = null; modoEdicion(false); }
  if (a === 'guardar') guardar();
  if (a === 'ceros') {
    let n = 0;
    document.querySelectorAll('.ind [data-campo="num"], .ind [data-campo="den"]').forEach((el) => { if (el.value === '') { el.value = '0'; n += 1; } });
    document.querySelectorAll('.ind').forEach(recalcular);
    aviso(n ? `Se pusieron en 0 ${n} campo(s) vacíos. Revise que correspondan a la realidad antes de guardar.` : 'No había campos vacíos.', n ? 'alerta' : 'info', 6000);
  }
  if (a === 'imprimir') window.print();
  if (a === 'excel') descargar('/api/indicadores/reporte.xlsx', { mes: mes() }, `Indicadores_${mes()}.xlsx`).catch((err) => aviso(err.message, 'error'));
}

async function iniciar() {
  activarCierreDialogos();
  document.querySelectorAll('.solo-gestor').forEach((el) => el.classList.toggle('oculto', !sesion.puedeGestionar()));
  if (TIPO !== 'cobertura') $('panelAvance').classList.add('oculto');
  const r = await pedir(`${API}/catalogo`);
  estado.catalogo = r.data;
  $('selMes').value = r.mes_actual;
  if (TIPO === 'cobertura') {
    $('selTerritorio').insertAdjacentHTML('beforeend', r.territorios.map((t) => `<option>${t}</option>`).join(''));
    const guardado = JSON.parse(sessionStorage.getItem(LLAVE) || 'null');
    if (guardado) { $('selTerritorio').value = guardado.territorio; estado.token = guardado.token; }
    $('selTerritorio').addEventListener('change', () => { if (estado.editando && !sesion.puedeGestionar()) modoEdicion(false); cargarValores(); });
  }
  pintarCatalogo();
  $('grupos').addEventListener('input', (e) => { const art = e.target.closest('.ind'); if (art) recalcular(art); });
  $('selMes').addEventListener('change', () => { cargarValores(); cargarAvance(); });
  $('formCodigo').addEventListener('submit', validarCodigo);
  document.addEventListener('click', alClic);
  await cargarValores();
  modoEdicion(!!estado.token && !!territorio());
  if (!estado.token) modoEdicion(false);
  cargarAvance();
}

iniciar().catch((e) => aviso(e.message, 'error'));
