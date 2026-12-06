// Cargue masivo: elegir archivo → revisar (no guarda) → confirmar (solo cuentas nuevas).
import { api } from './api.js';
import { aviso, confirmar, esc } from '../comun/ui.js';

const $ = (id) => document.getElementById(id);
let archivo = null;
let alTerminar = () => {};

function elegir(f) {
  archivo = f || null;
  $('nombreArchivo').textContent = archivo ? archivo.name : 'Arrastre aquí la plantilla o haga clic para elegirla';
  $('btnRevisar').disabled = !archivo;
  $('btnConfirmar').disabled = true;
  $('resultadoCargue').innerHTML = '';
}

function pintar({ resumen, filas }, confirmado) {
  const titulo = confirmado ? 'Resultado del cargue' : 'Revisión (todavía no se ha guardado nada)';
  const tipo = resumen.errores ? 'alerta' : 'ok';
  const visibles = filas.slice(0, 300);
  $('resultadoCargue').innerHTML = `
    <div class="nota ${tipo}"><i class="fas fa-clipboard-check"></i><span><b>${titulo}:</b>
      ${resumen.nuevas} ${confirmado ? 'cargadas' : 'nuevas'} · ${resumen.duplicadas} duplicadas (se omiten) · ${resumen.errores} con error</span></div>
    <div class="tabla-envoltura" style="max-height:340px;overflow:auto"><table class="cuentas">
      <thead><tr><th>Fila</th><th>Estado</th><th>Documento</th><th>Contrato</th><th>Cuenta</th><th class="d">Pago real</th><th>Detalle</th></tr></thead>
      <tbody>${visibles.map((f) => `<tr>
        <td>${f.fila}</td><td><span class="estado-fila ${esc(f.estado)}">${esc(f.estado)}</span></td>
        <td>${esc(f.numero_documento)}</td><td>${esc(f.contrato)}</td><td>${esc(f.cuenta)}</td>
        <td class="d num">${esc(f.pago_real)}</td>
        <td>${esc(f.mensaje)}</td></tr>`).join('')}</tbody>
    </table></div>
    ${filas.length > visibles.length ? `<p class="ayuda">Se muestran las primeras ${visibles.length} de ${filas.length} filas.</p>` : ''}`;
  $('btnConfirmar').disabled = confirmado || !resumen.nuevas;
}

async function revisar() {
  $('btnRevisar').disabled = true;
  try { pintar(await api.revisarCargue(archivo), false); }
  catch (e) { $('resultadoCargue').innerHTML = `<div class="nota error"><i class="fas fa-exclamation-circle"></i><span>${esc(e.message)}</span></div>`; }
  finally { $('btnRevisar').disabled = !archivo; }
}

async function confirmarCargue() {
  if (!(await confirmar('Se guardarán solo las cuentas nuevas de la revisión. ¿Continuar?', { titulo: 'Confirmar cargue', boton: 'Cargar' }))) return;
  $('btnConfirmar').disabled = true;
  try {
    const r = await api.confirmarCargue(archivo);
    pintar(r, true);
    aviso(r.message, 'exito');
    alTerminar();
  } catch (e) { aviso(e.message, 'error'); $('btnConfirmar').disabled = false; }
}

export const cargue = {
  iniciar(callback) {
    alTerminar = callback;
    const zona = $('zonaArchivo');
    $('archivoCargue').addEventListener('change', (e) => elegir(e.target.files[0]));
    zona.addEventListener('dragover', (e) => { e.preventDefault(); zona.classList.add('sobre'); });
    zona.addEventListener('dragleave', () => zona.classList.remove('sobre'));
    zona.addEventListener('drop', (e) => { e.preventDefault(); zona.classList.remove('sobre'); elegir(e.dataTransfer.files[0]); });
    $('btnRevisar').addEventListener('click', revisar);
    $('btnConfirmar').addEventListener('click', confirmarCargue);
  },
  abrir() { $('archivoCargue').value = ''; elegir(null); $('dlgCargue').showModal(); },
};
