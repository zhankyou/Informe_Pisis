// Tablero de inicio: cifras agregadas y gráficos (Chart.js). Sin datos personales ni montos.
import { pedir, sesion } from './comun/api.js';
import { esc } from './comun/ui.js';

const $ = (id) => document.getElementById(id);
const css = (v) => getComputedStyle(document.querySelector('.viz-root')).getPropertyValue(v).trim();
const num = (n) => Number(n || 0).toLocaleString('es-CO');
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const etiquetaMes = (m) => `${MESES[Number(m.slice(5, 7)) - 1]} ${m.slice(2, 4)}`;

function base(extra = {}) {
  return {
    responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
    plugins: { legend: { labels: { color: css('--texto-1'), usePointStyle: true, boxWidth: 8 } },
      tooltip: { callbacks: { label: (c) => ` ${c.dataset.label}: ${num(c.parsed[extra.indexAxis === 'y' ? 'x' : 'y'])}${extra.sufijo || ''}` } } },
    scales: (() => {
      const categorias = { grid: { display: false }, ticks: { color: css('--texto-2') }, stacked: !!extra.apilado };
      const valores = { grid: { color: css('--rejilla') }, ticks: { color: css('--texto-2'), callback: (v) => num(v) + (extra.sufijo || '') },
        beginAtZero: true, stacked: !!extra.apilado, max: extra.max };
      return extra.indexAxis === 'y' ? { x: valores, y: categorias } : { x: categorias, y: valores };
    })(),
    indexAxis: extra.indexAxis || 'x',
  };
}
const barra = (label, data, color) => ({ label, data, backgroundColor: color, borderRadius: 4, borderSkipped: 'start',
  borderColor: '#ffffff', borderWidth: 1, maxBarThickness: 36 });

