# Manual de uso del simulador

> ¿Solo quiere prenderlo? Vea la **[guía rápida de ejecución](GUIA_RAPIDA.md)**: pasos, controles y errores comunes.

## 1. Cómo correrlo

**Requisito único:** Python 3.10 o superior. No hay dependencias externas.

| Sistema | Comprobar Python | Ejecutar el ejemplo |
|---|---|---|
| Windows | `py --version` | `py -m simulador escenarios/d1_demo_central.json` |
| Linux | `python3 --version` | `python3 -m simulador escenarios/d1_demo_central.json` |
| macOS | `python3 --version` | `python3 -m simulador escenarios/d1_demo_central.json` |

Desde la carpeta del repositorio clonado:

```bash
git clone https://github.com/devronaldaz/Simulador-de-sistema-operativo-dirigido-por-interrupciones-.git
cd Simulador-de-sistema-operativo-dirigido-por-interrupciones-
py -m simulador escenarios/d1_demo_central.json
```

En este manual se usa `py`; en Linux y macOS reemplácelo por `python3`. **Todos los comandos se ejecutan desde la carpeta del repositorio**; fuera de ella aparece `No module named simulador`.

## 2. Las tres formas de verlo

### 2.1 Consola paso a paso (modo principal)

```bash
py -m simulador escenarios/d1_demo_central.json
```

Cada Enter muestra **un paso** con estado antes, estado después, porqué, transición, CPU, colas, memoria y contadores.

| Tecla | Acción |
|---|---|
| Enter | Siguiente paso |
| `t` | Resto del tick |
| `c` | Contadores de interrupciones |
| `q` | Colas y motivo del último cambio de cada proceso |
| `m` | Mapa de memoria (frames o regiones, con registros en hexadecimal) |
| `g N` | Ir al paso N |
| `a` | Automático hasta el final |
| `x` | Salir con el resumen |

Otros modos: `--modo tick` (un tick por Enter), `--modo auto --velocidad 5` (5 pasos por segundo) y `--modo resumen` (solo el resumen).

### 2.2 Visor gráfico (tiempo real)

**Forma recomendada: con el servidor local.** Desde la carpeta del repositorio:

```bash
py -m simulador.servidor --abrir
```

Abre http://localhost:8766 (otro puerto: `--puerto 8767`; detener con Ctrl+C). Si el puerto ya lo usa otro servidor, no arranca y lo avisa. El visor tiene dos pantallas, como el ejemplo del profesor:

1. **Configuración.**
   - **Procesos:** se elige un escenario, o *Empezar desde cero*, y sus procesos aparecen en una tabla editable (PID, llegada, prioridad, burst-time, tamaño y E/S). *+ Añadir proceso* agrega filas y *Restablecer* vuelve a cargar el escenario. Los procesos **Predefinidos** repiten la secuencia exacta del ejemplo (el `guion` de su JSON); su burst y su E/S son aproximados. *Editar* permite cambiarlos, pero el proceso deja de usar esa secuencia.
   - **Planificación:** FCFS, LIFO, SJF, Round Robin o Prioridades. LIFO no tiene casillas propias y apaga las prioridades. En los demás, solo aparecen las casillas que influyen: el quantum en Round Robin; la expropiación en SJF o si hay prioridades, y el aging si hay prioridades. Debajo están el largo plazo (grado de multiprogramación), el mediano plazo y el paso por ZOMBIE.
   - **MMU y memoria paginada:** tamaño de página (potencia de 2), marcos para procesos y marcos del SO.
   - **Ampliación** (cerrada): periodo del timer, reemplazo, alcance y TLB. Se abre sola si el escenario cambia alguna de estas opciones.
2. **Simulación.** Arriba quedan siempre visibles los **algoritmos en uso**, los controles de reproducción y el paso actual con su porqué. Debajo hay 4 pestañas principales y, en segundo plano, 4 de detalle. Al reproducir, la página no se desplaza: solo se mueve la tabla de la pestaña abierta. *Cambiar algoritmos* vuelve a la configuración.

