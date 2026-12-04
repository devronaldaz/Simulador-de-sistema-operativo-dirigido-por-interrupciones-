// Visor de la bitácora (requisito R5). Pantalla 1: elegir algoritmos (con el servidor
// local simula vía /api/simular). Pantalla 2: la simulación, separada en pestañas.
// Los estados y las transiciones se leen de la propia traza, así que un estado
// nuevo (como ZOMBIE) aparece sin tocar este archivo si tiene posición abajo.
'use strict';

const POS = {   // posición de cada estado en el mapa (x, y de la esquina)
  NUEVO: [20, 30], TERMINADO: [600, 30], LISTO: [150, 160], EJECUTANDO: [430, 160],
  BLOQUEADO: [290, 290], ZOMBIE: [620, 290],
  SUSPENDIDO_LISTO: [60, 430], SUSPENDIDO_BLOQUEADO: [390, 430],
};
const CORTO = { SUSPENDIDO_LISTO: 'SUSP. LISTO', SUSPENDIDO_BLOQUEADO: 'SUSP. BLOQ.' };   // nombre que cabe en la caja
const nombreEstado = e => CORTO[e] || e;
const W = 160, H = 70;
const RUTAS = {  // trazados a mano para las transiciones conocidas; las demás van en línea recta
  T1: { d: 'M100,100 L200,158', lx: 112, ly: 140, a: 'end' },
  T2: { d: 'M310,205 L428,205', lx: 369, ly: 248, a: 'middle' },
  T3: { d: 'M500,158 Q370,105 240,158', lx: 370, ly: 118, a: 'middle' },
  T4: { d: 'M520,232 Q520,325 452,325', lx: 508, ly: 280, a: 'end' },
  T5: { d: 'M288,325 Q225,325 225,232', lx: 216, ly: 296, a: 'end' },
  T6: { d: 'M560,158 L640,102', lx: 556, ly: 130, a: 'end' },
  T7: { d: 'M570,232 L650,288', lx: 625, ly: 252, a: 'start' },
  T8: { d: 'M700,288 L690,102', lx: 702, ly: 200, a: 'start' },
  T9: { d: 'M180,232 L180,428', lx: 172, ly: 372, a: 'end' },
  T10: { d: 'M430,362 L455,428', lx: 456, ly: 398, a: 'start' },
  T11: { d: 'M388,465 L222,465', lx: 305, ly: 457, a: 'middle' },
  T12: { d: 'M80,428 Q60,270 148,205', lx: 4, ly: 258, a: 'start' },
};
const TIPOS_INT = { TIMER: 'T', ES_DMA: 'E', SYSCALL: 'S', FALLO_PAG: 'F', EXCEPCION: 'X', NMI: 'N',
                    SENAL: 'K', PROTECCION: 'P' };

let traza = null, i = 0, temporizador = null, procTabla = '';
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const color = est => `var(--${est})`;

// Solo se dibujan los estados que la configuración usa (ZOMBIE y los suspendidos son opcionales).
function estadosVisibles(datos) {
  const c = datos.config, usados = new Set();
  for (const s of datos.instantaneas) for (const e of Object.values(s.estados)) usados.add(e);
  for (const p of datos.pasos) if (p.transicion) usados.add(p.transicion.a);
  return datos.estados.filter(e => usados.has(e) ||
    (e === 'ZOMBIE' ? c.politica_zombie === 'recolector'
      : e.startsWith('SUSPENDIDO') ? c.mediano_plazo === 'on' : true));
}
// Las trazas anteriores a la v2.1 no traen `cpus`: tenían una sola CPU.
const cpusDe = v => v.cpus || [{ nombre: 'CPU', pid: v.cpu, quantum: v.quantum }];

// ---------------------------------------------------------------- mapa de estados
function dibujarMapa() {
  const svg = $('svg-estados');
  const estados = traza ? traza.estados : ['NUEVO', 'LISTO', 'EJECUTANDO', 'BLOQUEADO', 'TERMINADO'];
  const trans = traza ? traza.transiciones : [];
  svg.setAttribute('viewBox', estados.some(e => e.startsWith('SUSPENDIDO')) ? '0 0 800 515' : '0 0 800 380');
  let html = '<defs><marker id="flecha" viewBox="0 0 10 10" refX="9" refY="5" markerUnits="userSpaceOnUse" ' +
    'markerWidth="12" markerHeight="12" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker></defs>';
  let rotulos = '';     // se dibujan al final, encima de las líneas
  for (const t of trans) {
    let r = RUTAS[t.id];
    if (!r) {   // transición nueva sin trazado: línea recta entre centros
      const [x1, y1] = POS[t.de] || [0, 0], [x2, y2] = POS[t.a] || [0, 0];
      r = { d: `M${x1 + W / 2},${y1 + H / 2} L${x2 + W / 2},${y2 + H / 2}`, lx: (x1 + x2) / 2 + W / 2, ly: (y1 + y2) / 2 + H / 2, a: 'middle' };
    }
    html += `<path id="ar-${t.id}" class="arista" d="${r.d}" marker-end="url(#flecha)" style="color:var(--suave)"/>`;
    rotulos += `<text id="et-${t.id}" class="etiqueta" x="${r.lx}" y="${r.ly}" text-anchor="${r.a}">${t.id} ${esc(t.rotulo)}</text>`;
  }
  for (const nombre of estados) {
    const [x, y] = POS[nombre] || [20, 300];
    html += `<g class="estado" id="es-${nombre}"><rect x="${x}" y="${y}" width="${W}" height="${H}" rx="10" style="stroke:${color(nombre)}"/>` +
      `<text class="nombre" x="${x + W / 2}" y="${y + 22}">${nombreEstado(nombre)}</text><g class="fichas-svg"></g></g>`;
  }
  svg.innerHTML = html + rotulos;
}

function ultimaTransicion(hasta) {
  for (let k = hasta; k >= 0; k--) if (traza.pasos[k].transicion) return k;
  return -1;
}

function pintarMapa(paso) {
  const v = paso.vista, porEstado = {};
  for (const [pid, est] of Object.entries(v.estados)) (porEstado[est] = porEstado[est] || []).push(pid);
  const kTrans = ultimaTransicion(i), tr = kTrans >= 0 ? traza.pasos[kTrans].transicion : null;
  for (const nombre of traza.estados) {
    const g = document.querySelector(`#es-${nombre} .fichas-svg`);
    if (!g) continue;
    const [x, y] = POS[nombre] || [20, 300];
    const pids = porEstado[nombre] || [];
    const ancho = pids.length > 4 ? 26 : 36;
    g.innerHTML = pids.map((pid, n) => {
      const fx = x + 8 + (n % 5) * (ancho + 3), fy = y + 32 + Math.floor(n / 5) * 18;
      const movida = tr && kTrans === i && tr.pid === pid ? ' movida' : '';
      return `<g class="ficha${movida}"><rect x="${fx}" y="${fy}" width="${ancho}" height="17"/>` +
             `<text x="${fx + ancho / 2}" y="${fy + 12.5}">${pid}</text></g>`;
    }).join('');
    document.getElementById(`es-${nombre}`).classList.toggle('activo', pids.length > 0);
  }
  for (const t of traza.transiciones) {
    $(`ar-${t.id}`).setAttribute('class', 'arista');
    $(`ar-${t.id}`).style.color = 'var(--suave)';
    $(`et-${t.id}`).setAttribute('class', 'etiqueta');
  }
  if (tr && $(`ar-${tr.id}`)) {
    const clase = kTrans === i ? 'reciente' : 'previa';
    $(`ar-${tr.id}`).setAttribute('class', `arista ${clase}`);
    $(`ar-${tr.id}`).style.color = 'var(--resalte)';
    if (clase === 'reciente') $(`et-${tr.id}`).setAttribute('class', 'etiqueta reciente');
  }
}

// ---------------------------------------------------------------- utilidades de las vistas
const fichas = (l, vacio = 'vacía') => l.length ? l.map(p => `<span class="chip">${esc(p)}</span>`).join(' ') : `<span class="vacio">${vacio}</span>`;
const etapa = (activa, titulo, cuerpo) => `<div class="etapa${activa ? ' activa' : ''}"><b>${titulo}</b>${cuerpo}</div>`;
// Último paso, hasta el actual, cuyo detalle cumple la condición (-1 si no hay).
function ultimoPaso(cumple) {
  for (let k = i; k >= 0; k--) if (traza.pasos[k].detalle && cumple(traza.pasos[k].detalle)) return k;
  return -1;
}
function cuando(id, k, nunca = '') {
  $(id).textContent = k < 0 ? nunca : k === i ? '(ahora)' : `(paso ${traza.pasos[k].paso}, t=${traza.pasos[k].tick})`;
}

