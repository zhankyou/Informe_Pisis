// Cronograma: importar Excel, copiar un mes, fases de despliegue EBS y descarga del Anexo 2.
import { descargar, formData, pedir, sesion } from './comun/api.js';
import { aviso, confirmar, esc, tablaResultadoCargue, zonaArchivo } from './comun/ui.js';

const $ = (id) => document.getElementById(id);
const B = '/api/cronograma';
const COLORES = { INCORPORACION: '#B4A7D6', PLANEACION: '#FFFF00', CONTRATACION: '#00B0F0', OPERACION: '#92D050', FIN: '#FF0000' };
let dlg = null;
let archivo = null;
let limpiar = () => {};

const mesFiltro = () => $('filtro-mes')?.value || '';
const recargarMensual = () => (typeof window.cargarMensual === 'function' ? window.cargarMensual() : null);

function dialogoImportar() {
  dlg = document.createElement('dialog');
  dlg.innerHTML = `<div class="dlg-cab"><h2>Importar programación desde Excel</h2>
      <button type="button" class="icono" data-cerrar aria-label="Cerrar"><i class="fas fa-times"></i></button></div>
    <div class="dlg-cuerpo">
      <div class="nota info"><i class="fas fa-info-circle"></i><span>Sirve para diligenciar rápido meses anteriores o completos.
        Columnas: <b>fecha, equipo, territorio, actividad, hora_inicio, hora_fin</b>. Primero se revisa; lo que ya exista (mismo equipo, fecha y actividad) se omite.</span></div>
      <label class="zona-archivo" id="imZona"><input type="file" id="imArchivo" accept=".xlsx,.xls,.csv" hidden>
        <i class="fas fa-cloud-upload-alt fa-2x"></i><br><strong id="imNombre">Arrastre aquí el Excel o haga clic para elegirlo</strong></label>
      <div id="imResultado" style="margin-top:14px"></div></div>
    <div class="dlg-pie"><button type="button" class="btn btn-sec" id="imPlantilla"><i class="fas fa-download"></i> Plantilla</button>
      <button type="button" class="btn btn-sec" id="imRevisar" disabled><i class="fas fa-search"></i> Revisar</button>
      <button type="button" class="btn btn-verde" id="imConfirmar" disabled><i class="fas fa-check"></i> Confirmar</button></div>`;
  document.body.appendChild(dlg);
  dlg.addEventListener('click', (e) => { if (e.target.closest('[data-cerrar]')) dlg.close(); });
  limpiar = zonaArchivo($('imZona'), $('imArchivo'), $('imNombre'), (f) => {
    archivo = f; $('imRevisar').disabled = !f; $('imConfirmar').disabled = true; $('imResultado').innerHTML = '';
  });
  $('imPlantilla').addEventListener('click', () => descargar(`${B}/plantilla.xlsx`, {}, 'Plantilla_Cronograma.xlsx').catch((e) => aviso(e.message, 'error')));
  $('imRevisar').addEventListener('click', () => importar('previsualizar'));
  $('imConfirmar').addEventListener('click', async () => {
    if (await confirmar('Se guardarán solo las actividades nuevas. ¿Continuar?', { titulo: 'Importar', boton: 'Importar' })) importar('confirmar');
  });
}

async function importar(accion) {
  $('imRevisar').disabled = $('imConfirmar').disabled = true;
  try {
    const r = await pedir(`${B}/importar/${accion}`, { metodo: 'POST', formulario: formData(archivo) });
    $('imResultado').innerHTML = tablaResultadoCargue(r, accion === 'confirmar', [['fila', 'Fila'], ['fecha', 'Fecha'], ['equipo', 'Equipo'], ['actividad', 'Actividad']]);
    $('imConfirmar').disabled = accion === 'confirmar' || !r.resumen.nuevas;
    if (accion === 'confirmar') { aviso(r.message, 'exito'); recargarMensual(); }
  } catch (e) { $('imResultado').innerHTML = `<div class="nota error">${esc(e.message)}</div>`; }
  finally { $('imRevisar').disabled = !archivo; }
}

