// Punto de entrada de la vista: estado, filtros, eventos y recarga de datos.
import { api, sesion } from './api.js';
import { cargue } from './cargue.js';
import { formulario } from './formulario.js';
import { pintarKpis, pintarLista, pintarPaginacion } from './lista.js';
import { papelera } from './papelera.js';
import { activarCierreDialogos, aviso, confirmar, marcarCargando, retrasar } from '../comun/ui.js';

const $ = (id) => document.getElementById(id);
const estado = { pagina: 1, contratos: [], abiertas: new Set(), peticion: 0 };
const permisos = { eliminar: sesion.esAdmin() };

function filtros() {
  return { q: $('fTexto').value.trim(), documento: $('fDocumento').value.trim(), contrato: $('fContrato').value.trim(),
    estado: $('fEstado').value };
}
const hayFiltros = () => Object.entries(filtros()).some(([k, v]) => v && !(k === 'estado' && v === 'todos'));

function guardarFiltrosEnUrl() {
  const url = new URL(location.href);
  Object.entries({ ...filtros(), pagina: estado.pagina }).forEach(([k, v]) => {
    if (v && v !== 'todos' && !(k === 'pagina' && v === 1)) url.searchParams.set(k, v); else url.searchParams.delete(k);
  });
  history.replaceState(null, '', url);
}

function leerFiltrosDeUrl() {
  const p = new URLSearchParams(location.search);
  $('fTexto').value = p.get('q') || ''; $('fDocumento').value = p.get('documento') || '';
  $('fContrato').value = p.get('contrato') || ''; $('fEstado').value = p.get('estado') || 'todos';
  estado.pagina = Number(p.get('pagina')) || 1;
}

async function cargar() {
  const numero = ++estado.peticion;                // descarta respuestas viejas si se escribe rápido
  marcarCargando($('lista'), true);
  try {
    const r = await api.contratos({ ...filtros(), pagina: estado.pagina, tamano: $('tamano').value });
    if (numero !== estado.peticion) return;
    estado.contratos = r.data;
    estado.pagina = r.pagina;
    pintarKpis(r.totales);
    pintarLista(r.data, estado.abiertas, permisos, hayFiltros());
    pintarPaginacion(r, (p) => { estado.pagina = p; cargar(); window.scrollTo({ top: 0, behavior: 'smooth' }); });
    guardarFiltrosEnUrl();
  } catch (e) {
    if (e.status === 401 || e.status === 403) return mostrarSinAcceso(e.message);
    aviso(e.message, 'error');
  } finally { marcarCargando($('lista'), false); }
}
const cargarConRetraso = retrasar(() => { estado.pagina = 1; cargar(); }, 300);

function mostrarSinAcceso(mensaje) {
  $('contenido').classList.add('oculto');
  $('sinAcceso').classList.remove('oculto');
  if (mensaje) $('sinAccesoTexto').textContent = mensaje;
}

const contratoDe = (el) => estado.contratos.find((k) => k.clave === el.closest('[data-clave]')?.dataset.clave);

async function alClicEnLista(e) {
  const boton = e.target.closest('[data-accion]');
  if (!boton) return;
  const accion = boton.dataset.accion;
  const k = contratoDe(boton);
  if (accion !== 'alternar') e.stopPropagation();
  if (accion === 'alternar') {
    const tarjeta = boton.closest('.contrato');
    tarjeta.classList.toggle('abierto');
    boton.setAttribute('aria-expanded', tarjeta.classList.contains('abierto'));
    if (tarjeta.classList.contains('abierto')) estado.abiertas.add(k.clave); else estado.abiertas.delete(k.clave);
  } else if (accion === 'agregar') formulario.nueva(k.numero_documento, k.contrato);
  else if (accion === 'editar-contrato') formulario.editarContrato(k);
  else if (accion === 'editar-cuenta') formulario.editarCuenta(k.cuentas.find((c) => String(c.id) === boton.dataset.id), k);
  else if (accion === 'excel-contrato') descargarInforme({ documento: k.numero_documento, contrato: k.contrato });
  else if (accion === 'eliminar') {
    const c = k.cuentas.find((x) => String(x.id) === boton.dataset.id);
    if (!(await confirmar(`La cuenta N° ${c.cuenta} del contrato ${k.contrato} irá a la papelera. Podrá restaurarla después.`,
      { titulo: 'Enviar a la papelera', boton: 'Enviar a papelera' }))) return;
    try { aviso((await api.eliminarCuenta(c.id)).message, 'exito'); cargar(); } catch (err) { aviso(err.message, 'error'); }
  }
}

async function descargarInforme(extra = {}) {
  aviso('Generando el informe Excel…');
  try { await api.descargar('/informe.xlsx', { ...filtros(), ...extra }, 'Informe_Pagos.xlsx'); }
  catch (e) { aviso(e.message, 'error'); }
}

function alAccionGeneral(e) {
  const accion = e.target.closest('[data-accion]')?.dataset.accion;
  if (accion === 'nueva') formulario.nueva();
  else if (accion === 'informe') descargarInforme();
  else if (accion === 'cargue') cargue.abrir();
  else if (accion === 'papelera') papelera.abrir();
  else if (accion === 'plantilla') api.descargar('/plantilla.xlsx', {}, 'Plantilla_Cargue_Pagos.xlsx').catch((err) => aviso(err.message, 'error'));
  else if (accion === 'limpiar') {
    ['fTexto', 'fDocumento', 'fContrato'].forEach((id) => { $(id).value = ''; });
    $('fEstado').value = 'todos'; estado.pagina = 1; cargar();
  }
}

function iniciar() {
  if (!sesion.token()) return mostrarSinAcceso();
  if (!sesion.puedeGestionar()) return mostrarSinAcceso('Su rol no tiene acceso al seguimiento de pagos. Solicítelo al administrador.');
  $('contenido').classList.remove('oculto');
  document.querySelectorAll('.solo-admin').forEach((el) => el.classList.toggle('oculto', !sesion.esAdmin()));

  activarCierreDialogos();
  formulario.iniciar((contrato) => { if (contrato) estado.abiertas.add(contrato.clave); cargar(); });
  cargue.iniciar(cargar);
  papelera.iniciar(cargar);

  leerFiltrosDeUrl();
  ['fTexto', 'fDocumento', 'fContrato'].forEach((id) => $(id).addEventListener('input', cargarConRetraso));
  $('fEstado').addEventListener('change', () => { estado.pagina = 1; cargar(); });
  $('tamano').addEventListener('change', () => { estado.pagina = 1; cargar(); });
  $('lista').addEventListener('click', alClicEnLista);
  $('lista').addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.matches('.contrato-cab')) { e.preventDefault(); e.target.click(); }
  });
  document.addEventListener('click', (e) => { if (!e.target.closest('#lista')) alAccionGeneral(e); });
  cargar();
}

iniciar();
