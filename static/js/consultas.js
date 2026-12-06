// Consultas SER124DREC: registros por tipo, validación en pantalla, edición, papelera y descargas.
import { descargar } from './comun/api.js';
import { sesion } from './comun/api.js';
import { activarCierreDialogos, aviso, confirmar, esc, moneda, retrasar } from './comun/ui.js';
import { apiSer, finDeMes } from './ser/api.js';
import { abrirFormulario } from './ser/formulario.js';

const $ = (id) => document.getElementById(id);
const POR_PAGINA = 50;
const estado = { tipo: '3', filas: [], pagina: 1, hallazgos: new Map() };
let spec = {};

const params = () => ({ id_recurso: $('fRecurso').value, periodo: $('fPeriodo').value, q: $('fTexto').value.trim() });

function celda(c, v) {
  if (v == null || v === '') return '<td class="vacio-celda" style="color:#cbd5e1">—</td>';
  if (c.tipo === 'D') return `<td class="d num">${c.columna.startsWith('porcentaje') ? esc(v) : moneda(v)}</td>`;
  const texto = String(v);
  const opc = c.opciones?.[texto];
  return `<td title="${esc(opc || texto)}">${esc(texto.length > 60 ? `${texto.slice(0, 60)}…` : texto)}</td>`;
}

function pintarTabla() {
  const t = spec[estado.tipo];
  let filas = estado.filas;
  if ($('fErrores').checked) filas = filas.filter((f) => estado.hallazgos.has(f.id));
  const total = filas.length;
  const paginas = Math.max(Math.ceil(total / POR_PAGINA), 1);
  estado.pagina = Math.min(estado.pagina, paginas);
  const vista = filas.slice((estado.pagina - 1) * POR_PAGINA, estado.pagina * POR_PAGINA);
  const columnas = t.campos.slice(2);
  const admin = sesion.esAdmin();
  $('tablaCaja').innerHTML = total ? `<table class="tabla compacta"><thead><tr><th></th><th>Periodo</th>
      ${columnas.map((c) => `<th title="${esc(c.etiqueta)}">${esc(c.etiqueta.length > 28 ? `${c.etiqueta.slice(0, 28)}…` : c.etiqueta)}</th>`).join('')}</tr></thead>
    <tbody>${vista.map((f) => {
      const hall = estado.hallazgos.get(f.id);
      return `<tr ${hall ? 'style="background:#fff7ed"' : ''}>
        <td style="white-space:nowrap">${admin ? `<button class="icono" data-editar="${f.id}" title="Corregir" aria-label="Corregir registro"><i class="fas fa-pen"></i></button>
          <button class="icono peligro" data-eliminar="${f.id}" title="Enviar a papelera" aria-label="Eliminar registro"><i class="fas fa-trash-alt"></i></button>` : ''}
          ${hall ? `<span class="estado pendiente" title="${esc(hall.join(' · '))}">revisar</span>` : '<span class="estado ok">ok</span>'}</td>
        <td>${esc(f.periodo || '')}</td>${columnas.map((c) => celda(c, f[c.columna])).join('')}</tr>`;
    }).join('')}</tbody></table>`
    : '<div class="vacio"><i class="fas fa-folder-open"></i>No hay registros con estos filtros.</div>';
  $('infoPagina').textContent = `${total} registro(s)${$('fErrores').checked ? ' con hallazgos' : ''} · página ${estado.pagina} de ${paginas}`;
  $('paginas').innerHTML = paginas > 1 ? `<button data-pag="${estado.pagina - 1}" ${estado.pagina === 1 ? 'disabled' : ''} aria-label="Anterior"><i class="fas fa-chevron-left"></i></button>
    <button class="activa">${estado.pagina}</button>
    <button data-pag="${estado.pagina + 1}" ${estado.pagina === paginas ? 'disabled' : ''} aria-label="Siguiente"><i class="fas fa-chevron-right"></i></button>` : '';
}

async function pintarPestanas() {
  const r = await apiSer.resumen({ id_recurso: $('fRecurso').value, periodo: $('fPeriodo').value });
  $('pestanas').innerHTML = Object.entries(spec).filter(([n]) => !n.startsWith('_')).map(([n, t]) =>
    `<button role="tab" data-tipo="${n}" aria-selected="${n === estado.tipo}">${n}. ${esc(t.titulo)}<span class="contador">${r.data[n]}</span></button>`).join('');
}

async function cargarHallazgos() {
  estado.hallazgos = new Map();
  if (!$('fRecurso').value) return;
  try {
    const per = $('fPeriodo').value;
    const { data } = await apiSer.validar({ id_recurso: $('fRecurso').value, fecha_corte: per ? finDeMes(per) : '', modo: per ? 'periodo' : 'todos' });
    data.hallazgos.filter((h) => h.tipo === estado.tipo && h.fila).forEach((h) => {
      estado.hallazgos.set(h.fila, [...(estado.hallazgos.get(h.fila) || []), h.mensaje]);
    });
  } catch { /* la validación es informativa */ }
}