**Apariencia.** El visor sigue el sistema de diseño de [`design-system/simulador-so/MASTER.md`](../design-system/simulador-so/MASTER.md): tema oscuro por defecto y un botón (☀ / ☾) en la cabecera para el tema claro, útil con proyector; la elección se recuerda en cada navegador. Las fuentes (IBM Plex Sans y JetBrains Mono) se cargan de Google Fonts; sin internet se usan las del sistema.

**Sin servidor:** `py -m simulador ESCENARIO --visor --abrir` abre `visor/index.html` con la traza de ese escenario. La pantalla de configuración muestra entonces los algoritmos de esa traza, pero no puede simular otros. El botón *Cargar traza JSON* abre un archivo generado con `--traza`.

| Pestaña | Qué muestra |
|---|---|
| **Procesos** | El mapa de estados, con la última transición resaltada y su causa, y en qué cola está cada proceso. A un lado está la **memoria por frames**: registro inicial y final, proceso, si el frame está ocupado o libre, y estado del proceso. Lo que cambió en el paso actual aparece resaltado. La CPU muestra su proceso, el quantum y el porcentaje procesado. ZOMBIE y los suspendidos aparecen solo si la configuración los usa |
| **Scheduler y dispatcher** | **1.** Cuáles de los 5 momentos ocurrieron (Planificación, diap. 9). **2.** El scheduler: algoritmo, criterio, candidatos en el orden de la cola y el elegido, o por qué no cambia de proceso. **3.** El dispatcher (diap. 6): sus 4 pasos, con el PCB del proceso que sale y el del que entra. Abajo están los planificadores de largo, mediano y corto plazo |
| **Interrupciones** | La última interrupción en 4 pasos: evento, vector y clase, rutina que la atiende y resultado. También las del mismo tick en orden, los contadores por tipo, y una tabla **por proceso y tipo** que se actualiza al avanzar. Las secundarias aparecen solo si ocurren, así que el total siempre cuadra |
| **MMU** | La última traducción, en hexadecimal y binario: VA → página (VPN) y offset → tabla de páginas → marco (PFN) → PA. La tabla incluye las páginas ausentes (presente = 0) y sigue al proceso del último acceso, o al que se elija. También muestra las 7 etapas del último fallo de página y el mapa por frames: registro inicial y final, proceso, estado del frame y estado del proceso. **Si no hay proceso dice SO:** con *Ocupado*, el frame está reservado para el sistema; con *Libre*, está vacío y se puede asignar. Los bits R y M aparecen si hay reemplazos, y la TLB si está activada |
| Línea de tiempo | **Se llena en vivo:** muestra hasta el paso actual, y lo que aún no ocurre queda vacío. Al final se ve completa. Cada proceso tiene una fila con su estado y, debajo, otra con **cada interrupción** asociada a él. Las del sistema van en la última fila. La leyenda explica las letras. Clic en una letra para ir a esa interrupción, o en una columna para ir a ese tick |
| PCB | PID, estado, PC, prioridad, ráfaga, restante, CPU usada, quantum, espera, interrupciones, cambios de contexto, E/S, clase y padre. Clic en una fila para ver su tabla de páginas en *MMU* |
| Historial y métricas | Los procesos finalizados (tiempo final, retorno, espera, respuesta y cómo terminaron) y las métricas en vivo: uso de CPU, throughput, **promedios de espera, retorno y respuesta**, y cambios de contexto. Los promedios coinciden con los de la consola |
| Bitácora | Todos los pasos; clic para ir a uno |

| Control | Botón | Teclado |
|---|---|---|
| Paso siguiente / anterior | ▷ / ◁ | → / ← |
| Primer / último paso | ⏮ / ⏭ | Inicio / Fin |
| Reproducir / pausar | **Reproducir** | Espacio |
| Velocidad | lista *Velocidad*, de 0,5× a 20× | — |
| Ir a un paso | barra de posición, fila de la bitácora o columna de la línea de tiempo | — |
| Cambiar de pestaña | clic | con el foco en una pestaña: → / ←, Inicio, Fin |