// ---------------------------------------------------------------- pestaña Procesos: colas
function pintarColas(paso) {
  const v = paso.vista, tr = paso.transicion, c = traza.config, llega = e => !!tr && tr.a === e;
  const zombies = Object.keys(v.estados).filter(p => v.estados[p] === 'ZOMBIE');
  const terminados = Object.keys(v.estados).filter(p => v.estados[p] === 'TERMINADO');
  $('colas').innerHTML =
    (v.nuevos.length || c.grado_multiprogramacion ? etapa(false, 'Cola de nuevos: esperan ser admitidos', fichas(v.nuevos)) : '') +
    etapa(llega('LISTO'), 'Cola de listos: esperan la CPU', fichas(v.listos)) +
    etapa(llega('EJECUTANDO') || paso.tipo_paso === 'EXEC', cpusDe(v).length > 1 ? `${cpusDe(v).length} CPU: ejecutando` : 'CPU: ejecutando',
      cpusDe(v).map(x => progreso(x, v)).join('')) +
    etapa(llega('BLOQUEADO'), 'Cola del disco: esperan un evento', v.disco.length
      ? v.disco.map(d => `<div><span class="chip">${d.pid}</span> ${d.tipo === 'read' ? 'lectura' : 'carga de página (DMA)'} hasta t=${d.fin}</div>`).join('')
      : '<span class="vacio">vacía</span>') +
    (c.mediano_plazo === 'on' ? etapa(llega('SUSPENDIDO_LISTO') || llega('SUSPENDIDO_BLOQUEADO'), 'Suspendidos: fuera de memoria (swap)',
      fichas(v.suspendidos, 'ninguno')) : '') +
    (c.politica_zombie === 'recolector' ? etapa(llega('ZOMBIE'), 'ZOMBIE: esperan que init los recoja', fichas(zombies, 'ninguno')) : '') +
    etapa(llega('TERMINADO'), 'Terminados', fichas(terminados, 'ninguno'));
}

// ---------------------------------------------------------------- pestaña Procesos: memoria por frames
function pintarFrames(paso) {
  const previo = i > 0 ? traza.pasos[i - 1].vista.mapa : null;
  const cambio = (f, n) => !!previo && ['proceso', 'pagina', 'estado', 'estado_proceso'].some(k => f[k] !== previo[n][k]);
  $('frames').innerHTML = '<thead><tr><th>N.º</th><th>Reg. inicial</th><th>Reg. final</th><th>Proceso</th><th>Frame</th><th>Estado proc.</th></tr></thead><tbody>' +
    paso.vista.mapa.map((f, n) => `<tr class="${cambio(f, n) ? 'cambio' : ''}" data-estado="${f.estado}"><td>${f.n}</td>` +
      `<td>${hex(parseInt(f.inicio, 16), BITS.total)}</td><td>${hex(parseInt(f.fin, 16), BITS.total)}</td><td><b>${f.proceso || 'SO'}</b></td>` +
      `<td>${f.estado}</td><td style="color:${color(f.estado_proceso)}">${nombreEstado(f.estado_proceso)}</td></tr>`).join('') + '</tbody>';
  // Si hay muchos frames, se desplaza solo la tabla para que se vea el que cambió o, si no cambió ninguno, el del último acceso.
  const caja = $('caja-frames'), filas = [...$('frames').tBodies[0].rows], acceso = paso.vista.traduccion;
  if ($('p-procesos').hidden || caja.scrollHeight <= caja.clientHeight) return;
  const fila = filas.find(f => f.classList.contains('cambio')) || filas[acceso && acceso.resultado === 'ok' ? acceso.marco : 0];
  if (!fila) return;
  const rc = caja.getBoundingClientRect(), rf = fila.getBoundingClientRect(), cabecera = $('frames').tHead.offsetHeight;
  if (rf.top < rc.top + cabecera || rf.bottom > rc.bottom) centrar(caja, fila);
}

// ---------------------------------------------------------------- pestaña Scheduler y dispatcher
const MOMENTOS = ['Un proceso se bloquea', 'Un proceso pasa de ejecutando a listo',
  'Termina una E/S: un proceso pasa de bloqueado a listo', 'Se crea un proceso', 'Un proceso finaliza'];

function pintarScheduler(paso) {
  const v = paso.vista;
  const kDec = ultimoPaso(d => d.decision || d.sin_cambio || d.ociosa), kDes = ultimoPaso(d => d.despacho);
  const pDec = kDec >= 0 ? traza.pasos[kDec] : null, d = pDec ? pDec.detalle : {};
  const info = d.decision || d.sin_cambio || d.ociosa;

  // 1. Momentos: los de este tick si los hay; si no, los de la última decisión.
  const deAhora = v.momentos.length > 0, momentos = deAhora ? v.momentos : info ? info.momentos : [];
  $('momentos-cuando').textContent = deAhora ? `(ahora, t=${paso.tick})` : pDec ? `(última decisión, t=${pDec.tick})` : '';
  $('momentos').innerHTML = MOMENTOS.map((texto, k) => {
    const casos = momentos.filter(m => m.n === k + 1);
    return `<li class="${casos.length ? 'activo' : ''}"><span class="orden">${k + 1}</span><span>${texto}` +
      casos.map(m => `<small>${esc(m.texto)}</small>`).join('') + '</span></li>';
  }).join('') + momentos.filter(m => m.n === 0).map(m =>
    `<li class="activo"><span class="orden">+</span><span>Actúa el mediano plazo<small>${esc(m.texto)}</small></span></li>`).join('');

  // 2. Scheduler
  cuando('scheduler-cuando', kDec);
  $('caja-scheduler').classList.toggle('ahora', kDec === i);
  let html = `<p class="dato">Algoritmo: <b>${esc(traza.planificador)}</b></p>`;
  if (d.decision) {
    const cand = d.decision.candidatos, conPrioridad = 'prioridad' in cand[0], conRafaga = 'rafaga' in cand[0];
    html += `<p class="dato">Criterio: ${esc(d.decision.criterio)}</p><div class="tabla"><table><thead><tr><th>Cola de listos</th><th>Proceso</th>` +
      `${conPrioridad ? '<th>Prioridad</th>' : ''}${conRafaga ? '<th>Próxima ráfaga</th>' : ''}</tr></thead><tbody>` +
      cand.map((q, n) => `<tr class="${q.pid === d.decision.elegido ? 'elegido' : ''}"><td>${n + 1}.º</td><td>${q.pid}</td>` +
        `${conPrioridad ? `<td>${q.prioridad}</td>` : ''}${conRafaga ? `<td>${q.rafaga}</td>` : ''}</tr>`).join('') + '</tbody></table></div>' +
      `<p class="veredicto">Elige a <b>${d.decision.elegido}</b>${cpusDe(v).length > 1 ? ` para la ${d.decision.cpu}` : ''}.</p>`;
  } else if (d.sin_cambio) {
    html += `<p class="veredicto">No cambia de proceso: <b>${d.sin_cambio.pid}</b> conserva la CPU.</p><p class="dato ancho-libre">${esc(pDec.causa)}</p>`;
  } else if (d.ociosa) {
    html += `<p class="veredicto">No hay procesos listos: la <b>${d.ociosa.cpu}</b> queda ociosa.</p>`;
  } else html += '<p class="vacio">Todavía no toma ninguna decisión.</p>';
  $('scheduler').innerHTML = html;

  // 3. Dispatcher
  const pendiente = kDec > kDes && !!d.decision, interviene = pendiente || kDes > kDec;
  cuando('dispatcher-cuando', interviene && !pendiente ? kDes : -1, pendiente ? '(siguiente paso)' : '');
  $('caja-dispatcher').classList.toggle('ahora', kDes === i);
  $('dispatcher').innerHTML = !interviene
    ? `<p class="vacio">${kDec < 0 ? 'Todavía no interviene.' : 'No interviene: no hay un proceso al que deba entregar la CPU.'}</p>`
    : pendiente ? pasosDespacho(null, d.decision.elegido) : pasosDespacho(traza.pasos[kDes]);

  // Los tres planificadores
  const c = traza.config, tr = paso.transicion, comp = paso.componente;
  const largo = comp.includes('largo plazo') || (!!tr && tr.id === 'T1');
  const mediano = comp.includes('mediano plazo') || (!!tr && ['T9', 'T10', 'T12'].includes(tr.id));
  $('plazos').innerHTML =
    etapa(largo, 'Largo plazo: admite procesos', `Cola de nuevos: ${fichas(v.nuevos)}<p>Admitidos ahora: ${v.admitidos} ` +
      `${c.grado_multiprogramacion ? `de ${c.grado_multiprogramacion} permitidos` : '(sin límite)'}</p>`) +
    etapa(mediano, 'Mediano plazo: suspende y reanuda', c.mediano_plazo === 'on'
      ? `Suspendidos: ${fichas(v.suspendidos, 'ninguno')}<p>Mueve procesos entre la memoria y swap.</p>` : '<span class="vacio">desactivado</span>') +
    etapa(kDec === i, 'Corto plazo: elige quién usa la CPU', `Cola de listos: ${fichas(v.listos)}<p>Es el que más veces actúa.</p>`);
}

