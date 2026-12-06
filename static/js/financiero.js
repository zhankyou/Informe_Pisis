// Página Financiero SER124DREC: recurso y periodo, conteos por tipo, registro, cargue, validación y descargas.
import { sesion } from './comun/api.js';
import { aviso, confirmar, esc, moneda, porcentaje } from './comun/ui.js';
import { apiSer, finDeMes } from './ser/api.js';
import { abrirCargue } from './ser/cargue.js';
import { abrirFormulario } from './ser/formulario.js';

const $ = (id) => document.getElementById(id);
const ICONOS = { 2: 'fa-piggy-bank', 3: 'fa-file-signature', 4: 'fa-shield-alt', 5: 'fa-tasks', 6: 'fa-undo-alt', 7: 'fa-percentage' };
let spec = {};
let recursos = [];
let parametros = {};

const recursoActual = () => recursos.find((r) => r.id_recurso === $('selRecurso').value);
const periodo = () => $('selPeriodo').value;
const corte = () => finDeMes(periodo());

function nombreArchivo() {
  const p = parametros;
  return `SER124DREC${corte().replaceAll('-', '')}${p.pisis_tipo_id}${String(p.pisis_num_id).padStart(12, '0')}${$('selRecurso').value}.txt`;
}

function pintarKpis() {
  const r = recursoActual() || {};
  const kpi = (clase, t, v, n) => `<div class="kpi ${clase}"><span>${t}</span><strong class="num">${v}</strong><small>${n}</small></div>`;
  const pct = (a) => (r.incorporado ? porcentaje(a / r.incorporado * 100) : '—');
  $('kpis').innerHTML = [
    kpi('', 'Valor incorporado', moneda(r.incorporado), 'Registro tipo 2'),
    kpi('ambar', 'Valor contratado', moneda(r.contratado), `${pct(r.contratado)} del incorporado`),
    kpi('verde', 'Valor pagado (actas)', moneda(r.pagado), `${pct(r.pagado)} del incorporado`),
    kpi('gris', 'Contratos / pólizas / actas', `${r.contratos ?? 0} / ${r.polizas ?? 0} / ${r.actas ?? 0}`, 'Vigentes (I o A)'),
    kpi('rojo', 'Reintegros', moneda((r.reintegro_no_ejecutado || 0) + (r.reintegro_rendimientos || 0)), 'No ejecutados + rendimientos'),
  ].join('');
  const activa = r.estado !== 'FINALIZADA';
  $('estadoRecurso').innerHTML = r.id_recurso ? `<span class="estado ${activa ? 'ok' : 'error'}">${esc(r.estado || 'ACTIVA')}</span>` : '';
  $('btnEstado').innerHTML = activa ? '<i class="fas fa-lock"></i> Finalizar' : '<i class="fas fa-lock-open"></i> Reactivar';
  $('nombreArchivo').textContent = nombreArchivo();
}

async function pintarTarjetas() {
  const rec = $('selRecurso').value;
  const [mes, todos] = await Promise.all([apiSer.resumen({ id_recurso: rec, periodo: periodo() }), apiSer.resumen({ id_recurso: rec })]);
  const admin = sesion.esAdmin() && recursoActual()?.estado !== 'FINALIZADA';
  $('tarjetasTipos').innerHTML = Object.entries(spec).filter(([n]) => !n.startsWith('_')).map(([n, t]) => `
    <article class="tarjeta ${mes.data[n] ? 'verde' : 'gris'}">
      <span class="formato">Registro tipo ${n}</span>
      <h3><i class="fas ${ICONOS[n]}"></i> ${esc(t.titulo)}</h3>
      <p><b class="num" style="font-size:1.4rem;color:#0f172a">${mes.data[n]}</b> en ${esc(periodo())} <span class="num">(${todos.data[n]} en total)</span></p>
      <div class="acciones">
        ${admin ? `<button class="btn btn-chico" data-registrar="${n}"><i class="fas fa-plus"></i> Registrar</button>` : ''}
        <a class="btn btn-sec btn-chico" href="/consultas?tipo=${n}&id_recurso=${encodeURIComponent(rec)}&periodo=${periodo()}"><i class="fas fa-list"></i> Ver</a>
      </div>
    </article>`).join('');
  $('lblRegistros').textContent = `· ${rec}`;
}

async function cargarRecursos() {
  const elegido = $('selRecurso').value;
  recursos = (await apiSer.recursos()).data;
  $('selRecurso').innerHTML = recursos.map((r) => `<option value="${esc(r.id_recurso)}">${esc(r.id_recurso)} · ${esc(r.descripcion || '')}${r.estado === 'FINALIZADA' ? ' (FINALIZADA)' : ''}</option>`).join('');
  if (elegido) $('selRecurso').value = elegido;
  refrescar();
}

function refrescar() {
  $('fechaCorte').value = corte();
  pintarKpis();
  pintarTarjetas().catch((e) => aviso(e.message, 'error'));
  $('resultadoValidacion').innerHTML = '';
}

function parametrosExportar() {
  return { id_recurso: $('selRecurso').value, fecha_corte: corte(), modo: $('modo').value };
}