Los problemas frecuentes al prenderlo (carpeta equivocada, puerto ocupado, página 404, versión vieja en caché) están en la sección *Errores comunes* de la [guía rápida](GUIA_RAPIDA.md#6-errores-comunes).

### 2.3 Resumen y archivo de traza

```bash
py -m simulador escenarios/d1_demo_central.json --modo resumen --traza trazas/demo.json
```

## 3. Parámetros

Todos se pueden poner en la sección `config` del JSON o en la línea de comandos (los guiones bajos pasan a guiones: `periodo_timer` → `--periodo-timer`). La línea de comandos tiene prioridad.

### 3.1 Planificación

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `planificador` | `FCFS`, `LIFO`, `SJF`, `RR`, `PRIORIDAD` | `RR` | Criterio de elección. `LIFO`: el último que entró a la cola sale primero (como el ejemplo del profesor) |
| `quantum` | entero ≥ 1 | 4 | Solo RR |
| `expropiativo` | `si`, `no` | según el algoritmo | Expropiación por llegada: SJF expropiativo = SRTF; PRIORIDAD lo es por defecto |
| `prioridad` | `off`, `fija`, `dinamica` | `off` | Se combina con **cualquier** algoritmo (RR + prioridades = `--prioridad fija`). Menor número = mayor prioridad. `dinamica`: baja la prioridad de quien usa mucha CPU y sube la de quien se bloquea por E/S |
| `aging` | entero ≥ 0 | 0 | Cada N ticks en LISTO la prioridad mejora 1 nivel |
| `grado_multiprogramacion` | entero ≥ 0 | 0 (sin límite) | Planificador de largo plazo: máximo de procesos en memoria |
| `mediano_plazo` | `off`, `on` | `off` | Planificador de mediano plazo: suspende procesos (a swap) cuando un nuevo no entra y hay un bloqueado ocupando lugar, o cuando la demanda D = Σ\|W(t, Δ)\| supera los marcos (hiperpaginación); los reanuda cuando vuelven a caber. Estados SUSPENDIDO_LISTO y SUSPENDIDO_BLOQUEADO (T9–T12). La copia a swap no consume ticks |

### 3.2 Tiempos y procesos

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `politica_zombie` | `inmediata`, `recolector` | `inmediata` | `recolector`: al terminar, el proceso pasa a ZOMBIE y conserva su PCB y su memoria hasta que init lo recoge (ver [5.3](#53-cómo-explicar-zombie)). La demo central lo usa |
| `recolector_ticks` | entero ≥ 1 | 1 | Ticks como zombie antes de la recolección. Cada proceso los cuenta por separado, sin esperar a los demás. Se revisa en cada interrupción del timer |
| `periodo_timer` | entero ≥ 1 | 1 | Ticks entre interrupciones del temporizador |
| `latencia_read`, `latencia_fallo`, `latencia_swap` | enteros | 4, 3, 2 | Duración de la lectura, de la carga de página y de la escritura a swap |

### 3.3 Memoria

| Parámetro | Valores | Por defecto | Efecto |
|---|---|---|---|
| `marcos` | entero ≥ 1 | 3 | Marcos para procesos. Si no quedan libres, hay que reemplazar una página |
| `marcos_so` | entero ≥ 0 | 0 | Marcos reservados al SO al inicio de la memoria |
| `tamano_marco` | potencia de 2, desde 16 | 4096 | Tamaño en bytes de la página y del marco. Debe ser potencia de 2 para que la MMU separe el offset por bits |
| `reemplazo` | `FIFO`, `LRU`, `OPTIMO`, `CLOCK` | `LRU` | Algoritmo de reemplazo |
| `alcance` | `global`, `local` | `global` | Con `local`, un proceso solo reemplaza sus propias páginas |
| `tlb` | entero ≥ 0 | 0 (sin TLB) | Entradas de la TLB |
| `pagina_0_residente_al_admitir` | `true`, `false` | `true` | Carga la página 0 al admitir |
| `ws_delta` | entero | 6 | Ventana del conjunto de trabajo |

## 4. Escribir un escenario

```json
{
  "nombre": "Mi escenario",
  "config": { "planificador": "SJF", "marcos": 4 },
  "procesos": [
    { "pid": "P1", "llegada": 0, "burst": 7, "prioridad": 2 },
    { "pid": "P2", "llegada": 2, "burst": 4, "tamano": 8192, "es": [2] },
    { "pid": "P3", "llegada": 3, "guion": ["cpu:0", "write:@4200", "read:0", "cpu:1", "exit:1"] }
  ],
  "eventos_externos": [ { "tick": 5, "tipo": "KILL", "pid": "P1" }, { "tick": 8, "tipo": "NMI" } ]
}
```

- **Notación corta:** `burst` (ticks de CPU), `tamano` (bytes; define cuántas páginas usa), `prioridad`, `llegada` y, si hace E/S, `es` (después de qué tick de su ráfaga lee del disco). Las direcciones de cómputo avanzan de 4 en 4 bytes dentro de cada página, así que la MMU también muestra offsets distintos de 0.
- **Guion (solo en el JSON, no se edita en el visor):** `cpu:p` cómputo en la página *p* · `write:p` escritura (activa el bit M) · `read:p` lectura de disco · `syscall:p:getpid` llamada sin espera · `div0:p` división por cero · `exit:p` fin. En lugar de la página se puede dar una dirección: `cpu:@13322`.
- **Eventos externos:** `NMI`, `KILL` (con `pid`), `MASCARA` y `DESMASCARA` (escriben IRQ14 en el IMR: mientras está enmascarada, los fines de disco esperan en el IRR; todo `MASCARA` necesita un `DESMASCARA` posterior).
- **Límites:** hasta 50 procesos y 5000 instrucciones en total, PID de hasta 12 caracteres (letra inicial; no se permiten `SO`, `SISTEMA` ni `INIT`) y `max_ticks` ≤ 20 000. Cualquier dato inválido da un mensaje que dice qué campo corregir.

## 5. Escenarios incluidos

La carpeta `escenarios/` tiene los **9** de la lista del visor: la demo central, uno por cada algoritmo, la MMU, la señal kill y E1.

| Archivo | Muestra | Prueba con |
|---|---|---|
| `d1_demo_central.json` | **Todo lo principal:** RR q=3, E/S, un fallo de página sin reemplazo, los 5 momentos del scheduler y los 3 procesos en ZOMBIE. 17 ticks y 4 tipos de interrupción | `--planificador FCFS`, `--politica-zombie inmediata` |
| `p1_fcfs_diapositiva.json` | **FCFS**, el ejemplo de la diap. 14 (espera promedio 17) | — |
| `p9_lifo.json` | **LIFO:** P1, P4, P3, P2 (espera promedio 4,75). No está en el PDF de planificación: viene del ejemplo en Java del profesor | `--planificador FCFS` |
| `p2_sjf_diapositiva.json` | **SJF**, el ejemplo de las diap. 17 y 18 (espera 4; expropiativo, 3) | `--expropiativo si` |
| `s1_dos_cpu_bound.json` | **Round Robin** con quantum 4 y el cambio de contexto entre dos procesos | `--quantum 2` |
| `p3_prioridad_inversa_cpu.json` | **Prioridades** dinámicas: un CPU-bound con prioridad alta frente a un I/O-bound | `--prioridad fija` frente a `dinamica` |
| `g1_mmu_guia_profesor.json` | **MMU:** la guía del profesor, con su misma tabla: 0x1A3FF → página 0x1A → marco 0x0B → 0x0B3FF. Antes, las 4 páginas se cargan con fallos de página | `--tlb 2` |
| `p7_zombie_kill.json` | **ZOMBIE y señal kill** a P3 en t=5 | `--politica-zombie inmediata` |
| `e1_tres_procesos_rr4.json` | **E1, el ejemplo del informe:** RR q=4, 3 marcos y LRU. Incluye las 6 transiciones, un fallo de página con reemplazo, una NMI (t=12) y una **división entre cero** (t=13). 23 ticks, 90 pasos y 35 interrupciones | — |

Otros 13 casos están en `pruebas/escenarios/`. No aparecen en el visor: las pruebas usan 12, y `x_matriz_procesos` genera parte de la matriz. Se pueden abrir desde la consola, por ejemplo: `py -m simulador pruebas/escenarios/i1_todas_las_interrupciones.json`.

| Caso | Qué comprueba |
|---|---|
| `i1` | Los 8 tipos de interrupción, NMI con IF=0 e IRQ14 enmascarada |
| `p4`, `p5` | RR con prioridades y aging |
| `p8`, `p10`, `p11` | Largo plazo, mediano plazo contra la hiperpaginación (32 → 9 fallos) y mediano plazo para admitir a otro |
| `m1`, `m3`, `m4`, `s3b` | Reemplazo de la Semana 14, TLB y bits R y M, swap y Belady |
| `s6`, `s8` | FCFS frente a RR (diap. 25) e hiperpaginación |
| `x_matriz_procesos` | Procesos de la matriz de combinaciones |

### 5.1 Qué escenario muestra cada interrupción

| Interrupción | Vector | Clase | Dónde verla |
|---|---|---|---|
| **Timer (IRQ0)** | 0x20 | Hardware (asíncrona) | Todos los del visor |
| **Disco / DMA (IRQ14)** | 0x2E | Hardware (asíncrona) | `d1`, `p3`, `g1`, `e1` |
| **Llamada al sistema (INT 0x80)** | 0x80 | Software (síncrona) | Todos los del visor |
| **Fallo de página** | 14 | Excepción (síncrona) | `d1`, `g1`, `e1` |
| **Señal (kill)** | SIG (interno) | Señal de software | `p7` |
| NMI | 2 | Hardware, no enmascarable | `e1`, `i1` |
| Violación de protección | 13 | Excepción (síncrona) | `i1` |
| Error de división | 0 | Excepción (síncrona) | `e1`, `i1` |

Las cinco en negrita son las principales, y todas aparecen en la lista del visor. `e1` también está en la lista; `i1` está en `pruebas/escenarios/`. Cuatro de ellas son las que la diapositiva 4 (Planificación) asocia con el despachador: reloj, E/S, llamadas al sistema y señales. La quinta, el fallo de página, conecta las interrupciones con la MMU. `SIG` es un identificador interno del simulador, no un vector real.

### 5.2 Qué poner en cada casilla

Para practicar, elija **Empezar desde cero** y llene solo lo que dice la tabla. Deje lo demás como aparece: 6 marcos, 0 marcos del SO, páginas de 4096 B, tamaño vacío y sin E/S. Los procesos se escriben como (llegada, burst). Con estos valores no hay reemplazos de página.

| Para mostrar | Procesos | Opciones | Resultado |
|---|---|---|---|
| **FCFS** | P1 (0, 24), P2 (0, 3), P3 (0, 3) | FCFS | Espera promedio 17 |
| **LIFO** | P1 (0, 5), P2 (1, 3), P3 (2, 2), P4 (3, 4) | LIFO | Orden P1, P4, P3, P2; espera promedio 4,75 |
| **SJF** | P1 (0, 7), P2 (2, 4), P3 (4, 1), P4 (5, 4) | SJF, expropiativo *no* (o *sí*) | Espera promedio 4 (o 3) |
| **Round Robin** | A (0, 8), B (0, 8) | RR, quantum 4 | A termina en t=12 y B en t=16 |
| **Prioridades** | CPU (0, 20) con prioridad 1; IO (0, 5) con prioridad 3 y E/S `1, 2, 3, 4` | Prioridades, *dinámica*, expropiativo *sí*, aging 0 | Espera promedio 8 |
| **RR con prioridades** | P1 (0, 6), P2 (0, 5), P3 (0, 4) y P4 (0, 5), con prioridades 3, 1, 2 y 1 | RR, quantum 3, prioridad *fija*, expropiativo *no*, aging 0 | Terminan P2 (t=8), P4 (10), P3 (14) y P1 (20) |
| **Largo plazo** | P1 a P4, todos (0, 3) | RR, quantum 2, máximo de procesos 2 | P3 y P4 esperan en NUEVO |
| **Mediano plazo** | P1 (0, 4) con E/S `1`, P2 (0, 9), P3 (3, 4) | RR, quantum 3, máximo de procesos 2, mediano plazo *activado* | P1 sale de memoria y vuelve (T10, T11 y T12). P3 termina en t=12; con mediano plazo desactivado, en t=18 |
| **ZOMBIE** | A (0, 8), B (0, 8) | RR, quantum 4, al terminar *pasar por ZOMBIE*, 1 tick | A pasa por T7 (t=12) y T8 (t=13), aunque B siga ejecutándose. B, en t=16 y t=17 |

Hay cuatro casos que no se pueden hacer con las casillas, así que tienen su propio escenario: direcciones exactas (*MMU: guía del profesor*) y un `kill` en un tick exacto (*ZOMBIE y señal kill*).

Los otros dos son la **división entre cero** y la **NMI**. Para mostrarlas, elija el escenario **E1** y no pulse *Editar*.

### 5.3 Cómo explicar ZOMBIE

Un proceso zombie **ya terminó de ejecutarse**, pero todavía no se ha recogido su estado de salida. Suele durar poco, aunque puede durar más si nadie lo recoge. **Cuándo se libera su memoria depende del sistema:**

| | Linux | xv6 (sistema para enseñar) | Este simulador |
|---|---|---|---|
| **Memoria** | El proceso la suelta antes de quedar como ZOMBIE (si la comparte con otros, puede seguir en uso) | Se libera con `wait()` | Se libera en T8, cuando `init` lo recoge |
| **Qué queda** | Información mínima: PID, estado de salida y recursos usados | Su entrada en la tabla de procesos y su memoria | PCB y memoria |
| **Quién lo recoge** | Su padre o, si este ya terminó, normalmente `init` | Su padre o, si este ya terminó, `init` | `init`, que aquí es el padre de todos |

El simulador usa un modelo **parecido** al de xv6, no idéntico: no simula archivos abiertos, e `init` recoge al proceso después de los ticks configurados, sin una llamada real a `wait()`. Coincide con el resumen de las **acotaciones del profesor**, que describe ZOMBIE así: *finalizado el proceso, sus recursos aún no son liberados*. También encaja con la Sesión 6 (Gestión de Proceso, diap. 9), donde el SO recupera los recursos en **Terminado**. En cambio, el Informe de Gestión de Procesos (p. 9) describe un modelo como el de Linux: el zombie conserva *información mínima*.

**Dónde verlo:** en la pestaña *MMU*, los marcos del proceso siguen ocupados en ZOMBIE (T7) y quedan libres al pasar a Terminado (T8).

**Fuentes:** [`wait(2)`, manual de Linux](https://www.man7.org/linux/man-pages/man2/waitpid.2.html) · [`exit.c`, kernel de Linux](https://raw.githubusercontent.com/torvalds/linux/master/kernel/exit.c) · `proc.c` de xv6, en [x86](https://raw.githubusercontent.com/mit-pdos/xv6-public/master/proc.c) y [RISC-V](https://raw.githubusercontent.com/mit-pdos/xv6-riscv/riscv/kernel/proc.c) · [OSTEP, capítulo sobre procesos](https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-intro.pdf). OSTEP explica el estado ZOMBIE y `wait()`, pero no dice cuándo se libera la memoria.

## 6. Cambios en vivo (lo que puede pedir el profesor)

| Pedido | Cómo se hace | Qué mirar |
|---|---|---|
| **RR con prioridades** | Receta de la sección 5.2, o `--planificador RR --prioridad fija` con procesos de distinta prioridad | El scheduler elige por prioridad y RR expropia por quantum |
| **Agregar el estado zombie** | `--politica-zombie recolector` (para verlo más tiempo, `--recolector-ticks 3`), o *Al terminar un proceso* en el visor | Mapa de estados con ZOMBIE; en la pestaña *MMU*, sus frames siguen ocupados |
| **Prioridad inversa al uso de CPU** | `--prioridad dinamica` (+ `--aging 4`) | Pasos SCHED "prioridad dinámica" y "aging" |
| **SJF expropiativo** | `--planificador SJF --expropiativo si` | Pasos TRANS "expropiación" en los momentos 3 y 4 |
| **Cambiar el tamaño de página** | `--tamano-marco 256`, o el bloque *MMU y memoria paginada* del visor | Pestaña *MMU*: cambia cuántos bits ocupan la página y el offset |
| **Cambiar el reemplazo** | `--marcos 2 --reemplazo CLOCK --alcance local --tlb 4`, o *Ampliación* en el visor | Pestaña *MMU*: bits R y M y TLB. Solo hay reemplazo si no quedan marcos libres |
| **Limitar la multiprogramación** | `--grado-multiprogramacion 2` | Cola de nuevos y pasos del planificador de largo plazo |
| **Planificador de mediano plazo** | Receta de la sección 5.2, o `--mediano-plazo on --grado-multiprogramacion 2` | Estados suspendidos en el mapa, la cola de suspendidos y el bloque del mediano plazo en *Scheduler y dispatcher* |
| **LIFO** | `--planificador LIFO`, o la tarjeta LIFO del visor (sin más opciones) | El scheduler elige al último que entró a la cola |
| **Enmascarar una interrupción** | eventos `MASCARA` / `DESMASCARA` (escenario `i1`) | Pasos del controlador con el IMR; las IRQ14 esperan y se atienden al quitar la máscara |

### 6.1 Cambios de código (si el pedido no es un parámetro)

| Pedido | Dónde | Cómo |
|---|---|---|
| **Nuevo estado o transición** | `simulador/modelos.py` | Agregar el valor a `Estado` y la fila a `TRANSICIONES` (origen, destino → id, rótulo). Para dibujarlo, una posición en `POS` y una ruta en `RUTAS` de `visor/visor.js` |
| **Nuevo algoritmo de planificación** | `simulador/planificacion/base.py` | Una entrada en `ALGORITMOS` (criterio, quantum, expropiativo). Config, CLI y visor la leen solos. Si el criterio es nuevo, también hay que programarlo en `Planificador` |
| **Nueva política de reemplazo** | `simulador/memoria/reemplazo.py` | Una función y su entrada en `POLITICAS` y `CRITERIOS` |
| **Nuevo tipo de interrupción** | `modelos.TipoInt`, `ivt.ENTRADAS` (con su clase y descripción) y una ISR en `isr.py` | El contador y la pestaña *Interrupciones* la muestran solos. Para la línea de tiempo, una letra en `TIPOS_INT` de `visor/visor.js` |

## 7. Cómo leer el resumen

- **Interrupciones por proceso y tipo:** cada interrupción se atribuye a un proceso o al Sistema; la fila TOTAL debe cuadrar (invariantes "OK").
- **ISR del timer A/B/C/D:** continúa / expropia / renueva el quantum / sin proceso.
- **Expropiaciones:** por quantum (timer) y por llegada o prioridad.
- **Memoria:** fallos, reemplazos, escrituras a swap, tasa de fallos y EAT; con TLB, aciertos, fallos y hit ratio.
- **Métricas:** espera, retorno, respuesta, utilización de CPU y throughput (los cinco criterios de la Sesión 6 – Planificación).
- **Mediano plazo:** suspensiones y reanudaciones.
- **ATENCIÓN … max_ticks:** la simulación se detuvo en el tope sin que terminaran todos los procesos (súbalo con `max_ticks` en el JSON).

## 8. Pruebas y matriz

```bash
py -m unittest discover -s pruebas -t pruebas
py docs/herramientas/matriz.py
py docs/herramientas/exportar_traza.py
py pruebas/test_robustez.py 3000
```

- La primera corre las **96 pruebas automáticas**: la traza dorada de E1, los ejemplos de las diapositivas, la guía de la MMU, cada algoritmo y opción, 250 escenarios aleatorios, todos los escenarios con cada algoritmo (salvo `s6`, que se prueba aparte) y las entradas inválidas.
- La segunda regenera `docs/MATRIZ_COMBINACIONES.md`; la tercera, `docs/TRAZA_E1.md` (la traza de E1 en tablas, para el informe).
- La cuarta es una búsqueda larga de errores con N escenarios aleatorios. Comprueba que nada se caiga, que todo termine, que los contadores cuadren y que no queden marcos ni operaciones de disco pendientes. También revisa que ninguna CPU quede ociosa con procesos listos, que cada despacho coincida con su decisión y que cada traducción de la MMU sea correcta.
