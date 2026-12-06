// Centro de reportes: catálogo de descargas de todas las páginas (formatos del Ministerio y de gestión).
import { descargar, pedir, sesion } from './comun/api.js';
import { aviso, esc } from './comun/ui.js';
import { finDeMes } from './ser/api.js';

const $ = (id) => document.getElementById(id);
const rec = () => $('pRecurso').value;
const mes = () => $('pMes').value;

// [clave, título, descripción, formato, página de origen, color, función(params) → [ruta, params, nombre]]
const GRUPOS = [
  ['Formatos del Ministerio (PyP · Equipos Básicos de Salud)', [
    ['item13', 'Item 13 · Ejecución financiera V3', 'Relación de contratación: contratista, perfil, contrato, objeto, concepto de giro, fechas, valor y valor pagado.',
      'Excel', '/consultas', '', () => ['/api/reportes/item13.xlsx', { id_recurso: rec() }, 'Item13.xlsx']],
    ['anexo3', 'Anexo 3 · Ejecución financiera-técnica PISIS V2', 'Cuatro hojas: contratación, reporte financiero, indicadores técnicos 2023 y 2024-2025 (con los valores del mes).',
      'Excel · 4 hojas', '/financiero', '', () => ['/api/reportes/anexo3.xlsx', { id_recurso: rec(), mes: mes() }, 'Anexo3.xlsx']],
    ['anexo2', 'Anexo 2 · Cronograma de despliegue territorial EBS', 'Semanas del año por equipo con las fases: incorporación, planeación, contratación, operación y fin.',
      'Excel', '/cronograma', '', () => ['/api/cronograma/anexo2.xlsx', { anio: $('pAnio').value }, 'Anexo2.xlsx']],
    ['txt', 'SER124DREC · Archivo plano para PISIS', 'Archivo TXT del mes con el nombre oficial de 48 caracteres (registros tipo 1 a 7).',
      'TXT', '/financiero', 'verde', () => ['/api/ser124drec/exportar.txt', { id_recurso: rec(), fecha_corte: finDeMes(mes()), modo: 'periodo' }, 'SER124DREC.txt']],
    ['serxlsx', 'SER124DREC · Excel de validación', 'Mismas hojas de la herramienta del Ministerio, con una hoja de hallazgos para corregir antes de cargar.',
      'Excel', '/consultas', 'verde', () => ['/api/ser124drec/exportar.xlsx', { id_recurso: rec(), fecha_corte: finDeMes(mes()), modo: 'periodo' }, 'SER124DREC.xlsx']],
  ]],
  ['Reportes de gestión', [
    ['pagos', 'Informe de seguimiento de pagos', 'Monto total del contrato, total pagado, no cobrado e historial de cada cuenta.',
      'Excel', '/seguimiento_pagos', 'ambar', () => ['/api/v1/pagos/informe.xlsx', {}, 'Informe_Pagos.xlsx']],
    ['ponderacion', 'Matriz de ponderación (todos los perfiles)', 'Resumen por cuenta, detalle por ítem y totales por perfil.',
      'Excel · 3 hojas', '/ponderacion', 'ambar', () => ['/api/ponderacion_reporte/excel', {}, 'Ponderacion.xlsx']],
    ['indicadores', 'Indicadores del mes', 'Componentes, cobertura consolidada y resultado por territorio.',
      'Excel · 4 hojas', '/indicadores_cobertura', 'ambar', () => ['/api/indicadores/reporte.xlsx', { mes: mes() }, 'Indicadores.xlsx']],
    ['cronopdf', 'Cronograma mensual (PDF)', 'Programación de los equipos del mes elegido.',
      'PDF', '/cronograma', 'gris', () => ['/api/cronograma/mensual/pdf', { mes: mes() }, 'Cronograma.pdf']],
  ]],
];

function pintar() {
  $('grupos').innerHTML = GRUPOS.map(([titulo, items]) => `<section class="panel"><h2>${esc(titulo)}</h2><div class="tarjetas">
    ${items.map(([clave, t, d, formato, origen, color]) => `<article class="tarjeta ${color}">
      <span class="formato">${esc(formato)}</span><h3>${esc(t)}</h3><p>${esc(d)}</p>
      <div class="acciones"><button class="btn btn-chico" data-reporte="${clave}"><i class="fas fa-download"></i> Descargar</button>
        <a class="btn btn-sec btn-chico" href="${origen}">Ir a la página</a></div></article>`).join('')}</div></section>`).join('');
}

async function entidad() {
  const { data, etiquetas } = await pedir('/api/reportes/parametros');
  const admin = sesion.esAdmin();
  $('camposEntidad').innerHTML = Object.entries(etiquetas).map(([k, t]) =>
    `<div class="campo"><label>${esc(t)}</label><input name="${k}" value="${esc(data[k] || '')}" ${admin ? '' : 'readonly'}></div>`).join('');
  document.querySelectorAll('.solo-admin').forEach((el) => el.classList.toggle('oculto', !admin));
  document.querySelectorAll('.solo-coord').forEach((el) => el.classList.toggle('oculto', admin));
}

async function alClic(e) {
  const b = e.target.closest('[data-reporte]');
  if (!b) return;
  if (!rec() && !['pagos', 'ponderacion', 'anexo2', 'indicadores', 'cronopdf'].includes(b.dataset.reporte)) return aviso('Elija la resolución (ID Recurso).', 'alerta');
  const item = GRUPOS.flatMap(([, i]) => i).find((i) => i[0] === b.dataset.reporte);
  const [ruta, params, nombre] = item ? item[6]() : ['/api/reportes/paquete.zip', { id_recurso: rec(), mes: mes() }, 'Reportes.zip'];
  b.disabled = true;
  const original = b.innerHTML;
  b.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generando…';
  try { await descargar(ruta, params, nombre); aviso('Descarga lista.', 'exito', 2500); }
  catch (err) { aviso(err.message, 'error'); }
  finally { b.disabled = false; b.innerHTML = original; }
}

async function iniciar() {
  if (!sesion.puedeGestionar()) { $('sinAcceso').classList.remove('oculto'); return; }
  $('contenido').classList.remove('oculto');
  const hoy = new Date();
  $('pMes').value = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`;
  $('pAnio').value = hoy.getFullYear();
  pintar();
  const recursos = (await pedir('/api/recursos')).data;
  $('pRecurso').innerHTML = recursos.map((r) => `<option value="${esc(r.id_recurso)}">${esc(r.id_recurso)} · ${esc(r.descripcion || '')}</option>`).join('');
  await entidad();
  document.addEventListener('click', alClic);
  $('formEntidad').addEventListener('submit', async (e) => {
    e.preventDefault();
    try { aviso((await pedir('/api/reportes/parametros', { metodo: 'PUT', json: Object.fromEntries(new FormData(e.target)) })).message, 'exito'); }
    catch (err) { aviso([err.message, ...(err.datos?.errores || [])].join(' '), 'error'); }
  });
}

iniciar().catch((e) => aviso(e.message, 'error'));
