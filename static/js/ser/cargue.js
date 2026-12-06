// Cargue masivo SER124DREC: plantilla Excel (formato del Ministerio) o TXT → revisar → confirmar.
import { aviso, confirmar, esc, tablaResultadoCargue, zonaArchivo } from '../comun/ui.js';
import { apiSer } from './api.js';

let dlg = null;
let archivo = null;
let limpiar = () => {};
let contexto = {};
let alTerminar = () => {};

function crear() {
  dlg = document.createElement('dialog');
  dlg.innerHTML = `
    <div class="dlg-cab"><h2>Cargue masivo SER124DREC</h2>
      <button type="button" class="icono" data-cerrar aria-label="Cerrar"><i class="fas fa-times"></i></button></div>
    <div class="dlg-cuerpo">
      <ol class="pasos"><li class="actual">Descargue la plantilla o use su TXT</li><li>Elija el archivo</li><li>Revise</li><li>Confirme</li></ol>
      <div class="nota info" style="margin-top:12px"><i class="fas fa-shield-alt"></i><span>
        Se aceptan la <b>plantilla Excel</b> (mismas hojas y columnas de la herramienta del Ministerio) o un <b>TXT SER124DREC</b>.
        Primero se revisa; al confirmar solo entran registros <b>nuevos y válidos</b>. Lo que ya existe no se modifica.</span></div>
      <div class="rejilla" style="margin-bottom:12px">
        <div class="campo"><label>ID Recurso por defecto</label><input id="cgRecurso" readonly></div>
        <div class="campo"><label>NIT por defecto</label><input id="cgNit" readonly></div>
        <div class="campo"><label>Periodo de reporte</label><input id="cgPeriodo" type="month"></div>
      </div>
      <label class="zona-archivo" id="cgZona"><input type="file" id="cgArchivo" accept=".xlsx,.xlsm,.txt" hidden>
        <i class="fas fa-cloud-upload-alt fa-2x"></i><br><strong id="cgNombre">Arrastre aquí el Excel o el TXT, o haga clic para elegirlo</strong></label>
      <div id="cgResultado" style="margin-top:14px"></div>
    </div>
    <div class="dlg-pie">
      <button type="button" class="btn btn-sec" id="cgPlantilla"><i class="fas fa-download"></i> Plantilla</button>
      <button type="button" class="btn btn-sec" id="cgRevisar" disabled><i class="fas fa-search"></i> Revisar</button>
      <button type="button" class="btn btn-verde" id="cgConfirmar" disabled><i class="fas fa-check"></i> Confirmar cargue</button>
    </div>`;
  document.body.appendChild(dlg);
  dlg.addEventListener('click', (e) => { if (e.target.closest('[data-cerrar]')) dlg.close(); });
  const $ = (id) => dlg.querySelector(`#${id}`);
  limpiar = zonaArchivo($('cgZona'), $('cgArchivo'), $('cgNombre'), (f) => {
    archivo = f;
    $('cgRevisar').disabled = !f;
    $('cgConfirmar').disabled = true;
    $('cgResultado').innerHTML = '';
    paso(f ? 2 : 1);
  });
  $('cgPlantilla').addEventListener('click', () => apiSer.descargar('/plantilla.xlsx', {}, 'Plantilla_SER124DREC.xlsx').catch((e) => aviso(e.message, 'error')));
  $('cgRevisar').addEventListener('click', () => enviar('previsualizar'));
  $('cgConfirmar').addEventListener('click', async () => {
    if (await confirmar('Se guardarán solo los registros nuevos y válidos de la revisión. ¿Continuar?', { titulo: 'Confirmar cargue', boton: 'Cargar' })) enviar('confirmar');
  });
}

function paso(n) {
  dlg.querySelectorAll('.pasos li').forEach((li, i) => { li.className = i < n ? 'hecho' : (i === n ? 'actual' : ''); });
}

async function enviar(accion) {
  const $ = (id) => dlg.querySelector(`#${id}`);
  $('cgRevisar').disabled = $('cgConfirmar').disabled = true;
  try {
    const r = await apiSer.cargue(accion, archivo, { id_recurso: contexto.id_recurso, nit_entidad: contexto.nit, periodo: $('cgPeriodo').value });
    $('cgResultado').innerHTML = tablaResultadoCargue(r, accion === 'confirmar',
      [['tipo', 'Tipo'], ['titulo', 'Registro'], ['referencia', 'Referencia'], ['origen', 'Origen']]);
    $('cgConfirmar').disabled = accion === 'confirmar' || !r.resumen.nuevas;
    paso(accion === 'confirmar' ? 4 : 3);
    if (accion === 'confirmar') { aviso(r.message, 'exito'); alTerminar(); }
  } catch (e) {
    $('cgResultado').innerHTML = `<div class="nota error"><i class="fas fa-exclamation-circle"></i><span>${esc(e.message)}</span></div>`;
  } finally { $('cgRevisar').disabled = !archivo; }
}

export function abrirCargue(ctx, callback) {
  if (!dlg) crear();
  contexto = ctx;
  alTerminar = callback || (() => {});
  dlg.querySelector('#cgRecurso').value = ctx.id_recurso || '(el del archivo)';
  dlg.querySelector('#cgNit').value = ctx.nit || '';
  dlg.querySelector('#cgPeriodo').value = ctx.periodo || '';
  limpiar();
  dlg.showModal();
}
