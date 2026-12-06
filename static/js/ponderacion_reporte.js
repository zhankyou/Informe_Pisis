// Ponderación: resumen del perfil (indicadores) y reportes Excel por perfil o generales.
import { descargar, pedir } from './comun/api.js';
import { aviso, moneda, porcentaje } from './comun/ui.js';

const categoria = () => (typeof categoriaActual !== 'undefined' ? categoriaActual : ''); // eslint-disable-line no-undef
const busqueda = () => (document.getElementById('busqueda')?.value || '').trim();

async function resumen() {
  try {
    const { data } = await pedir('/api/ponderacion_reporte/resumen', { params: { categoria: categoria(), q: busqueda() } });
    const k = (clase, t, v, n) => `<div class="kpi ${clase}"><span>${t}</span><strong class="num">${v}</strong><small>${n}</small></div>`;
    document.getElementById('pondKpis').innerHTML = [
      k('', 'Registros del perfil', data.registros, categoria().replace('_', ' ')),
      k('', 'Valor mensual contratado', moneda(data.valor_contrato), 'Suma de los registros'),
      k('verde', 'Valor a cobrar', moneda(data.valor_cobrar), 'Según la ejecución ponderada'),
      k(data.cumplimiento >= 90 ? 'verde' : 'ambar', 'Cumplimiento promedio', porcentaje(data.cumplimiento), 'Valor a cobrar ÷ valor mensual'),
    ].join('');
  } catch { /* el resumen es informativo; si no hay sesión no se muestra */ }
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-pond]');
  if (b) {
    const todas = b.dataset.pond === 'excel-todas';
    descargar('/api/ponderacion_reporte/excel', { categoria: todas ? '' : categoria(), q: todas ? '' : busqueda() }, 'Reporte_Ponderacion.xlsx')
      .catch((err) => aviso(err.message, 'error'));
  }
  if (e.target.closest('.tab-btn')) setTimeout(resumen, 50);
});
document.addEventListener('submit', () => setTimeout(resumen, 800));
document.getElementById('busqueda')?.addEventListener('keyup', (e) => { if (e.key === 'Enter') resumen(); });
resumen();