function pasosDespacho(paso, elegido) {
  const d = paso && paso.detalle.despacho, sale = d && d.sale, entra = d ? d.entra.pid : elegido;
  const guardar = !d ? 'Guardar el contexto del proceso que sale en su PCB'
    : !sale ? 'No hay contexto que guardar: es el primer despacho'
    : sale.guarda ? `El contexto de <b>${sale.pid}</b> queda en su PCB: PC=${sale.pc}`
    : `<b>${sale.pid}</b> finalizó: no tiene un contexto que deba reanudarse`;
  const pasos = [guardar,
    `Cargar el contexto de <b>${entra}</b> desde su PCB${d ? `: PC=${d.entra.pc} y su tabla de páginas (PTBR)` : ''}`,
    'Cambiar el bit de modo: kernel → usuario',
    d ? `Saltar a la instrucción PC=${d.entra.pc}` + (d.quantum ? ` con un quantum de ${d.quantum}` : '') : 'Saltar a la instrucción que indica el PC'];
  const mini = (pid, papel, pcGuardado) => {
    const p = paso.vista.pcb[pid];
    return `<div class="mini-pcb"><b>PCB de ${pid}</b> (${papel})<dl><dt>Estado</dt><dd style="color:${color(p.estado)}">${nombreEstado(p.estado)}</dd>` +
      `<dt>PC</dt><dd>${pcGuardado}</dd><dt>CPU usada</dt><dd>${p.cpu_usado}</dd><dt>Prioridad</dt><dd>${p.prioridad}</dd></dl></div>`;
  };
  return `<ol class="etapas">${pasos.map((t, n) => `<li class="${d ? 'hecha' : ''}"><span class="orden">${n + 1}</span><span>${t}</span></li>`).join('')}</ol>` +
    (d ? `<div class="pcbs">${sale && sale.pid !== entra ? mini(sale.pid, 'sale', sale.pc) : ''}${mini(entra, 'entra', d.entra.pc)}</div>` +
      (d.tlb_vaciada ? '<p class="dato">La TLB se vacía porque cambia el proceso.</p>' : '') : '') +
    '<p class="nota">En el simulador, el despacho no consume ticks. En un sistema real sí toma tiempo: es la latencia del despachador.</p>';
}

// ---------------------------------------------------------------- pestaña Interrupciones
const infoInt = tipo => {
  const x = traza.vectores.find(y => y.tipo === tipo);
  return { ...x, nombre: x.nombre[0].toUpperCase() + x.nombre.slice(1) };
};

function pintarInterrupciones(paso) {
  const v = paso.vista, k = ultimoPaso(d => d.interrupcion), c = v.contadores;
  cuando('int-cuando', k);
  if (k < 0) $('int-actual').innerHTML = '<p class="vacio">Todavía no ocurre ninguna interrupción.</p>';
  else {
    const p = traza.pasos[k], x = infoInt(p.int_tipo), pid = p.detalle.interrupcion.pid;
    const efectos = traza.pasos.filter(q => q.int_id === p.int_id && q.transicion).map(q => q.transicion);
    const deja = efectos.find(t => t.de === 'EJECUTANDO');
    const etapas = [`<b>Evento.</b> ${esc(x.descripcion)}`,
      `<b>Vector ${esc(x.vector)}: ${esc(x.nombre)}.</b> ${esc(x.clase)} · ${pid ? `asociada a <b>${pid}</b>` : 'atribuida al sistema'}`,
      `<b>Rutina.</b> El SO ejecuta <code>${esc(x.rutina)}</code> en modo kernel.`,
      '<b>Resultado.</b> ' + (efectos.length
        ? efectos.map(t => `${t.pid}: ${nombreEstado(t.de)} → ${nombreEstado(t.a)} (${t.id})`).join('; ') +
          (deja ? `. <b>${deja.pid}</b> deja la CPU.` : '. El scheduler decide después quién usa la CPU.')
        : 'Esta rutina no cambia el estado de ningún proceso.')];
    const delTick = traza.pasos.filter(q => q.tick === p.tick && q.tipo_paso === 'INT');
    $('int-actual').innerHTML = `<p class="dato">INT #${p.int_id}</p><ol class="etapas">` +
      etapas.map((t, n) => `<li class="hecha"><span class="orden">${n + 1}</span><span>${t}</span></li>`).join('') + '</ol>' +
      `<p class="dato ancho-libre">${esc(p.causa)}</p><h3>Interrupciones de t=${p.tick}, en orden</h3><div class="tick-ints">` +
      delTick.map(q => `<span class="${q === p ? 'esta' : ''}">#${q.int_id} ${esc(infoInt(q.int_tipo).nombre)}</span>`).join('') + '</div>' +
      (v.imr.length ? `<p class="dato">Enmascaradas (IMR): <b>${v.imr.map(esc).join(', ')}</b></p>` : '');
  }
  // Las secundarias solo aparecen si ocurren; así el total siempre cuadra.
  const tipoActual = k === i ? traza.pasos[k].int_tipo : null;
  const fila = x => `<tr class="${x.tipo === tipoActual ? 'recien' : ''}"><td>${esc(x.nombre)}</td><td>${c[x.tipo]}</td></tr>`;
  const orden = ['TIMER', 'ES_DMA', 'SYSCALL', 'FALLO_PAG', 'SENAL'];
  const todas = traza.vectores.map(x => infoInt(x.tipo));
  const principales = todas.filter(x => x.principal).sort((a, b) => orden.indexOf(a.tipo) - orden.indexOf(b.tipo));
  const otras = todas.filter(x => !x.principal && c[x.tipo]);
  $('interrupciones').innerHTML = '<table><tbody>' + principales.map(fila).join('') +
    (otras.length ? '<tr><th colspan="2">Otras</th></tr>' + otras.map(fila).join('') : '') +
    `<tr><th>Total</th><th>${c.total}</th></tr></tbody></table>`;

  // Por proceso y tipo, contando los pasos INT hasta el actual.
  const cuenta = {}, columnas = [...principales, ...otras];
  for (let n = 0; n <= i; n++) {
    const p = traza.pasos[n];
    if (p.tipo_paso === 'INT') { const q = cuenta[quienInt(p)] = cuenta[quienInt(p)] || {}; q[p.int_tipo] = (q[p.int_tipo] || 0) + 1; }
  }
  $('ints-proceso').innerHTML = `<thead><tr><th>Proceso</th>${columnas.map(x => `<th>${esc(x.nombre)}</th>`).join('')}<th>Total</th></tr></thead><tbody>` +
    Object.keys(v.por_proceso).map(p => `<tr><td><b>${p === 'SISTEMA' ? 'Sistema' : p}</b></td>` +
      columnas.map(x => `<td>${(cuenta[p] || {})[x.tipo] || 0}</td>`).join('') + `<td><b>${v.por_proceso[p]}</b></td></tr>`).join('') +
    `<tr><th>Total</th>${columnas.map(x => `<th>${c[x.tipo]}</th>`).join('')}<th>${c.total}</th></tr></tbody>`;
}

// ---------------------------------------------------------------- pestaña MMU
let BITS = { total: 20, offset: 12 };   // como la guía: 20 bits, 12 de offset con páginas de 4 KB
function calcularBits() {
  const offset = Math.round(Math.log2(traza.config.tamano_marco));
  const mayor = Math.max(traza.config.marcos + traza.config.marcos_so - 1, ...Object.values(traza.paginas).flat());
  const total = Math.max(20, offset + Math.max(1, mayor.toString(2).length));
  BITS = { offset, total: Math.ceil(total / 4) * 4 };
}
const hex = (n, bits) => '0x' + n.toString(16).toUpperCase().padStart(Math.ceil(bits / 4), '0');
const bin = (n, bits) => n.toString(2).padStart(bits, '0').replace(/\B(?=(.{4})+$)/g, ' ');

function parteBits(clase, nombre, n, bits) {
  return `<div class="${clase}"><small>${nombre} (${bits} bits)</small>${bin(n, bits)}<small>${hex(n, bits)} = ${n}</small></div>`;
}

