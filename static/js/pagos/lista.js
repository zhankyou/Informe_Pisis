// Pintado de indicadores, tarjetas de contrato (con su historial) y paginación.
import { esc, fecha, moneda, porcentaje, urlSegura } from '../comun/ui.js';

export function pintarKpis(t = {}) {
  const kpi = (clase, titulo, valor, nota = '') =>
    `<div class="kpi ${clase}"><span>${titulo}</span><strong class="num">${valor}</strong>${nota ? `<small>${nota}</small>` : ''}</div>`;
  document.getElementById('kpis').innerHTML = [
    kpi('', 'Contratos', t.contratos ?? 0, `${t.contratos_cerrados ?? 0} cerrados`),
    kpi('', 'Monto total contratado', moneda(t.monto_total_contrato), 'Valor inicial + adiciones'),
    kpi('verde', 'Monto total pagado', moneda(t.monto_total_pagado), `${porcentaje(t.porcentaje_ejecucion)} ejecutado`),
    kpi('rojo', 'Monto no cobrado', moneda(t.monto_no_cobrado), 'Esperado − pagado en cuentas'),
    kpi('ambar', 'Saldo sin ejecutar', moneda(t.saldo_sin_ejecutar), 'Monto total − pagado'),
    kpi('gris', 'Cuentas pendientes', t.cuentas_pendientes ?? 0, `${t.cuentas_registradas ?? 0} registradas`),
  ].join('');
}

const ESTADO_EGRESO = {
  'SIN EGRESO': ['chip sin-egreso', 'Sin egreso', 'Falta registrar el N° de egreso de Tesorería'],
  REPETIDO: ['chip repetido', 'Repetido', 'Este N° de egreso también está en otra cuenta activa'],
};

function celdaEgreso(c) {
  const marca = ESTADO_EGRESO[c.estado_egreso];
  return `<b class="egreso">${esc(c.numero_egreso || '—')}</b>${marca ? ` <span class="${marca[0]}" title="${marca[2]}">${marca[1]}</span>` : ''}`;
}

function lineaEgresos(r) {
  const lista = (r.egresos || []).map(esc).join(' · ') || 'sin registrar';
  const avisos = [r.cuentas_sin_egreso ? `<span class="chip sin-egreso">${r.cuentas_sin_egreso} sin egreso</span>` : '',
    r.egresos_repetidos ? `<span class="chip repetido">${r.egresos_repetidos} repetido(s)</span>` : ''].join(' ');
  return `<div class="contrato-egresos"><i class="fas fa-receipt"></i> <b>Egresos:</b> <span class="num">${lista}</span> ${avisos}</div>`;
}

function filaCuenta(c, puedeEliminar) {
  const borrar = puedeEliminar
    ? `<button class="icono peligro" data-accion="eliminar" data-id="${c.id}" title="Enviar a la papelera" aria-label="Eliminar cuenta ${esc(c.cuenta)}"><i class="fas fa-trash-alt"></i></button>` : '';
  return `<tr>
    <td><span class="n-cuenta">${esc(c.cuenta)}</span></td>
    <td>${celdaEgreso(c)}</td>
    <td>${fecha(c.fecha_registro)}</td>
    <td class="d num">${moneda(c.pago_mensual)}</td>
    <td class="d num verde"><b>${moneda(c.pago_real)}</b></td>
    <td class="d num ${c.no_cobrado > 0 ? 'rojo' : ''}">${moneda(c.no_cobrado)}</td>
    <td class="d num">${moneda(c.pagado_acumulado)}</td>
    <td class="d num">${moneda(c.saldo_contrato)}</td>
    <td>${c.adicion_contrato ? `<span class="chip adicion">+${esc(c.adicion_contrato)} m</span>` : '—'}</td>
    <td style="max-width:260px">${esc(c.observaciones || '')}</td>
    <td style="white-space:nowrap">
      <button class="icono" data-accion="editar-cuenta" data-id="${c.id}" title="Editar cuenta" aria-label="Editar cuenta ${esc(c.cuenta)}"><i class="fas fa-pen"></i></button>
      ${borrar}
    </td></tr>`;
}