async function cargar() {
  $('tablaCaja').innerHTML = '<p class="ayuda-linea" style="padding:16px">Cargando…</p>';
  try {
    const [r] = await Promise.all([apiSer.registros(spec[estado.tipo].clave, params()), pintarPestanas()]);
    estado.filas = r.data;
    await cargarHallazgos();
    pintarTabla();
    const url = new URL(location.href);
    Object.entries({ tipo: estado.tipo, ...params() }).forEach(([k, v]) => (v ? url.searchParams.set(k, v) : url.searchParams.delete(k)));
    history.replaceState(null, '', url);
  } catch (e) { aviso(e.message, 'error'); }
}
const cargarRetrasado = retrasar(() => { estado.pagina = 1; cargar(); }, 350);

async function papelera() {
  const caja = $('contenidoPapelera');
  $('dlgPapelera').showModal();
  caja.innerHTML = '<p class="ayuda-linea">Cargando…</p>';
  const { data } = await apiSer.papelera();
  caja.innerHTML = data.length ? `<div class="tabla-envoltura"><table class="tabla" style="min-width:0"><thead><tr><th>Eliminado</th><th>Por</th><th>Tabla</th><th>Referencia</th><th></th></tr></thead>
    <tbody>${data.map((p) => `<tr><td>${esc(p.eliminado_en)}</td><td>${esc(p.eliminado_por || '')}</td><td>${esc(p.tabla)}</td>
      <td>${esc(p.datos.num_contrato || p.datos.num_acto || p.datos.num_poliza || p.datos.id_recurso)}</td>
      <td><button class="btn btn-sec btn-chico" data-restaurar="${p.id}"><i class="fas fa-undo"></i> Restaurar</button></td></tr>`).join('')}</tbody></table></div>`
    : '<div class="vacio"><i class="fas fa-trash"></i>La papelera está vacía.</div>';
}

async function alClic(e) {
  const b = e.target.closest('button, [data-accion]');
  if (!b) return;
  const t = spec[estado.tipo];
  try {
    if (b.dataset.tipo) { estado.tipo = b.dataset.tipo; estado.pagina = 1; await cargar(); }
    else if (b.dataset.pag) { estado.pagina = Number(b.dataset.pag); pintarTabla(); }
    else if (b.dataset.editar) {
      const registro = estado.filas.find((f) => String(f.id) === b.dataset.editar);
      const r = await abrirFormulario(estado.tipo, { registro });
      if (r) { aviso(r.mensaje, 'exito'); cargar(); }
    } else if (b.dataset.eliminar) {
      if (await confirmar('El registro irá a la papelera. Podrá restaurarlo después.', { titulo: 'Enviar a la papelera', boton: 'Enviar' })) {
        aviso((await apiSer.eliminar(t.clave, b.dataset.eliminar)).message, 'exito');
        cargar();
      }
    } else if (b.dataset.restaurar) {
      aviso((await apiSer.restaurar(b.dataset.restaurar)).message, 'exito');
      papelera(); cargar();
    } else if (b.dataset.accion === 'excel') {
      if (!$('fRecurso').value) return aviso('Seleccione el ID Recurso.', 'alerta');
      const per = $('fPeriodo').value;
      await apiSer.descargar('/exportar.xlsx', { id_recurso: $('fRecurso').value, fecha_corte: per ? finDeMes(per) : '', modo: per ? 'periodo' : 'todos' }, 'SER124DREC.xlsx');
    } else if (b.dataset.accion === 'item13') {
      await descargar('/api/reportes/item13.xlsx', { id_recurso: $('fRecurso').value }, 'Item13.xlsx');
    } else if (b.dataset.accion === 'papelera') await papelera();
  } catch (err) { aviso(err.message, 'error'); }
}

async function iniciar() {
  if (!sesion.puedeGestionar()) { $('sinAcceso').classList.remove('oculto'); return; }
  $('contenido').classList.remove('oculto');
  document.querySelectorAll('.solo-admin').forEach((el) => el.classList.toggle('oculto', !sesion.esAdmin()));
  activarCierreDialogos();
  const url = new URLSearchParams(location.search);
  const r = await apiSer.especificacion();
  spec = r.spec;
  const recursos = (await apiSer.recursos()).data;
  $('fRecurso').innerHTML = `<option value="">Todos los recursos</option>${recursos.map((x) => `<option value="${esc(x.id_recurso)}">${esc(x.id_recurso)} · ${esc(x.descripcion || '')}</option>`).join('')}`;
  $('fRecurso').value = url.get('id_recurso') || recursos[0]?.id_recurso || '';
  $('fPeriodo').value = url.get('periodo') || '';
  $('fTexto').value = url.get('q') || '';
  estado.tipo = spec[url.get('tipo')] ? url.get('tipo') : '3';
  ['fRecurso', 'fPeriodo'].forEach((id) => $(id).addEventListener('change', () => { estado.pagina = 1; cargar(); }));
  $('fTexto').addEventListener('input', cargarRetrasado);
  $('fErrores').addEventListener('change', () => { estado.pagina = 1; pintarTabla(); });
  document.addEventListener('click', alClic);
  cargar();
}

iniciar().catch((e) => aviso(e.message, 'error'));