function pintarMMU(paso) {
  const v = paso.vista, c = traza.config, t = v.traduccion, alto = BITS.total - BITS.offset;
  const columnas = `style="grid-template-columns:minmax(0,${alto}fr) minmax(0,${BITS.offset}fr)"`;
  $('mmu-cuando').textContent = t ? `(${t.pid}, ${t.instruccion}, t=${t.tick}${t.reintento ? ', reintento' : ''})` : '';
  if (!t) $('mmu').innerHTML = '<p class="vacio">Todavía no hay accesos a memoria.</p>';
  else {
    const final = t.resultado === 'ok'
      ? `<div class="mmu-paso bien"><span class="rotulo">4. Presente = 1: se une el marco con el mismo offset</span><div class="bits" ${columnas}>` +
        parteBits('pfn', 'Marco (PFN)', t.marco, alto) + parteBits('off', 'Offset', t.desplazamiento, BITS.offset) + '</div>' +
        `<span class="rotulo">Dirección física (PA) = ${t.marco} × ${c.tamano_marco} + ${t.desplazamiento} = ${t.pa}</span><span class="valor">${hex(t.pa, BITS.total)}</span></div>`
      : t.resultado === 'fallo'
        ? `<div class="mmu-paso mal"><span class="rotulo">4. Presente = 0: no hay dirección física todavía</span><span class="valor">Fallo de página</span>` +
          `<p class="dato">La MMU avisa con el vector 14. ${t.pid} se bloquea hasta que la página se cargue.</p></div>`
        : `<div class="mmu-paso mal"><span class="rotulo">La página está fuera del espacio de ${t.pid}</span><span class="valor">Violación de protección</span>` +
          '<p class="dato">La MMU avisa con el vector 13 y el SO termina el proceso.</p></div>';
    $('mmu').innerHTML =
      `<div class="mmu-paso"><span class="rotulo">1. Dirección virtual (VA) = ${t.va}</span><span class="valor">${hex(t.va, BITS.total)}</span></div>` +
      `<div class="mmu-paso"><span class="rotulo">2. Se divide por bits: página de ${c.tamano_marco} B = 2<sup>${BITS.offset}</sup> B</span><div class="bits" ${columnas}>` +
      parteBits('vpn', 'Página (VPN)', t.pagina, alto) + parteBits('off', 'Offset', t.desplazamiento, BITS.offset) + '</div></div>' +
      (t.tlb ? `<div class="mmu-paso"><span class="rotulo">TLB</span>${t.tlb === 'acierto' ? 'Acierto: el marco ya estaba en la TLB.' : 'Fallo de TLB: hay que consultar la tabla de páginas.'}</div>` : '') +
      (t.resultado === 'proteccion' || t.tlb === 'acierto' ? '' : `<div class="mmu-paso"><span class="rotulo">3. Busca la página ${hex(t.pagina, alto)} en la tabla de ${t.pid}</span>` +
        (t.resultado === 'ok' ? `Está en el marco <b class="mono">${hex(t.marco, alto)}</b>.` : 'No está en memoria física.') + '</div>') + final;
  }

  // Tabla de páginas, también con las ausentes. R y M solo importan si hay reemplazos.
  const pid = procTabla || (t ? t.pid : traza.procesos[0]), conRM = traza.resumen.reemplazos > 0;
  const presentes = new Map((v.tablas[pid] || []).map(e => [e.pagina, e]));
  const paginas = [...new Set([...(traza.paginas[pid] || []), ...presentes.keys()])].sort((a, b) => a - b);
  $('tabla-paginas').innerHTML = `<thead><tr><th>Página (VPN)</th><th>Presente</th><th>Marco (PFN)</th>${conRM ? '<th>R</th><th>M</th>' : ''}</tr></thead><tbody>` +
    paginas.slice(0, 200).map(n => {
      const e = presentes.get(n), usada = t && t.pid === pid && t.pagina === n;
      return `<tr class="${e ? '' : 'ausente'}${usada ? ' usada' : ''}"><td>${hex(n, alto)}</td><td>${e ? 1 : 0}</td><td>${e ? hex(e.marco, alto) : '—'}</td>` +
        (conRM ? `<td>${e ? e.r : '—'}</td><td>${e ? e.m : '—'}</td>` : '') + '</tr>';
    }).join('') + '</tbody>';
  $('proc-tabla').options[0].textContent = `Proceso del último acceso${t ? ` (${t.pid})` : ''}`;
  $('caja-tlb').hidden = !c.tlb;
  $('tlb').innerHTML = fichas(v.tlb);

  // Mapa por frames
  $('modo-memoria').textContent = `(${c.marcos_so + c.marcos} marcos de ${c.tamano_marco} B)`;
  $('mapa').innerHTML = '<thead><tr><th>N.º frame</th><th>Registro inicial</th><th>Registro final</th><th>Proceso</th><th>Página</th>' +
    '<th>Estado</th><th>Estado del proceso</th></tr></thead><tbody>' +
    v.mapa.map(f => `<tr class="${t && t.resultado === 'ok' && f.n === t.marco && f.proceso === t.pid && f.pagina === t.pagina ? 'usada' : ''}"><td>${f.n}</td>` +
      `<td>${hex(parseInt(f.inicio, 16), BITS.total)}</td><td>${hex(parseInt(f.fin, 16), BITS.total)}</td><td><b>${f.proceso || 'SO'}</b></td><td>${f.pagina === null ? '—' : hex(f.pagina, alto)}</td>` +
      `<td>${f.estado}</td><td style="color:${color(f.estado_proceso)}">${nombreEstado(f.estado_proceso)}</td></tr>`).join('') + '</tbody>';
  pintarFallo();
}

// Recorrido del último fallo de página: qué etapas ya ocurrieron hasta el paso actual.
function pintarFallo() {
  const k0 = ultimoPaso(d => d.fallo && d.fallo.etapa === 'detectado');
  if (k0 < 0) {
    $('fallo-cuando').textContent = '';
    $('fallo').innerHTML = '<li><span>Hasta este paso no hay ningún fallo de página.</span></li>';
    return;
  }
  const { pid, pagina } = traza.pasos[k0].detalle.fallo, inicio = traza.pasos[k0].tick, hechas = {};
  for (let k = k0; k <= i; k++) {
    const p = traza.pasos[k], f = p.detalle && p.detalle.fallo, tr = p.transicion, x = p.vista.traduccion;
    const marcar = e => { if (!(e in hechas)) hechas[e] = k; };
    if (f && f.pid === pid && f.pagina === pagina) marcar(f.etapa);
    if (tr && tr.pid === pid && tr.id === 'T4') marcar('bloqueado');
    if (tr && tr.pid === pid && tr.id === 'T5') marcar('listo');
    if (x && x.pid === pid && x.pagina === pagina && x.reintento && x.resultado === 'ok' && x.tick > inicio) marcar('reintento');
  }
  const reciente = Math.max(...Object.values(hechas));
  $('fallo-cuando').textContent = `(${pid}, página ${hex(pagina, BITS.total - BITS.offset)}, t=${inicio})`;
  $('fallo').innerHTML = [['detectado', 'La MMU encuentra presente = 0 y avisa con el vector 14'],
    ['marco', 'El SO consigue un marco y pide la página al disco (DMA)'], ['bloqueado', `${pid} pasa a BLOQUEADO mientras espera`],
    ['irq', 'IRQ14: el disco avisa que terminó la carga'], ['tabla', 'El SO actualiza la tabla de páginas: presente = 1'],
    ['listo', `${pid} vuelve a LISTO`], ['reintento', `${pid} recibe la CPU y reintenta la misma instrucción`]]
    .map(([e, texto], n) => `<li class="${e in hechas ? 'hecha' : ''}${hechas[e] === reciente ? ' actual' : ''}">` +
      `<span class="orden">${n + 1}</span><span>${texto}${e in hechas ? ` <span class="nota">(t=${traza.pasos[hechas[e]].tick})</span>` : ''}</span></li>`).join('');
}

// ---------------------------------------------------------------- métricas
function pintarMetricas(paso) {
  const v = paso.vista, pcbs = Object.values(v.pcb), tick = Math.max(v.tick, 1);
  const term = pcbs.filter(p => p.estado === 'TERMINADO').length;
  const usado = pcbs.reduce((a, p) => a + p.cpu_usado, 0);
  const atendidos = pcbs.filter(p => p.estado !== 'NUEVO');
  const promedio = (lista, valor) => lista.length ? (lista.reduce((a, p) => a + valor(p), 0) / lista.length).toFixed(2) : '—';
  const espera = promedio(atendidos, p => p.espera);
  const retorno = promedio(atendidos.filter(p => p.fin !== null), p => p.fin - p.llegada);
  const respuesta = promedio(atendidos.filter(p => p.primer_despacho !== null), p => p.primer_despacho - p.llegada);
  $('metricas').innerHTML = `<table><tbody>
    <tr><td>Utilización de CPU</td><td>${(100 * usado / (tick * cpusDe(v).length)).toFixed(1)} %</td></tr>
    <tr><td>Rendimiento (throughput)</td><td>${(term / tick).toFixed(3)} proc/tick</td></tr>
    <tr><td>Espera promedio (procesos admitidos)</td><td>${espera}</td></tr>
    <tr><td>Retorno promedio (procesos finalizados)</td><td>${retorno}</td></tr>
    <tr><td>Respuesta promedio (los que ya usaron la CPU)</td><td>${respuesta}</td></tr>
    <tr><td>Cambios de contexto</td><td>${v.cambios_contexto}</td></tr>
    <tr><td>Terminados</td><td>${term} de ${pcbs.length}</td></tr></tbody></table>`;
}

// Proceso actual de cada CPU, con su porcentaje procesado (como el ejemplo del profesor).
function porcentaje(p) { return p.pasos_total ? Math.min(100, Math.round(100 * p.cpu_usado / p.pasos_total)) : 0; }
function progreso(cpu, v) {
  const nombre = cpusDe(v).length > 1 ? `<span class="mono">${cpu.nombre}</span> ` : '';
  if (!cpu.pid) return `<div class="proceso-actual">${nombre}<span class="vacio">libre / ociosa</span></div>`;
  const p = v.pcb[cpu.pid], pct = porcentaje(p);
  return `<div class="proceso-actual">${nombre}<span class="chip">${p.pid}</span> PC=${p.pc}` +
    (cpu.quantum ? ` · quantum ${cpu.quantum}` : '') +
    `<div class="barra-progreso" role="progressbar" aria-label="Porcentaje procesado de ${p.pid}" aria-valuemin="0" ` +
    `aria-valuemax="100" aria-valuenow="${pct}"><span style="width:${pct}%"></span></div>` +
    `<span class="pct">${pct} % procesado (${p.cpu_usado} de ${p.pasos_total ?? p.burst} instrucciones)</span></div>`;
}