async function validar() {
  const caja = $('resultadoValidacion');
  caja.innerHTML = '<p class="ayuda-linea">Validando…</p>';
  try {
    const { data } = await apiSer.validar(parametrosExportar());
    const conteo = Object.entries(data.registros).map(([t, n]) => `${esc(t)}: <b>${n}</b>`).join(' · ');
    const h = data.hallazgos;
    const agrupados = Object.entries(h.reduce((a, x) => { a[x.mensaje] = (a[x.mensaje] || 0) + 1; return a; }, {}));
    caja.innerHTML = `
      <div class="nota ${h.length ? 'alerta' : 'ok'}"><i class="fas ${h.length ? 'fa-exclamation-triangle' : 'fa-check-circle'}"></i><span>
        <b>${data.total_detalle}</b> registros de detalle (${esc(data.periodo)}). ${conteo}<br>
        ${h.length ? `<b>${h.length}</b> hallazgo(s): PISIS rechazaría estos registros. Corríjalos en <a href="/consultas?id_recurso=${encodeURIComponent($('selRecurso').value)}">Consultas</a>.` : 'Sin hallazgos: cumple las reglas revisadas del anexo.'}</span></div>
      ${agrupados.length ? `<div class="tabla-envoltura"><table class="tabla" style="min-width:0"><thead><tr><th>Hallazgo</th><th class="d">Registros</th></tr></thead>
        <tbody>${agrupados.slice(0, 30).map(([m, n]) => `<tr><td>${esc(m)}</td><td class="d num">${n}</td></tr>`).join('')}</tbody></table></div>` : ''}`;
  } catch (e) { caja.innerHTML = `<div class="nota error">${esc(e.message)}</div>`; }
}

async function alAccion(e) {
  const boton = e.target.closest('[data-accion], [data-registrar]');
  if (!boton) return;
  const rec = recursoActual();
  if (boton.dataset.registrar) {
    const r = await abrirFormulario(boton.dataset.registrar, { defectos: { id_recurso: rec?.id_recurso, nit_entidad: parametros.entidad_nit, periodo: periodo() } });
    if (r) { aviso(r.mensaje, 'exito'); r.advertencias.forEach((a) => aviso(a, 'alerta', 8000)); cargarRecursos(); }
    return;
  }
  const accion = boton.dataset.accion;
  try {
    if (accion === 'cargue') abrirCargue({ id_recurso: rec?.id_recurso, nit: parametros.entidad_nit, periodo: periodo() }, cargarRecursos);
    if (accion === 'plantilla') await apiSer.descargar('/plantilla.xlsx', {}, 'Plantilla_SER124DREC.xlsx');
    if (accion === 'validar') await validar();
    if (accion === 'txt') { await apiSer.descargar('/exportar.txt', parametrosExportar(), nombreArchivo()); validar(); }
    if (accion === 'excel') await apiSer.descargar('/exportar.xlsx', parametrosExportar(), nombreArchivo().replace('.txt', '.xlsx'));
    if (accion === 'nuevo-recurso') await nuevoRecurso();
    if (accion === 'estado-recurso' && rec) {
      const nuevo = rec.estado === 'FINALIZADA' ? 'ACTIVA' : 'FINALIZADA';
      if (await confirmar(nuevo === 'FINALIZADA' ? `Al finalizar ${rec.id_recurso} ya no se podrán agregar, editar ni eliminar sus registros.` : `¿Reactivar ${rec.id_recurso}?`,
        { titulo: 'Estado del recurso', boton: nuevo === 'FINALIZADA' ? 'Finalizar' : 'Reactivar' })) {
        aviso((await apiSer.estadoRecurso(rec.id_recurso, nuevo)).message, 'exito');
        cargarRecursos();
      }
    }
  } catch (err) { aviso(err.message, 'error'); }
}

async function nuevoRecurso() {
  const id = (prompt('ID Recurso (12 caracteres, tabla SERIDRecurso de SISPRO). Ej: ID2202623619') || '').trim().toUpperCase();
  if (!id) return;
  const descripcion = (prompt('Descripción (resolución de asignación):') || '').trim();
  aviso((await apiSer.crearRecurso({ id_recurso: id, descripcion })).message, 'exito');
  await cargarRecursos();
  $('selRecurso').value = id;
  refrescar();
}

async function iniciar() {
  if (!sesion.puedeGestionar()) { $('sinAcceso').classList.remove('oculto'); return; }
  $('contenido').classList.remove('oculto');
  document.querySelectorAll('.solo-admin').forEach((el) => el.classList.toggle('oculto', !sesion.esAdmin()));
  const hoy = new Date();
  $('selPeriodo').value = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`;
  try {
    const r = await apiSer.especificacion();
    spec = r.spec;
    parametros = r.parametros;
    await cargarRecursos();
  } catch (e) { aviso(e.message, 'error'); }
  $('selRecurso').addEventListener('change', refrescar);
  $('selPeriodo').addEventListener('change', refrescar);
  document.addEventListener('click', alAccion);
}

iniciar();
