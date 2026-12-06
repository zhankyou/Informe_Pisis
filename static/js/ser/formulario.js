// Formulario dinámico SER124DREC: se arma con la especificación del anexo (un solo código para los 6 tipos).
import { esc } from '../comun/ui.js';
import { apiSer } from './api.js';

let dlg = null;
let estado = {};

function crearDialogo() {
  dlg = document.createElement('dialog');
  dlg.id = 'dlgSer';
  dlg.innerHTML = `<form method="dialog" novalidate>
      <div class="dlg-cab"><h2 id="serTitulo"></h2>
        <button type="button" class="icono" data-cerrar aria-label="Cerrar"><i class="fas fa-times"></i></button></div>
      <div class="dlg-cuerpo"><div id="serNota" class="nota oculto"></div><div id="serCampos"></div></div>
      <div class="dlg-pie"><button type="button" class="btn btn-sec" data-cerrar>Cancelar</button>
        <button type="submit" class="btn btn-verde" id="serGuardar"><i class="fas fa-save"></i> Guardar</button></div>
    </form>`;
  document.body.appendChild(dlg);
  dlg.addEventListener('click', (e) => { if (e.target.closest('[data-cerrar]')) dlg.close(); });
  dlg.querySelector('form').addEventListener('submit', guardar);
  dlg.addEventListener('change', (e) => { if (e.target.name === estado.tipo?.indicador) aplicarIndicador(); });
}

function control(c, valor) {
  const req = c.requerido ? ' <span class="req">*</span>' : '';
  const ayuda = c.ayuda ? `<span class="ayuda">${esc(c.ayuda)}</span>` : '';
  const v = valor ?? '';
  let input;
  if (Object.keys(c.opciones || {}).length) {
    input = `<select name="${c.columna}" ${c.requerido ? 'required' : ''}><option value="">Seleccione…</option>${
      Object.entries(c.opciones).map(([k, t]) => `<option value="${esc(k)}" ${String(v) === k ? 'selected' : ''}>${esc(k)} - ${esc(t)}</option>`).join('')}</select>`;
  } else if (c.tipo === 'F') {
    input = `<input type="date" name="${c.columna}" value="${esc(String(v).slice(0, 10))}">`;
  } else if (c.tipo === 'D') {
    input = `<input type="number" step="0.01" min="${c.minimo ?? 0}" ${c.maximo != null ? `max="${c.maximo}"` : ''} name="${c.columna}" value="${esc(v)}">`;
  } else if (c.tipo === 'T' && c.largo > 120) {
    input = `<textarea name="${c.columna}" maxlength="${c.largo}" rows="3">${esc(v)}</textarea>`;
  } else {
    input = `<input name="${c.columna}" maxlength="${c.largo}" value="${esc(v)}" ${c.tipo === 'N' ? 'inputmode="numeric"' : ''} ${c.requerido ? 'required' : ''}>`;
  }
  const ancho = c.tipo === 'T' && c.largo > 120 ? ' ancho' : '';
  return `<div class="campo${ancho}" data-col="${c.columna}"><label>${esc(c.etiqueta)}${req} <small style="color:#94a3b8">(${c.tipo}, máx. ${c.largo})</small></label>${input}${ayuda}</div>`;
}

function extras(spec, registro) {
  if (!estado.tipo.extras.length) return '';
  const conceptos = spec._conceptos.map((k) => `<option ${registro?.concepto_gasto === k ? 'selected' : ''}>${esc(k)}</option>`).join('');
  return `<fieldset><legend>Datos para Item 13 y Anexo 3 (no van al TXT)</legend><div class="rejilla">
    <div class="campo"><label>Perfil</label><input name="perfil" maxlength="100" value="${esc(registro?.perfil || '')}" placeholder="Ej: PROFESIONAL EN ENFERMERIA"></div>
    <div class="campo"><label>Concepto de giro</label><select name="concepto_gasto"><option value="">Sin definir</option>${conceptos}</select></div>
    <div class="campo ancho"><label>Link SECOP</label><input name="link_secop" type="url" value="${esc(registro?.link_secop || '')}" placeholder="https://..."></div>
  </div></fieldset>`;
}

function aplicarIndicador() {
  const ind = dlg.querySelector(`[name="${estado.tipo.indicador}"]`).value;
  estado.tipo.campos.slice(3).forEach((c) => {
    const el = dlg.querySelector(`[name="${c.columna}"]`);
    el.disabled = ind === 'NA';
    if (ind === 'NA') el.value = '';
  });
  nota(ind === 'NA' ? 'info' : '', ind === 'NA' ? 'Con NA el registro va con los campos de detalle vacíos (ya se reportó en un periodo anterior).' : '');
}

function nota(tipo, html, errores = []) {
  const n = dlg.querySelector('#serNota');
  n.className = `nota ${tipo}`;
  n.innerHTML = html ? `<i class="fas fa-info-circle"></i><span>${html}${errores.length ? `<ul style="margin:6px 0 0 16px">${errores.map((e) => `<li>${esc(e)}</li>`).join('')}</ul>` : ''}</span>` : '';
  n.classList.toggle('oculto', !html);
}

/** Abre el formulario. registro = null para crear. Devuelve true si se guardó. */
export async function abrirFormulario(numeroTipo, { registro = null, defectos = {} } = {}) {
  if (!dlg) crearDialogo();
  const { spec } = await apiSer.especificacion();
  estado = { tipo: spec[numeroTipo], registro };
  const datos = { ...defectos, ...(registro || {}) };
  dlg.querySelector('#serTitulo').textContent = `${registro ? 'Editar' : 'Registrar'} · Tipo ${numeroTipo}: ${estado.tipo.titulo}`;
  const [base, detalle] = [estado.tipo.campos.slice(0, 3), estado.tipo.campos.slice(3)];
  dlg.querySelector('#serCampos').innerHTML = `
    <fieldset><legend>Identificación del registro</legend><div class="rejilla">
      ${base.map((c) => control(c, datos[c.columna])).join('')}
      <div class="campo"><label>Periodo de reporte</label><input type="month" name="periodo" value="${esc(datos.periodo || defectos.periodo || '')}">
        <span class="ayuda">Mes en el que se reporta a PISIS.</span></div>
    </div></fieldset>
    <fieldset><legend>Detalle (campos ${4}–${estado.tipo.campos.length + 1} del anexo)</legend><div class="rejilla">${detalle.map((c) => control(c, datos[c.columna])).join('')}</div></fieldset>
    ${extras(spec, datos)}`;
  nota('', '');
  if (!datos[estado.tipo.indicador]) dlg.querySelector(`[name="${estado.tipo.indicador}"]`).value = 'I';
  aplicarIndicador();
  dlg.showModal();
  return new Promise((resolver) => { estado.resolver = resolver; dlg.addEventListener('close', () => resolver(false), { once: true }); });
}

async function guardar(e) {
  e.preventDefault();
  const datos = Object.fromEntries(new FormData(dlg.querySelector('form')).entries());
  const boton = dlg.querySelector('#serGuardar');
  boton.disabled = true;
  try {
    const r = estado.registro ? await apiSer.editar(estado.tipo.clave, estado.registro.id, datos)
      : await apiSer.crear(estado.tipo.clave, datos);
    estado.resolver?.({ mensaje: r.message, advertencias: r.advertencias || [] });
    estado.resolver = null;
    dlg.close();
  } catch (err) {
    nota('error', esc(err.message), err.datos?.errores || []);
    dlg.querySelector('.dlg-cuerpo').scrollTop = 0;
  } finally { boton.disabled = false; }
}