function pintarHistorial(paso) {
  const pcbs = Object.values(paso.vista.pcb);
  const fin = pcbs.filter(p => p.fin !== null && p.fin !== undefined)
    .sort((a, b) => a.fin - b.fin || traza.procesos.indexOf(a.pid) - traza.procesos.indexOf(b.pid));
  $('historial-resumen').innerHTML = `Procesos finalizados: <b>${fin.length} de ${pcbs.length}</b> · Tiempo transcurrido: <b>${paso.tick} ticks</b>`;
  $('historial').innerHTML = '<thead><tr><th>N.º</th><th>Proceso</th><th>Llegada</th><th>Burst-time</th><th>Procesado</th>' +
    '<th>Tiempo final</th><th>Retorno</th><th>Espera</th><th>Respuesta</th><th>Estado</th><th>Cómo finalizó</th></tr></thead><tbody>' +
    (fin.length ? fin.map((p, k) => {
      return `<tr><td>${k + 1}</td><td><b>${p.pid}</b></td><td>${p.llegada}</td><td>${p.burst}</td><td>${porcentaje(p)} %</td>` +
        `<td>${p.fin}</td><td>${p.fin - p.llegada}</td><td>${p.espera}</td>` +
        `<td>${p.primer_despacho - p.llegada}</td>` +
        `<td class="estado-celda" style="color:${color(p.estado)}">${nombreEstado(p.estado)}</td>` +
        `<td style="white-space:normal;min-width:240px">${esc(p.motivo_fin || p.motivo)}</td></tr>`;
    }).join('') : '<tr><td colspan="11" class="vacio">Todavía no finaliza ningún proceso.</td></tr>') + '</tbody>';
}

// ---------------------------------------------------------------- línea de tiempo
// Se llena al avanzar: los ticks pasados muestran su estado final, el actual muestra el del paso actual
// y los futuros quedan vacíos. Debajo de cada proceso va cada interrupción asociada a él, sin agrupar.
let LINEA = null;
const quienInt = p => p.detalle.interrupcion.pid || 'SISTEMA';

function construirLinea() {
  const inst = traza.instantaneas, pids = traza.procesos, ints = {};
  traza.pasos.forEach((p, k) => {
    if (p.tipo_paso === 'INT') { const c = `${quienInt(p)}|${p.tick}`; (ints[c] = ints[c] || []).push([k, p]); }
  });
  const marca = ([k, p]) => `<button type="button" class="marca-int" data-k="${k}" tabindex="-1" ` +
    `title="INT #${p.int_id}: ${esc(infoInt(p.int_tipo).nombre)} · ${quienInt(p) === 'SISTEMA' ? 'Sistema' : quienInt(p)} · t=${p.tick}">${TIPOS_INT[p.int_tipo] || '?'}</button>`;
  const filaInt = (quien, nombre) => `<tr class="fila-int"><th class="pid">${nombre}</th>` +
    inst.map(s => `<td class="int" data-t="${s.tick}">${(ints[`${quien}|${s.tick}`] || []).map(marca).join('')}</td>`).join('') + '</tr>';
  $('linea').innerHTML = '<table><thead><tr><th class="pid">t</th>' + inst.map(s => `<th>${s.tick}</th>`).join('') + '</tr></thead><tbody>' +
    pids.map(pid => `<tr><th class="pid">${pid}</th>` + inst.map(s => `<td class="c futuro" data-pid="${pid}" data-t="${s.tick}"></td>`).join('') + '</tr>' +
      filaInt(pid, 'INT')).join('') + filaInt('SISTEMA', 'Sistema INT') + '</tbody></table>';
  const usados = new Set(traza.pasos.filter(p => p.tipo_paso === 'INT').map(p => p.int_tipo));
  $('leyenda').innerHTML = traza.estados.map(e => `<span style="background:${color(e)}"></span>${nombreEstado(e)}`).join('') +
    ' · Interrupciones: ' + Object.entries(TIPOS_INT).filter(([tipo]) => usados.has(tipo)).map(([tipo, l]) => `${l}=${esc(infoInt(tipo).nombre)}`).join(', ');
  $('linea').classList.toggle('amplia', inst.length <= 31);      // se lee mejor en el proyector
  LINEA = { tick: -1, paso: -1, celdas: {}, columnas: {}, marcas: [...document.querySelectorAll('#linea .marca-int')].sort((a, b) => a.dataset.k - b.dataset.k) };
  document.querySelectorAll('#linea td[data-t]').forEach(c => {
    (LINEA.columnas[c.dataset.t] = LINEA.columnas[c.dataset.t] || []).push(c);
    if (c.dataset.pid) (LINEA.celdas[c.dataset.t] = LINEA.celdas[c.dataset.t] || []).push(c);
  });
  LINEA.marcas.forEach(m => m.classList.add('futuro'));
}

function pintarLinea(paso) {
  const inst = traza.instantaneas, t = paso.tick;
  // Solo se repintan las columnas entre el tick anterior y el actual.
  for (let x = Math.max(0, Math.min(LINEA.tick, t)); x <= Math.max(LINEA.tick, t); x++) {
    const estados = x > t ? null : x === t ? paso.vista.estados : inst[x].estados;
    for (const c of LINEA.celdas[x] || []) {
      const est = estados && estados[c.dataset.pid];
      const vacia = est === 'TERMINADO' && (x === 0 || inst[x - 1].estados[c.dataset.pid] === 'TERMINADO');
      c.classList.toggle('futuro', !est);
      c.style.background = !est || vacia ? 'transparent' : color(est);
      c.textContent = est === 'EJECUTANDO' ? '▮' : '';
      c.title = est ? `${c.dataset.pid} en t=${x}: ${nombreEstado(est)}` : '';
    }
    for (const c of LINEA.columnas[x] || []) c.classList.toggle('ahora', x === t);
  }
  for (const m of LINEA.marcas) {
    const k = +m.dataset.k;
    if (k > Math.min(LINEA.paso, i) && k <= Math.max(LINEA.paso, i)) m.classList.toggle('futuro', k > i);
    m.classList.toggle('esta', k === i);
  }
  LINEA.tick = t;
  LINEA.paso = i;
}

// ---------------------------------------------------------------- PCB
function pintarPCB(paso) {
  const filas = Object.values(paso.vista.pcb);
  $('pcb').innerHTML = '<thead><tr><th>PID</th><th>Estado</th><th>PC</th><th>Prioridad</th><th>Ráfaga</th><th>Restante</th>' +
    '<th>CPU usado</th><th>Quantum</th><th>Espera</th><th>Interrup.</th><th>Cambios ctx</th><th>E/S</th><th>Clase</th>' +
    '<th>Padre</th><th>Último motivo</th></tr></thead><tbody>' +
    filas.map(p => `<tr data-pid="${p.pid}"${p.pid === procTabla ? ' class="actual"' : ''}><td><b>${p.pid}</b></td>` +
      `<td class="estado-celda" style="color:${color(p.estado)}">${nombreEstado(p.estado)}${p.senal_pendiente ? ' <span class="nota">(señal pendiente)</span>' : ''}</td><td>${p.pc}</td>` +
      `<td>${p.prioridad}</td><td>${p.burst}</td><td>${p.rafaga_restante}</td><td>${p.cpu_usado}</td>` +
      `<td>${p.quantum_restante ?? '—'}</td><td>${p.espera}</td><td>${p.interrupciones}</td><td>${p.cambios_contexto}</td>` +
      `<td>${p.operaciones_es}</td><td>${p.clase}</td><td>${p.padre}</td>` +
      `<td style="white-space:normal;max-width:380px">${esc(p.motivo)}</td></tr>`).join('') + '</tbody>';
}

// ---------------------------------------------------------------- paso actual
function centrar(caja, elemento, horizontal) {
  const rc = caja.getBoundingClientRect(), re = elemento.getBoundingClientRect();
  if (horizontal) caja.scrollLeft += re.left - rc.left - caja.clientWidth / 2;
  else caja.scrollTop += re.top - rc.top - caja.clientHeight / 2 + re.height / 2;
}

// Las tarjetas no se acortan entre pasos: si lo hicieran, al reproducir se movería lo que está debajo.
function conservarAltura() {
  const alturas = [...document.querySelectorAll('#pantalla-sim .panel:not([hidden]) .caja')]
    .map(c => [c, Math.ceil(c.getBoundingClientRect().height)]);
  for (const [c, alto] of alturas) c.style.minHeight = `${Math.max(parseFloat(c.style.minHeight) || 0, alto)}px`;
}
function olvidarAlturas() { document.querySelectorAll('#pantalla-sim .caja').forEach(c => { c.style.minHeight = ''; }); }
let anchoPrevio = window.innerWidth;
window.addEventListener('resize', () => { if (window.innerWidth !== anchoPrevio) { anchoPrevio = window.innerWidth; olvidarAlturas(); } });