async function copiarMes() {
  const destino = mesFiltro();
  if (!destino) return aviso('Elija primero el mes de destino en «Mes Operativo».', 'alerta');
  const [a, m] = destino.split('-').map(Number);
  const anterior = new Date(a, m - 2, 1);
  const sugerido = `${anterior.getFullYear()}-${String(anterior.getMonth() + 1).padStart(2, '0')}`;
  const origen = (prompt(`¿Desde qué mes copiar a ${destino}? (AAAA-MM)`, sugerido) || '').trim();
  if (!origen) return;
  try {
    const r = await pedir(`${B}/copiar_mes`, { metodo: 'POST', json: { origen, destino } });
    aviso(r.message, 'exito');
    recargarMensual();
  } catch (e) { aviso(e.message, 'error'); }
}

async function cargarFases() {
  try {
    const r = await pedir(`${B}/despliegue`);
    $('faseEquipos').innerHTML = r.equipos.map((e) => `<option>${esc(e)}</option>`).join('');
    $('faseTipo').innerHTML = Object.entries(r.fases).map(([k, t]) => `<option value="${k}">${esc(t)}</option>`).join('');
    $('leyendaFases').innerHTML = 'Convenciones: ' + Object.entries(r.fases).map(([k, t]) =>
      `<span style="display:inline-flex;align-items:center;gap:4px;margin-right:10px"><i style="width:14px;height:14px;background:${COLORES[k]};border:1px solid #999;display:inline-block"></i>${esc(t)}</span>`).join('');
    $('tablaFases').innerHTML = r.data.length ? r.data.map((f) => `<tr><td>${esc(f.equipo)}</td>
      <td><span style="display:inline-block;width:10px;height:10px;background:${COLORES[f.fase]};margin-right:6px"></span>${esc(r.fases[f.fase] || f.fase)}</td>
      <td>${esc(f.fecha_inicio)}</td><td>${esc(f.fecha_fin)}</td><td>${esc(f.observaciones || '')}</td>
      <td><button class="icono peligro" data-borrar-fase="${f.id}" aria-label="Eliminar fase"><i class="fas fa-trash-alt"></i></button></td></tr>`).join('')
      : '<tr><td colspan="6">Aún no hay fases registradas. Se usará la programación mensual para marcar la operación.</td></tr>';
  } catch (e) { aviso(e.message, 'error'); }
}

async function guardarFase(e) {
  e.preventDefault();
  const equipos = [...$('faseEquipos').selectedOptions].map((o) => o.value);
  if ($('faseOtro').value.trim()) equipos.push($('faseOtro').value.trim());
  if (!equipos.length) return aviso('Elija al menos un equipo.', 'alerta');
  try {
    const r = await pedir(`${B}/despliegue`, { metodo: 'POST', json: { equipo: equipos[0], equipos, fase: $('faseTipo').value,
      fecha_inicio: $('faseInicio').value, fecha_fin: $('faseFin').value, observaciones: $('faseObs').value } });
    aviso(r.message, 'exito');
    $('faseOtro').value = '';
    cargarFases();
  } catch (err) { aviso(err.message, 'error'); }
}

document.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-herramienta], [data-borrar-fase]');
  if (!b) return;
  if (b.dataset.borrarFase) {
    if (await confirmar('¿Eliminar esta fase?', { titulo: 'Despliegue EBS', boton: 'Eliminar' })) {
      try { await pedir(`${B}/despliegue/${b.dataset.borrarFase}`, { metodo: 'DELETE' }); cargarFases(); } catch (err) { aviso(err.message, 'error'); }
    }
    return;
  }
  const h = b.dataset.herramienta;
  if (h === 'importar') { if (!dlg) dialogoImportar(); limpiar(); dlg.showModal(); }
  if (h === 'copiar') copiarMes();
  if (h === 'anexo2') descargar(`${B}/anexo2.xlsx`, { anio: $('anioAnexo2').value, resolucion: $('resAnexo2').value }, 'Anexo2.xlsx').catch((err) => aviso(err.message, 'error'));
});

if (sesion.puedeGestionar()) {
  document.querySelectorAll('.solo-gestor').forEach((el) => { el.style.display = ''; });
  $('anioAnexo2').value = new Date().getFullYear();
  $('formFase').addEventListener('submit', guardarFase);
  cargarFases();
}