function tarjeta(k, abierta, permisos) {
  const r = k.resumen;
  const secop = urlSegura(k.link_secop);
  const avance = Math.min(Number(r.porcentaje_ejecucion) || 0, 100);
  return `<article class="contrato ${r.estado} ${abierta ? 'abierto' : ''}" data-clave="${esc(k.clave)}">
    <div class="contrato-cab" data-accion="alternar" role="button" tabindex="0" aria-expanded="${abierta}">
      <div>
        <div class="contrato-titulo">
          <i class="fas fa-file-contract" style="color:#0369a1"></i>
          <strong>Contrato ${esc(k.contrato)}</strong>
          <span class="chip ${r.estado}">${r.estado === 'cerrado' ? 'Ejecutado' : 'Activo'}</span>
          ${r.meses_adicion ? `<span class="chip adicion">+${r.meses_adicion} mes(es) adición</span>` : ''}
        </div>
        <div class="contrato-persona">${esc(k.nombre_completo)} <small>· CC ${esc(k.numero_documento)}</small></div>
        <div class="contrato-persona"><small>${fecha(r.fecha_inicio)} → ${fecha(r.fecha_terminacion_vigente)} · Cuentas ${r.cuentas_registradas}/${r.cuentas_proyectadas}</small></div>
        ${lineaEgresos(r)}
      </div>
      <div class="cifras num">
        <div>Monto total<b>${moneda(r.monto_total_contrato)}</b></div>
        <div>Pagado<b class="verde">${moneda(r.monto_total_pagado)}</b></div>
        <div class="${r.monto_no_cobrado > 0 ? 'neg' : ''}">No cobrado<b>${moneda(r.monto_no_cobrado)}</b></div>
        <div class="barra" title="${porcentaje(r.porcentaje_ejecucion)} ejecutado"><i style="width:${avance}%"></i></div>
      </div>
      <div class="contrato-acc">
        ${r.cerrado ? '' : `<button class="btn btn-verde btn-chico" data-accion="agregar" title="Registrar la cuenta N° ${r.siguiente_cuenta}"><i class="fas fa-plus"></i> Cuenta ${r.siguiente_cuenta}</button>`}
        <button class="icono" data-accion="editar-contrato" title="Editar datos del contrato" aria-label="Editar contrato"><i class="fas fa-edit"></i></button>
        <button class="icono" data-accion="excel-contrato" title="Excel de este contrato" aria-label="Descargar Excel del contrato"><i class="fas fa-file-excel"></i></button>
        <i class="fas fa-chevron-down flecha" aria-hidden="true"></i>
      </div>
    </div>
    <div class="contrato-det">
      <div class="meta">
        <span><b>CDP:</b> ${esc(k.numero_cdp || '—')}</span><span><b>RP:</b> ${esc(k.numero_rp || '—')}</span>
        <span><b>Supervisor:</b> ${esc(k.nombre_supervisor || '—')} ${k.cedula_supervisor ? `(${esc(k.cedula_supervisor)})` : ''}</span>
        <span><b>Valor inicial:</b> ${moneda(r.valor_inicial)} · <b>Adiciones:</b> ${moneda(r.valor_adiciones)}</span>
        <span><b>Promedio mensual:</b> ${moneda(r.valor_mensual_promedio)}</span>
        <span><b>Duración pactada:</b> ${esc(r.duracion_pactada)} (meses,días) · <b>Terminación inicial:</b> ${fecha(r.fecha_terminacion_inicial)}</span>
        <span><b>Pendiente por facturar:</b> ${moneda(r.pendiente_por_facturar)}</span>
        ${secop ? `<a href="${esc(secop)}" target="_blank" rel="noopener noreferrer"><i class="fas fa-external-link-alt"></i> Ver en SECOP</a>` : ''}
      </div>
      <div class="tabla-envoltura"><table class="cuentas">
        <thead><tr><th>Cuenta</th><th>N° egreso (Tesorería)</th><th>Registrada</th><th class="d">Esperado</th><th class="d">Pagado</th>
          <th class="d">No cobrado</th><th class="d">Acumulado</th><th class="d">Saldo</th><th>Adición</th><th>Observaciones</th><th></th></tr></thead>
        <tbody>${k.cuentas.map((c) => filaCuenta(c, permisos.eliminar)).join('')}</tbody>
        <tfoot><tr><td colspan="3">Totales (${r.cuentas_registradas} cuentas)</td>
          <td class="d num">${moneda(r.monto_esperado_cuentas)}</td><td class="d num">${moneda(r.monto_total_pagado)}</td>
          <td class="d num">${moneda(r.monto_no_cobrado)}</td><td></td><td class="d num">${moneda(r.saldo_sin_ejecutar)}</td><td colspan="3"></td></tr></tfoot>
      </table></div>
    </div>
  </article>`;
}

export function pintarLista(contratos, abiertas, permisos, hayFiltros) {
  const lista = document.getElementById('lista');
  if (!contratos.length) {
    lista.innerHTML = `<div class="vacio"><i class="fas fa-folder-open"></i>${hayFiltros
      ? 'Ningún contrato coincide con los filtros.' : 'Aún no hay cuentas registradas. Use «Registrar cuenta» o el cargue masivo.'}</div>`;
    return;
  }
  lista.innerHTML = contratos.map((k) => tarjeta(k, abiertas.has(k.clave), permisos)).join('');
}

export function pintarPaginacion({ pagina, paginas, total, tamano }, irA) {
  const desde = total ? (pagina - 1) * tamano + 1 : 0;
  document.getElementById('infoPagina').textContent =
    `Mostrando ${desde}–${Math.min(pagina * tamano, total)} de ${total} contratos`;
  const cont = document.getElementById('paginas');
  cont.innerHTML = '';
  if (paginas <= 1) return;
  const boton = (texto, destino, { activa = false, deshabilitado = false, etiqueta } = {}) => {
    const b = Object.assign(document.createElement('button'), { innerHTML: texto, disabled: deshabilitado });
    if (activa) { b.className = 'activa'; b.setAttribute('aria-current', 'page'); }
    if (etiqueta) b.setAttribute('aria-label', etiqueta);
    b.addEventListener('click', () => irA(destino));
    cont.appendChild(b);
  };
  boton('<i class="fas fa-chevron-left"></i>', pagina - 1, { deshabilitado: pagina === 1, etiqueta: 'Página anterior' });
  for (let i = 1; i <= paginas; i++) {
    if (i === 1 || i === paginas || Math.abs(i - pagina) <= 1) boton(String(i), i, { activa: i === pagina });
    else if (Math.abs(i - pagina) === 2) cont.insertAdjacentHTML('beforeend', '<span style="padding:6px">…</span>');
  }
  boton('<i class="fas fa-chevron-right"></i>', pagina + 1, { deshabilitado: pagina === paginas, etiqueta: 'Página siguiente' });
}