function pintar() {
  if (!traza) return;
  const paso = traza.pasos[i], total = traza.pasos.length;
  $('posicion').textContent = `paso ${paso.paso}/${total} · t=${paso.tick}`;
  $('barra').value = i + 1;
  const titulo = paso.transicion
    ? `${paso.transicion.pid}: ${paso.transicion.de} → ${paso.transicion.a} (${paso.transicion.id})`
    : `${paso.tipo_paso} · ${paso.componente}`;
  const intTxt = paso.int_id ? ` · INT #${paso.int_id}` : '';
  $('paso-actual').innerHTML = `<b>${esc(titulo)}${intTxt}</b> — ${esc(paso.causa)}`;
  $('paso-actual').title = paso.causa;
  pintarMapa(paso);
  $('porque').innerHTML = `<div class="titulo">${esc(titulo)}${intTxt}</div>` +
    `<div>Causa: ${esc(paso.causa)}</div><div class="cambio">Antes: ${esc(paso.antes)}<br>Después: ${esc(paso.despues)}</div>`;
  pintarFrames(paso);
  pintarColas(paso);
  pintarScheduler(paso);
  pintarInterrupciones(paso);
  pintarLinea(paso);
  pintarPCB(paso);
  pintarHistorial(paso);
  pintarMetricas(paso);
  pintarMMU(paso);
  conservarAltura();
  document.querySelectorAll('#filas tr.actual').forEach(f => f.classList.remove('actual'));
  const fila = $('filas').children[i];
  if (fila) fila.classList.add('actual');
  // Solo se desplaza la caja interna de la pestaña visible: la página no se mueve.
  if (fila && !$('p-bitacora').hidden) centrar($('caja-filas'), fila);
  const celda = document.querySelector('.linea td.ahora');
  if (celda && !$('p-linea').hidden) centrar($('linea'), celda, true);
}

// ---------------------------------------------------------------- algoritmos en uso
const NOMBRES_PLAN = { FCFS: 'FCFS', LIFO: 'LIFO', SJF: 'SJF', RR: 'Round Robin', PRIORIDAD: 'Prioridades' };
const TITULOS_PLAN = { FCFS: 'First Come, First Served', LIFO: 'Last In, First Out', SJF: 'Shortest Job First', RR: 'Round Robin', PRIORIDAD: 'Por prioridades' };
const NOMBRES_REEMPLAZO = { FIFO: 'FIFO', LRU: 'LRU', OPTIMO: 'Óptimo', CLOCK: 'Reloj (segunda oportunidad)' };

function textoProcesos(c, nombre) {
  let t = `<b>${esc(nombre)}</b>`;
  if (c.planificador === 'RR') t += ` · quantum ${c.quantum}`;
  if (c.aging) t += ` · aging ${c.aging}`;
  if (c.mediano_plazo === 'on') t += ' · mediano plazo';
  if (c.grado_multiprogramacion) t += ` · hasta ${c.grado_multiprogramacion} procesos`;
  if (c.politica_zombie === 'recolector') t += ' · con ZOMBIE';
  return t + (c.periodo_timer > 1 ? ` · timer cada ${c.periodo_timer} ticks` : '');
}
function textoMemoria(c, reemplazos) {
  return `<b>Paginación</b> · ${c.marcos} marcos de ${c.tamano_marco} B · reemplazo ${esc(NOMBRES_REEMPLAZO[c.reemplazo] || c.reemplazo)}` +
    (reemplazos ? ` (${esc(c.alcance)})` : ' (no hizo falta)') + (c.tlb ? ` · TLB ${c.tlb}` : '');
}

function cargar(datos) {
  if (!datos || !datos.estados || !datos.vectores) { alert('Traza de una versión anterior: vuelva a generarla con --visor.'); return false; }
  if (!datos.procesos.every(p => /^[\w-]+$/.test(p))) { alert('La traza tiene PID no válidos.'); return false; }
  if (temporizador) alternar();
  const visibles = estadosVisibles(datos);
  traza = { ...datos, estados: visibles, transiciones: datos.transiciones.filter(t => visibles.includes(t.de) && visibles.includes(t.a)) };
  i = 0;
  procTabla = '';        // vacío: la tabla sigue al proceso del último acceso
  calcularBits();
  olvidarAlturas();
  const r = traza.resumen, c = traza.config;
  $('algoritmos').innerHTML =
    `<span class="insignia">Planificación: ${textoProcesos(c, traza.planificador)}</span>` +
    `<span class="insignia">Memoria: ${textoMemoria(c, r.reemplazos)}</span>`;
  $('escenario').textContent = `${traza.escenario} · ${traza.procesos.length} procesos · ${r.ticks} ticks · ` +
    `${r.interrupciones} interrupciones · ${r.cambios_contexto} cambios de contexto` +
    (r.completo === false ? ' · ATENCIÓN: se llegó al máximo de ticks sin que terminaran todos los procesos' : '');
  $('barra').max = traza.pasos.length;
  $('proc-tabla').innerHTML = '<option value=""></option>' + traza.procesos.map(p => `<option>${p}</option>`).join('');
  $('filas').innerHTML = traza.pasos.map((p, k) =>
    `<tr data-k="${k}" class="${p.transicion ? 'trans' : p.tipo_paso === 'PLAN' ? 'plan' : ''}"><td>${p.paso}</td><td>${p.tick}</td><td>${p.tipo_paso}</td>` +
    `<td>${esc(p.componente)}</td><td>${esc(p.antes)} → ${esc(p.despues)}</td><td>${esc(p.causa)}</td></tr>`).join('');
  dibujarMapa();
  construirLinea();
  return true;
}

function ir(k) { if (traza) { i = Math.max(0, Math.min(traza.pasos.length - 1, k)); pintar(); } }
const ICONO_PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4l13 8-13 8z"/></svg>';
const ICONO_PAUSA = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14M16 5v14"/></svg>';
function botonReproducir(reproduciendo) {
  $('reproducir').innerHTML = reproduciendo ? `${ICONO_PAUSA}<span>Pausa</span>` : `${ICONO_PLAY}<span>Reproducir</span>`;
  $('reproducir').setAttribute('aria-pressed', String(reproduciendo));
}
function alternar() {
  if (temporizador) { clearInterval(temporizador); temporizador = null; botonReproducir(false); return; }
  if (!traza) return;
  if (i >= traza.pasos.length - 1) ir(0);
  temporizador = setInterval(() => { if (!traza || i >= traza.pasos.length - 1) return alternar(); ir(i + 1); }, +$('velocidad').value);
  botonReproducir(true);
}
botonReproducir(false);

// ---------------------------------------------------------------- pantallas y pestañas
function mostrar(pantalla) {
  const sim = pantalla === 'sim' && !!traza;
  if (!sim && temporizador) alternar();
  $('pantalla-inicio').hidden = sim;
  $('pantalla-sim').hidden = !sim;
  if (sim) pintar();
  window.scrollTo(0, 0);
  const hash = sim ? '#simulacion' : '#inicio';
  if (location.hash !== hash) history.pushState(null, '', hash);
}
window.addEventListener('popstate', () => mostrar(location.hash === '#simulacion' ? 'sim' : 'inicio'));

const PESTANAS = [...document.querySelectorAll('.pestanas [role=tab]')];
function marcarPestana(nombre) {   // solo el estado visual y ARIA (patrón de pestañas WAI-ARIA)
  PESTANAS.forEach(b => {
    const activa = b.dataset.pestana === nombre;
    b.classList.toggle('activa', activa);
    b.setAttribute('aria-selected', String(activa));
    b.tabIndex = activa ? 0 : -1;
  });
  document.querySelectorAll('#pantalla-sim .panel').forEach(p => { p.hidden = p.id !== `p-${nombre}`; });
}
function activarPestana(nombre) {
  marcarPestana(nombre);
  try { localStorage.setItem('so-visor-pestana', nombre); } catch (e) { /* sin almacenamiento */ }
  pintar();
}
PESTANAS.forEach((b, k) => {
  b.onclick = () => activarPestana(b.dataset.pestana);
  b.onkeydown = e => {   // flechas, Inicio y Fin recorren las pestañas
    const destino = { ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: PESTANAS.length - 1 }[e.key];
    if (destino === undefined) return;
    e.preventDefault(); e.stopPropagation();
    const b2 = PESTANAS[(destino + PESTANAS.length) % PESTANAS.length];
    b2.focus(); activarPestana(b2.dataset.pestana);
  };
});

// ---------------------------------------------------------------- pantalla de inicio
const OPC_ESTATICAS = {
  planificadores: {
    FCFS: 'Primero en llegar, primero en ser atendido (no expropiativo)',
    LIFO: 'Último en llegar a la cola, primero en ser atendido (no expropiativo)',
    SJF: 'Menor próxima ráfaga de CPU; si es expropiativo se llama SRTF',
    RR: 'Turno fijo (quantum); al agotarse vuelve al final de la cola',
    PRIORIDAD: 'Mayor prioridad (menor número); expropiativo por defecto',
  },
  algoritmos: {
    FCFS: { criterio: 'llegada', quantum: false, expropiativo: false },
    LIFO: { criterio: 'pila', quantum: false, expropiativo: false },
    SJF: { criterio: 'rafaga', quantum: false, expropiativo: false },
    RR: { criterio: 'llegada', quantum: true, expropiativo: false },
    PRIORIDAD: { criterio: 'prioridad', quantum: false, expropiativo: true },
  },
  reemplazo: { LRU: 'la menos recientemente usada', FIFO: 'la que lleva más tiempo en memoria',
    OPTIMO: 'la que tardará más en volver a usarse', CLOCK: 'la primera con bit R=0 que encuentra la manecilla' },
  por_defecto: {},
};
const CAMPOS_NUM = ['quantum', 'aging', 'periodo_timer', 'grado_multiprogramacion', 'recolector_ticks',
  'marcos', 'marcos_so', 'tamano_marco', 'tlb'];