function tablaAlt(id, encabezados, filas) {
  $(id).insertAdjacentHTML('beforeend', `<table class="tabla"><thead><tr>${encabezados.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead>
    <tbody>${filas.map((f) => `<tr>${f.map((v, i) => `<td class="${i ? 'd num' : ''}">${typeof v === 'number' ? num(v) : esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table>`);
}

function kpis(d) {
  const totalVac = Object.values(d.vacunacion.totales).reduce((a, b) => a + b, 0);
  const k = (clase, t, v, n) => `<div class="kpi ${clase}"><span>${t}</span><strong class="num">${v}</strong><small>${n}</small></div>`;
  $('kpis').innerHTML = [
    k('', 'Familias caracterizadas', num(d.epicollect_total.familias), 'Total base Epicollect 2024-2026'),
    k('', 'Personas caracterizadas', num(d.epicollect_total.personas), 'Total base Epicollect 2024-2026'),
    k('verde', 'Planes de cuidado familiares', num(d.planes_cuidado.familiares), '2024 y 2025'),
    k('verde', 'Planes de cuidado individuales', num(d.planes_cuidado.individuales), '2024 y 2025'),
    k('ambar', 'Vacunas registradas', num(totalVac), Object.entries(d.vacunacion.totales).map(([f, n]) => `${f}: ${num(n)}`).join(' · ')),
  ].join('');
}

function graficos(d) {
  const anios = Object.keys(d.caracterizacion);
  new Chart($('gCaracterizacion'), { type: 'bar', options: base(), data: { labels: anios, datasets: [
    barra('Familias', anios.map((a) => d.caracterizacion[a].familias), css('--series-1')),
    barra('Personas', anios.map((a) => d.caracterizacion[a].personas), css('--series-2'))] } });
  tablaAlt('tCaracterizacion', ['Año', 'Familias', 'Personas'], anios.map((a) => [a, d.caracterizacion[a].familias, d.caracterizacion[a].personas]));

  const meses = Object.keys(d.vacunacion.por_mes);
  const fuentes = Object.keys(d.vacunacion.totales);
  const colores = [css('--series-1'), css('--series-2'), css('--series-3')];
  new Chart($('gVacunasMes'), { type: 'bar', options: base({ apilado: true }), data: { labels: meses.map(etiquetaMes),
    datasets: fuentes.map((f, i) => barra(f, meses.map((m) => d.vacunacion.por_mes[m][f] || 0), colores[i])) } });
  tablaAlt('tVacunasMes', ['Mes', ...fuentes], meses.map((m) => [m, ...fuentes.map((f) => d.vacunacion.por_mes[m][f] || 0)]));

  const terr = d.territorios_2026;
  new Chart($('gTerritorios'), { type: 'bar', options: { ...base({ indexAxis: 'y' }), plugins: { legend: { display: false } } },
    data: { labels: terr.map((t) => t.territorio), datasets: [barra('Familias', terr.map((t) => t.familias), css('--series-1'))] } });
  tablaAlt('tTerritorios', ['Territorio', 'Familias'], terr.map((t) => [t.territorio, t.familias]));

  const res = d.financiero;
  new Chart($('gResoluciones'), { type: 'bar', options: base({ sufijo: '%', max: 100 }), data: { labels: res.map((r) => r.recurso),
    datasets: [barra('% contratado', res.map((r) => r.porcentaje_contratado), css('--series-1')),
      barra('% pagado', res.map((r) => r.porcentaje_pagado), css('--series-3'))] } });
  tablaAlt('tResoluciones', ['Resolución', '% contratado', '% pagado'], res.map((r) => [r.recurso, r.porcentaje_contratado, r.porcentaje_pagado]));
}

function operacion(o) {
  $('lblMes').textContent = `· ${o.mes}`;
  const pct = Math.round((o.territorios_con_indicadores / o.territorios_total) * 100);
  $('operacion').innerHTML = `
    <div class="kpi"><span>Actividades programadas</span><strong class="num">${num(o.actividades_mes)}</strong><small>Cronograma mensual</small></div>
    <div class="kpi"><span>Equipos con programación</span><strong class="num">${num(o.equipos_mes)}</strong><small>EBS en terreno este mes</small></div>
    <div class="kpi ambar"><span>Duplas de vacunación hoy</span><strong class="num">${num(o.duplas_hoy)}</strong><small>Cronograma diario</small></div>
    <div class="kpi verde"><span>Territorios con indicadores</span><strong class="num">${o.territorios_con_indicadores} de ${o.territorios_total}</strong>
      <div class="progreso" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100"><i style="width:${pct}%"></i></div></div>`;
}

function accesos() {
  const gestor = sesion.puedeGestionar();
  const items = [
    ['/cronograma', 'fa-calendar-alt', 'Cronograma EBS', 'Programación mensual, vacunación diaria y Anexo 2.', true],
    ['/indicadores_cobertura', 'fa-bullseye', 'Indicadores de cobertura', 'Cada territorio reporta sus indicadores del mes.', true],
    ['/informe', 'fa-chart-bar', 'Informe de entidades', 'Informe consolidado en PDF.', true],
    ['/formulario_acceso', 'fa-user-plus', 'Solicitud de acceso PISIS', 'Diligencie su solicitud de acceso.', true],
    ['/financiero', 'fa-coins', 'Financiero SER124DREC', 'Registro, cargue y archivo plano para PISIS.', gestor],
    ['/reportes', 'fa-download', 'Centro de reportes', 'Todos los formatos del Ministerio en un solo lugar.', gestor],
  ].filter((i) => i[4]);
  $('accesos').innerHTML = items.map(([url, icono, t, p]) => `<a class="tarjeta" href="${url}" style="text-decoration:none">
    <h3><i class="fas ${icono}" style="color:#004b87"></i> ${t}</h3><p>${p}</p></a>`).join('');
}

async function iniciar() {
  accesos();
  try {
    const { data } = await pedir('/api/tablero/resumen');
    if (!data || !data.caracterizacion) throw new Error('sin datos');
    $('actualizado').textContent = data.actualizado;
    kpis(data);
    operacion(data.operacion);
    if (window.Chart) graficos(data);
  } catch {
    $('kpis').innerHTML = '<div class="vacio" style="grid-column:1/-1"><i class="fas fa-chart-pie"></i>No fue posible cargar las cifras en este momento.</div>';
  }
}

iniciar();