const CAMPOS_TXT = ['prioridad', 'politica_zombie', 'alcance', 'mediano_plazo'];

let API = false, OPC = OPC_ESTATICAS, ESCENARIOS = [], base = null;
const AMPLIACION = ['periodo_timer', 'reemplazo', 'alcance', 'tlb'];
const TAMANOS = [256, 512, 1024, 2048, 4096, 8192, 16384];      // potencias de 2: el offset sale por bits
const eleccion = { planificador: 'RR', reemplazo: 'LRU' };
// Opción de la lista para llenar las casillas a mano (6 marcos: así no hay reemplazos con pocos procesos).
const CERO = { propio: true, nombre: 'Empezar desde cero', datos: { config: { marcos: 6 }, procesos: [{ pid: 'P1', llegada: 0, burst: 4 }] } };
let expropiativoElegido = null;    // null = el valor propio del algoritmo
let prioridadForzada = false;      // la tarjeta Prioridades pasó de "sin prioridad" a "fija"

function tarjetas(id, clave, opciones, titulo) {
  $(id).innerHTML = Object.entries(opciones).map(([valor, desc]) =>
    `<button type="button" class="tarjeta" data-clave="${clave}" data-valor="${valor}">` +
    `<span class="t">${esc(titulo(valor))}</span><span class="d">${esc(desc)}</span></button>`).join('');
}

function construirTarjetas() {
  tarjetas('tarjetas-planificador', 'planificador', OPC.planificadores, v => `${TITULOS_PLAN[v] || v} (${v})`);
  tarjetas('tarjetas-reemplazo', 'reemplazo', Object.fromEntries(Object.entries(OPC.reemplazo).map(([k, v]) => [k, `Víctima: ${v}`])),
    v => NOMBRES_REEMPLAZO[v] || v);
  document.querySelectorAll('.tarjeta').forEach(b => {
    b.onclick = () => {
      if (b.dataset.clave === 'planificador' && b.dataset.valor !== eleccion.planificador) expropiativoElegido = null;
      eleccion[b.dataset.clave] = b.dataset.valor;
      refrescarEleccion();
    };
  });
}

const oculto = id => !!$(id).closest('label[hidden]');   // sin contar la pantalla ni Ampliación cerrada
function mostrarCampo(id, visible) { $(id).closest('label').hidden = !visible; }

// Muestra solo las casillas que influyen en lo elegido. Lo que no se ve, no se envía (ver leerConfig).
function ajustarCasillas() {
  const alg = (OPC.algoritmos || {})[eleccion.planificador] || {};
  const porPrioridad = alg.criterio === 'prioridad', sinOpciones = alg.criterio === 'pila';   // LIFO no tiene casillas propias
  const prioridad = $('prioridad'), sinPrioridad = prioridad.querySelector('[value="off"]');
  if (sinOpciones) { prioridad.value = 'off'; prioridadForzada = false; }
  mostrarCampo('prioridad', !sinOpciones);
  // En la tarjeta Prioridades, "sin prioridad" equivale a "fija": no se ofrece.
  if (porPrioridad && prioridad.value === 'off') { prioridad.value = 'fija'; prioridadForzada = true; }
  else if (!porPrioridad && prioridadForzada) { prioridad.value = 'off'; prioridadForzada = false; }
  sinPrioridad.hidden = sinPrioridad.disabled = porPrioridad;
  const usaPrioridad = porPrioridad || prioridad.value !== 'off';
  $('expropiativo').value = (expropiativoElegido ?? alg.expropiativo) ? 'si' : 'no';
  mostrarCampo('quantum', !!alg.quantum);
  mostrarCampo('expropiativo', usaPrioridad || alg.criterio === 'rafaga');
  mostrarCampo('aging', usaPrioridad);
  mostrarCampo('recolector_ticks', $('politica_zombie').value === 'recolector');
}

function resumenProcesos() {
  const v = id => $(id).value, partes = [];
  if (!oculto('quantum') && v('quantum')) partes.push(`quantum ${v('quantum')}`);
  if (v('prioridad') !== 'off') partes.push(`prioridad ${v('prioridad') === 'fija' ? 'fija' : 'dinámica'}`);
  if (!oculto('expropiativo')) partes.push(v('expropiativo') === 'si' ? 'expropiativo' : 'no expropiativo');
  if (!oculto('aging') && +v('aging') > 0) partes.push(`aging ${v('aging')}`);
  if (+v('periodo_timer') > 1) partes.push(`timer cada ${v('periodo_timer')} ticks`);
  if (+v('grado_multiprogramacion') > 0) partes.push(`hasta ${v('grado_multiprogramacion')} procesos`);
  if (v('mediano_plazo') === 'on') partes.push('mediano plazo');
  if (v('politica_zombie') === 'recolector') partes.push('con ZOMBIE');
  return partes.length ? ` (${partes.map(esc).join(', ')})` : '';
}

function refrescarEleccion() {
  document.querySelectorAll('.tarjeta').forEach(b => {
    const elegida = eleccion[b.dataset.clave] === b.dataset.valor;
    b.classList.toggle('elegida', elegida);
    b.setAttribute('aria-pressed', String(elegida));
  });
  ajustarCasillas();
  $('resumen-eleccion').innerHTML = `Planificación: <b>${NOMBRES_PLAN[eleccion.planificador] || eleccion.planificador}</b>${resumenProcesos()}` +
    ` · Memoria: <b>${esc($('marcos').value || '—')} marcos</b> de ${esc($('tamano_marco').value || '—')} B`;
}

function llenarConfig(cfg) {
  const c = { ...OPC.por_defecto, ...cfg };
  for (const k of ['planificador', 'reemplazo']) if (c[k]) eleccion[k] = c[k];
  const tamanos = [...new Set([...TAMANOS, c.tamano_marco || 4096])].sort((a, b) => a - b);
  $('tamano_marco').innerHTML = tamanos.map(n => `<option value="${n}">${n} B</option>`).join('');
  for (const k of [...CAMPOS_NUM, ...CAMPOS_TXT]) $(k).value = c[k] ?? '';
  expropiativoElegido = c.expropiativo ?? null;
  prioridadForzada = false;
  // Si el escenario usa algo de Ampliación, se despliega para que se vea.
  $('ampliacion').open = AMPLIACION.some(k => k in cfg && k in OPC.por_defecto && cfg[k] !== OPC.por_defecto[k]);
  refrescarEleccion();
}

// Un proceso predefinido (con guion en el JSON) conserva su secuencia exacta, aunque no se muestre.
// Su burst y su E/S equivalentes se calculan solo para mostrarlos.
function equivalente(guion) {
  let burst = 0;
  const es = new Set();
  for (const ins of guion) {
    if (ins.startsWith('read:')) es.add(burst);
    else burst++;
  }
  return { burst, es: [...es].filter(t => t >= 1 && t < burst) };
}

// Bytes que abarcan las páginas del guion, para que al editarlo el proceso siga usando las mismas.
function tamanoDelGuion(guion) {
  const marco = +$('tamano_marco').value || 4096;
  const paginas = guion.map(ins => {
    const lugar = ins.split(':')[1];
    return lugar.startsWith('@') ? Math.floor(+lugar.slice(1) / marco) : +lugar;
  });
  return (Math.max(...paginas) + 1) * marco;
}

function filaProceso(p = {}) {
  const tr = document.createElement('tr');
  tr.guion = p.guion || null;
  const { burst, es } = tr.guion ? equivalente(tr.guion) : { burst: p.burst, es: p.es || [] };
  const fijo = tr.guion ? 'disabled title="Proceso predefinido: pulse Editar para cambiarlo"' : '';
  const celda = (campo, nombre, valor, tipo = 'text', extra = '') =>
    `<td><input data-campo="${campo}" type="${tipo}" aria-label="${nombre}" value="${esc(valor ?? '')}" ${extra}></td>`;
  tr.innerHTML = celda('pid', 'PID', p.pid) + celda('llegada', 'Llegada', p.llegada ?? 0, 'number', 'min="0"') +
    celda('prioridad', 'Prioridad', p.prioridad ?? '', 'number', 'min="0" placeholder="1"') +
    celda('burst', 'Burst-time', burst, 'number', `min="1" ${fijo}`) +
    celda('tamano', 'Tamaño en bytes', p.tamano, 'number', 'min="1"') +
    celda('es', 'E/S', es.join(', '), 'text', `placeholder="${tr.guion ? '—' : 'ej. 2, 5'}" ${fijo}`) +
    `<td><div class="acciones-fila">${tr.guion ? '<span class="predefinido">Predefinido</span>' +
      `<button type="button" class="editar" aria-label="Editar el burst y la E/S de ${esc(p.pid || '')}">Editar</button>` : ''}` +
    `<button type="button" class="quitar" aria-label="Quitar proceso ${esc(p.pid || '')}" title="Quitar proceso">` +
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div></td>';
  tr.querySelector('.quitar').onclick = () => tr.remove();
  if (tr.guion) tr.querySelector('.editar').onclick = () => personalizar(tr);
  return tr;
}

function personalizar(tr) {
  const campo = c => tr.querySelector(`[data-campo="${c}"]`);
  if (campo('tamano').value === '') campo('tamano').value = tamanoDelGuion(tr.guion);
  tr.guion = null;
  for (const c of ['burst', 'es']) { campo(c).disabled = false; campo(c).removeAttribute('title'); }
  campo('es').placeholder = 'ej. 2, 5';
  tr.querySelector('.predefinido').remove();
  tr.querySelector('.editar').remove();
  campo('burst').focus();
}

function elegirEscenario(k) {
  base = k === 'cero' ? CERO : ESCENARIOS[k];
  if (!base) return;
  const d = base.datos;
  $('procesos').replaceChildren(...(d.procesos || []).map(p => filaProceso(p)));
  const ev = d.eventos_externos || [];
  $('eventos-externos').textContent = ev.length
    ? `Eventos externos del escenario: ${ev.map(e => `${e.tipo}${e.pid ? ' ' + e.pid : ''} en t=${e.tick}`).join(', ')}` : '';
  llenarConfig(d.config || {});
}

function leerProcesos() {
  return [...$('procesos').children].map(tr => {
    const v = c => tr.querySelector(`[data-campo="${c}"]`).value.trim();
    const p = { pid: v('pid'), llegada: +v('llegada') || 0 };
    if (v('prioridad') !== '') p.prioridad = +v('prioridad');
    if (v('tamano') !== '') p.tamano = +v('tamano');
    if (tr.guion) p.guion = tr.guion;
    else {
      if (v('burst') !== '') p.burst = +v('burst');
      const es = v('es').split(',').map(s => s.trim()).filter(Boolean).map(Number);
      if (es.length) p.es = es;
    }
    return p;
  });
}

// Una casilla oculta no influye en lo elegido: no se envía y queda el valor del escenario.
function leerConfig() {
  const cfg = { ...(base ? base.datos.config : {}), ...eleccion };
  for (const k of CAMPOS_NUM) {
    if (oculto(k)) continue;
    const v = $(k).value.trim();
    if (v !== '') cfg[k] = +v; else delete cfg[k];
  }
  for (const k of CAMPOS_TXT) if (!oculto(k)) cfg[k] = $(k).value;
  if (oculto('prioridad')) cfg.prioridad = 'off';
  if (oculto('aging')) delete cfg.aging;
  if (oculto('expropiativo') || expropiativoElegido === null) delete cfg.expropiativo;
  else cfg.expropiativo = expropiativoElegido;
  return cfg;
}

async function simular() {
  const procesos = leerProcesos();
  const pids = new Set(procesos.map(p => p.pid));
  const eventos = (base ? base.datos.eventos_externos || [] : []).filter(e => e.tipo !== 'KILL' || pids.has(e.pid));
  // El nombre del escenario de ejemplo menciona su algoritmo original; aquí solo se toman sus procesos.
  const datos = { nombre: base && !base.propio ? `Procesos tomados del ejemplo: ${base.nombre.replace(/\s*\(.*\)\s*$/, '')}` : 'Procesos propios',
    config: leerConfig(), procesos, eventos_externos: eventos };
  $('error').hidden = true;
  $('iniciar').disabled = true; $('iniciar').querySelector('span').textContent = 'Simulando…';
  try {
    const r = await fetch('api/simular', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos) });
    const cuerpo = await r.json();
    if (!r.ok) throw new Error(cuerpo.error || `error ${r.status}`);
    if (cargar(cuerpo)) mostrar('sim');
  } catch (err) {
    $('error').textContent = `No se pudo simular: ${err.message}`;
    $('error').hidden = false;
  } finally {
    $('iniciar').disabled = false; $('iniciar').querySelector('span').textContent = 'Iniciar simulación';
  }
}

async function preparar() {
  try {
    const r = await fetch('api/opciones', { cache: 'no-store' });
    if (!r.ok) throw new Error('sin API');
    OPC = await r.json();
    ESCENARIOS = await (await fetch('api/escenarios', { cache: 'no-store' })).json();
    API = true;
  } catch (e) { API = false; }
  construirTarjetas();
  if (API) {
    $('escenario-base').innerHTML = ESCENARIOS.map((e, k) => `<option value="${k}">${esc(e.nombre)}</option>`).join('') +
      `<option value="cero">${CERO.nombre}</option>`;
    elegirEscenario(0);
  } else {
    $('aviso-estatico').hidden = false;
    document.querySelector('#pantalla-inicio .bloque').hidden = true;   // sin servidor no se editan procesos
    document.querySelectorAll('#pantalla-inicio input, #pantalla-inicio select, #pantalla-inicio .tarjeta')
      .forEach(el => { el.disabled = true; });
    $('iniciar').hidden = true;
    if (window.TRAZA && cargar(window.TRAZA)) {
      llenarConfig(window.TRAZA.config);
      $('ver-traza').hidden = false;
    } else {
      $('resumen-eleccion').innerHTML = 'No hay traza cargada: genere una con <code>py -m simulador ESCENARIO --visor</code> o use <b>Cargar traza JSON</b>.';
    }
  }
  let pestana = 'procesos';
  try { pestana = localStorage.getItem('so-visor-pestana') || pestana; } catch (e) { /* sin almacenamiento */ }
  if (!$(`p-${pestana}`)) pestana = 'procesos';
  marcarPestana(pestana);
  mostrar(location.hash === '#simulacion' ? 'sim' : 'inicio');
}

// ---------------------------------------------------------------- tema (oscuro por defecto; claro para el proyector)
function aplicarTema(tema) {
  document.documentElement.dataset.theme = tema;
  $('tema').setAttribute('aria-label', tema === 'light' ? 'Cambiar a tema oscuro' : 'Cambiar a tema claro');
  try { localStorage.setItem('so-visor-tema', tema); } catch (e) { /* sin almacenamiento */ }
}
$('tema').onclick = () => aplicarTema(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light');
if (document.documentElement.dataset.theme === 'light') $('tema').setAttribute('aria-label', 'Cambiar a tema oscuro');

// ---------------------------------------------------------------- eventos
dibujarMapa();
$('iniciar').onclick = simular;
$('anadir-proceso').onclick = () => {
  const usados = new Set(leerProcesos().map(p => p.pid));
  let n = 1;
  while (usados.has(`P${n}`)) n++;
  $('procesos').append(filaProceso({ pid: `P${n}`, llegada: 0, burst: 4 }));
};
$('escenario-base').onchange = e => elegirEscenario(e.target.value);
$('restablecer').onclick = () => elegirEscenario($('escenario-base').value);
document.querySelectorAll('#pantalla-inicio .fila-campos').forEach(f => f.addEventListener('input', e => {
  if (e.target.id === 'escenario-base') return;        // lo atiende su propio onchange
  if (e.target.id === 'prioridad') prioridadForzada = false;
  if (e.target.id === 'expropiativo') expropiativoElegido = e.target.value === 'si';
  refrescarEleccion();
}));
$('ver-traza').onclick = () => mostrar('sim');
$('volver').onclick = () => mostrar('inicio');
$('inicio').onclick = () => ir(0);
$('anterior').onclick = () => ir(i - 1);
$('siguiente').onclick = () => ir(i + 1);
$('fin').onclick = () => ir(Infinity);
$('reproducir').onclick = alternar;
$('velocidad').onchange = () => { if (temporizador) { alternar(); alternar(); } };
$('barra').oninput = e => ir(+e.target.value - 1);
$('filas').onclick = e => { const tr = e.target.closest('tr'); if (tr) ir(+tr.dataset.k); };
$('pcb').onclick = e => { const tr = e.target.closest('tr[data-pid]'); if (tr) { procTabla = tr.dataset.pid; $('proc-tabla').value = procTabla; pintar(); } };
$('proc-tabla').onchange = e => { procTabla = e.target.value; pintar(); };
$('linea').onclick = e => {
  const m = e.target.closest('.marca-int'); if (m) return ir(+m.dataset.k);
  const td = e.target.closest('td[data-t]'); if (!td || !traza) return;
  const k = traza.pasos.findIndex(p => p.tick === +td.dataset.t); if (k >= 0) ir(k);
};
$('archivo').onchange = e => {
  const f = e.target.files[0]; if (!f) return;
  f.text().then(t => {
    const datos = JSON.parse(t);
    if (cargar(datos)) { if (!API) { llenarConfig(datos.config); $('ver-traza').hidden = false; } mostrar('sim'); }
  }).catch(err => alert('Traza inválida: ' + err.message));
  e.target.value = '';
};
document.addEventListener('keydown', e => {
  if ($('pantalla-sim').hidden || ['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return;
  if (e.key === 'ArrowRight') ir(i + 1);
  else if (e.key === 'ArrowLeft') ir(i - 1);
  else if (e.key === 'Home') ir(0);
  else if (e.key === 'End') ir(Infinity);
  else if (e.key === ' ') { e.preventDefault(); alternar(); }
});
preparar();
