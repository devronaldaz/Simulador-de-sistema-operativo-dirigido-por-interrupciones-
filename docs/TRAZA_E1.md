# Traza del escenario: E1 - tres procesos, Round Robin q=4, 3 marcos, LRU

Generada con `python docs/herramientas/exportar_traza.py` a partir de `escenarios/e1_tres_procesos_rr4.json`. Cada fila es un paso atómico de la bitácora (opción A): estado antes, estado después y causa.

## Resumen

- Planificador: **RR** · ticks: **23** · pasos: **90** · interrupciones: **35** · cambios de contexto: **7**
- Fallos de página: 1 · reemplazos: 1 · expropiaciones por quantum: 2
- Promedios: espera 7.0 · retorno 17.0 · respuesta 2.67 · uso de CPU 95.7 % · throughput 0.13 procesos/tick
- Invariantes del contador: OK

## Interrupciones por proceso y tipo (R4)

| Proceso | TIMER | ES_DMA | SYSCALL | FALLO_PAG | EXCEPCION | NMI | WORST_TIME | SENAL | PROTECCION | Total |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| P1 | 9 | 1 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 13 |
| P2 | 4 | 1 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |
| P3 | 5 | 0 | 2 | 0 | 1 | 1 | 0 | 0 | 0 | 9 |
| SISTEMA | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| **Total** | **23** | **2** | **7** | **1** | **1** | **1** | **0** | **0** | **0** | **35** |

## Métricas por proceso

| Proceso | Llegada | Fin | Retorno | Espera | Respuesta | Clase |
|---|--:|--:|--:|--:|--:|---|
| P1 | 0 | 23 | 23 | 9 | 0 | CPU-bound |
| P2 | 0 | 17 | 17 | 7 | 4 | I/O-bound |
| P3 | 2 | 13 | 11 | 5 | 4 | CPU-bound |

## Traza paso a paso

| Paso | t | Tipo | INT | Componente | Antes | Después | Transición | Causa |
|--:|--:|---|--:|---|---|---|---|---|
| 1 | 0 | INT | 1 | Ctrl. de interrupciones | init ejecuta INT 0x80 (spawn P1) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: se pide crear P1 (equivale a fork+exec; su padre es init). [INT #1] |
| 2 | 0 | MEM | 1 | Gestor de memoria | M0:libre | M0:P1.0 |  | El cargador deja residente la página 0 (código inicial) de P1 en el marco M0 (direcciones físicas 0x0–0xFFF). |
| 3 | 0 | TRANS | 1 | Gestor de procesos | P1: NUEVO · en creación · cola listos [] | P1: LISTO · cola listos [P1] | T1: P1 NUEVO → LISTO | Admisión: el SO creó el PCB de P1 y completó su preparación; entra al final de la cola de listos. |
| 4 | 0 | INT | 2 | Ctrl. de interrupciones | init ejecuta INT 0x80 (spawn P2) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: se pide crear P2 (equivale a fork+exec; su padre es init). [INT #2] |
| 5 | 0 | MEM | 2 | Gestor de memoria | M1:libre | M1:P2.0 |  | El cargador deja residente la página 0 (código inicial) de P2 en el marco M1 (direcciones físicas 0x1000–0x1FFF). |
| 6 | 0 | TRANS | 2 | Gestor de procesos | P2: NUEVO · en creación · cola listos [P1] | P2: LISTO · cola listos [P1, P2] | T1: P2 NUEVO → LISTO | Admisión: el SO creó el PCB de P2 y completó su preparación; entra al final de la cola de listos. |
| 7 | 0 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P1, P2] | elegido: P1 |  | Momento de planificación 4 · se creó P2. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P1, P2 → elige a P1. |
| 8 | 0 | TRANS |  | Despachador (cambio de contexto) | P1: LISTO · cola listos [P1, P2] | P1: EJECUTANDO · CPU=P1 · cola listos [P2] | T2: P1 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P1 desde su PCB (PC=0, PTBR → tabla de páginas de P1); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=0. Quantum asignado: 4. |
| 9 | 1 | EXEC |  | CPU | P1: PC=0 | P1: PC=1 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 0 → PA=0 (0x0); uso del marco = t1. |
| 10 | 1 | INT | 3 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #3] |
| 11 | 2 | EXEC |  | CPU | P1: PC=1 | P1: PC=2 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 0 → PA=0 (0x0); uso del marco = t2. |
| 12 | 2 | INT | 4 | Ctrl. de interrupciones | init ejecuta INT 0x80 (spawn P3) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: se pide crear P3 (equivale a fork+exec; su padre es init). [INT #4] |
| 13 | 2 | MEM | 4 | Gestor de memoria | M2:libre | M2:P3.0 |  | El cargador deja residente la página 0 (código inicial) de P3 en el marco M2 (direcciones físicas 0x2000–0x2FFF). |
| 14 | 2 | TRANS | 4 | Gestor de procesos | P3: NUEVO · en creación · cola listos [P2] | P3: LISTO · cola listos [P2, P3] | T1: P3 NUEVO → LISTO | Admisión: el SO creó el PCB de P3 y completó su preparación; entra al final de la cola de listos. |
| 15 | 2 | INT | 5 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 2/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #5] |
| 16 | 3 | EXEC |  | CPU | P1: PC=2 | P1: PC=3 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 0 → PA=0 (0x0); uso del marco = t3. |
| 17 | 3 | INT | 6 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 3/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #6] |
| 18 | 4 | EXEC |  | CPU | P1: PC=3 | P1: PC=4 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 0 → PA=0 (0x0); uso del marco = t4. |
| 19 | 4 | INT | 7 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; quantum agotado |  | Timer: quantum de P1 agotado (4/4). [INT #7] |
| 20 | 4 | TRANS | 7 | Planificador RR (cambio de contexto) | P1: EJECUTANDO · CPU=P1 · cola listos [P2, P3] | P1: LISTO · CPU libre · cola listos [P2, P3, P1] | T3: P1 EJECUTANDO → LISTO | Interrupción del timer (IRQ0); quantum agotado (4/4); hay listos [P2, P3] (el próximo según RR es P2), así que se expropia la CPU y se guarda el contexto de P1 (PC=4) en su PCB. |
| 21 | 4 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P2, P3, P1] | elegido: P2 |  | Momento de planificación 2 · P1 pasó de ejecutando a listo. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P2, P3, P1 → elige a P2. |
| 22 | 4 | TRANS |  | Despachador (cambio de contexto) | P2: LISTO · cola listos [P2, P3, P1] | P2: EJECUTANDO · CPU=P2 · cola listos [P3, P1] | T2: P2 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P2 desde su PCB (PC=0, PTBR → tabla de páginas de P2); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=0. Quantum asignado: 4. |
| 23 | 5 | EXEC |  | CPU | P2: PC=0 | P2: PC=1 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 1 → PA=4096 (0x1000); uso del marco = t5. |
| 24 | 5 | INT | 8 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P2 | IRQ0 → ISR timer; P2 continúa |  | Timer: P2 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #8] |
| 25 | 6 | INT | 9 | Ctrl. de interrupciones | P2 ejecuta INT 0x80 (read) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: P2 pide read(); cambio de modo usuario→kernel. [INT #9] |
| 26 | 6 | TRANS | 9 | Gestor de procesos | P2: EJECUTANDO · CPU=P2 · cola disco [] | P2: BLOQUEADO · CPU libre · cola disco [P2] | T4: P2 EJECUTANDO → BLOQUEADO | read() bloqueante: el disco tarda 4 ticks; P2 espera el evento «fin de E/S» (llegará en t=10). |
| 27 | 6 | INT | 10 | Ctrl. de interrupciones | IRR={IRQ0} · CPU libre | IRQ0 → ISR timer; sin proceso en CPU |  | Timer: no hay proceso en CPU en este instante; la interrupción se atribuye al Sistema. [INT #10] |
| 28 | 6 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P3, P1] | elegido: P3 |  | Momento de planificación 1 · P2 se bloqueó. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P3, P1 → elige a P3. |
| 29 | 6 | TRANS |  | Despachador (cambio de contexto) | P3: LISTO · cola listos [P3, P1] | P3: EJECUTANDO · CPU=P3 · cola listos [P1] | T2: P3 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P3 desde su PCB (PC=0, PTBR → tabla de páginas de P3); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=0. Quantum asignado: 4. |
| 30 | 7 | EXEC |  | CPU | P3: PC=0 | P3: PC=1 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 2 → PA=8192 (0x2000); uso del marco = t7. |
| 31 | 7 | INT | 11 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P3 | IRQ0 → ISR timer; P3 continúa |  | Timer: P3 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #11] |
| 32 | 8 | INT | 12 | Ctrl. de interrupciones | P3 ejecuta INT 0x80 (getpid) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: P3 pide getpid(); cambio de modo usuario→kernel. [INT #12] |
| 33 | 8 | SCHED | 12 | Planificador | CPU=P3 | CPU=P3 (sin cambio) |  | getpid() se resolvió dentro del kernel sin esperar: la ISR retorna (IRET) al mismo proceso. Hubo cambio de modo, no cambio de contexto. |
| 34 | 8 | INT | 13 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P3 | IRQ0 → ISR timer; P3 continúa |  | Timer: P3 lleva 2/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #13] |
| 35 | 9 | EXEC |  | CPU | P3: PC=2 | P3: PC=3 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 2 → PA=8192 (0x2000); uso del marco = t9. |
| 36 | 9 | INT | 14 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P3 | IRQ0 → ISR timer; P3 continúa |  | Timer: P3 lleva 3/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #14] |
| 37 | 10 | EXEC |  | CPU | P3: PC=3 | P3: PC=4 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 2 → PA=8192 (0x2000); uso del marco = t10. |
| 38 | 10 | INT | 15 | Ctrl. de interrupciones | IRR={IRQ0, IRQ14} · CPU=P3 | IRQ0 → ISR timer; quantum agotado |  | Timer: quantum de P3 agotado (4/4); IRQ14 espera en el IRR (IF=0 durante la ISR). [INT #15] |
| 39 | 10 | TRANS | 15 | Planificador RR (cambio de contexto) | P3: EJECUTANDO · CPU=P3 · cola listos [P1] | P3: LISTO · CPU libre · cola listos [P1, P3] | T3: P3 EJECUTANDO → LISTO | Interrupción del timer (IRQ0); quantum agotado (4/4); hay listos [P1] (el próximo según RR es P1), así que se expropia la CPU y se guarda el contexto de P3 (PC=4) en su PCB. |
| 40 | 10 | INT | 16 | Ctrl. de interrupciones | IRQ14 pendiente; llegó el EOI de IRQ0 | IRQ14 → ISR de fin de E/S/DMA |  | El disco avisa que terminó la lectura pedida por P2. [INT #16] |
| 41 | 10 | TRANS | 16 | Gestor de procesos | P2: BLOQUEADO · cola disco [P2] · cola listos [P1, P3] | P2: LISTO · cola disco [] · cola listos [P1, P3, P2] | T5: P2 BLOQUEADO → LISTO | Fin de E/S (IRQ14): ocurrió el evento que P2 esperaba; vuelve a la cola de listos, no a la CPU. |
| 42 | 10 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P1, P3, P2] | elegido: P1 |  | Momento de planificación 3 · P2 pasó de bloqueado a listo por fin de E/S. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P1, P3, P2 → elige a P1. |
| 43 | 10 | TRANS |  | Despachador (cambio de contexto) | P1: LISTO · cola listos [P1, P3, P2] | P1: EJECUTANDO · CPU=P1 · cola listos [P3, P2] | T2: P1 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P1 desde su PCB (PC=4, PTBR → tabla de páginas de P1); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=4. Quantum asignado: 4. |
| 44 | 11 | INT | 17 | Ctrl. de interrupciones | P1 ejecuta cpu:1 (PC=4) | Vector 14 → ISR de fallo de página |  | Excepción síncrona (fault): MMU: VA=4096 → p=1, d=0 · PTE de la página 1: presente=0 → fallo de página. La instrucción no se completa y PC=4 se conserva para reintentarla. Pasos: validar → obtener marco → cargar → reanudar. [INT #17] |
| 45 | 11 | MEM | 17 | Gestor de memoria (LRU) | M0:P1.0 M1:P2.0 M2:P3.0 | M0:P1.0 invalidada |  | Reemplazo LRU: no hay marcos libres. Últimos usos: M0=t4, M1=t6, M2=t10. Víctima = P1.0 en M0 (la menos recientemente usada). Página limpia (M=0): se descarta sin escribir en swap. Se marca ausente en la tabla de P1. |
| 46 | 11 | MEM | 17 | Gestor de memoria | M0:P1.0 invalidada | M0:P1.1(cargando) M1:P2.0 M2:P3.0 |  | Se programa la transferencia DMA de P1.1 hacia M0; terminará en t=14 (IRQ14). |
| 47 | 11 | TRANS | 17 | Gestor de procesos | P1: EJECUTANDO · CPU=P1 · cola disco [] | P1: BLOQUEADO · CPU libre · cola disco [P1] | T4: P1 EJECUTANDO → BLOQUEADO | Fallo de página en P1.1: P1 debe esperar a que el DMA cargue la página (evento de E/S). |
| 48 | 11 | INT | 18 | Ctrl. de interrupciones | IRR={IRQ0} · CPU libre | IRQ0 → ISR timer; sin proceso en CPU |  | Timer: no hay proceso en CPU en este instante; la interrupción se atribuye al Sistema. [INT #18] |
| 49 | 11 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P3, P2] | elegido: P3 |  | Momento de planificación 1 · P1 se bloqueó. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P3, P2 → elige a P3. |
| 50 | 11 | TRANS |  | Despachador (cambio de contexto) | P3: LISTO · cola listos [P3, P2] | P3: EJECUTANDO · CPU=P3 · cola listos [P2] | T2: P3 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P3 desde su PCB (PC=4, PTBR → tabla de páginas de P3); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=4. Quantum asignado: 4. |
| 51 | 12 | EXEC |  | CPU | P3: PC=4 | P3: PC=5 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 2 → PA=8192 (0x2000); uso del marco = t12. |
| 52 | 12 | INT | 19 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P3 | IRQ0 → ISR timer; P3 continúa |  | Timer: P3 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #19] |
| 53 | 12 | INT | 20 | Ctrl. de interrupciones | ISR(IRQ0) en curso, IF=0 | NMI atendida (anidada) y ISR(IRQ0) reanudada |  | Llega una NMI durante la ISR del timer. IF=0 enmascara las IRQ normales pero NO la NMI: se atiende de inmediato (anidamiento); la rutina de emergencia solo registra el evento y retorna con IRET. [INT #20] |
| 54 | 13 | INT | 21 | Ctrl. de interrupciones | P3 ejecuta una división por cero | Vector 0 → ISR de excepción |  | Excepción síncrona: error aritmético irrecuperable en P3. [INT #21] |
| 55 | 13 | TRANS | 21 | Gestor de procesos | P3: EJECUTANDO · CPU=P3 | P3: TERMINADO · CPU libre | T6: P3 EJECUTANDO → TERMINADO | Excepción (vector 0): el SO termina a P3 de forma anormal. |
| 56 | 13 | MEM | 21 | Gestor de memoria | M2:P3.0 | M2:libre |  | P3 terminó: el SO libera los recursos asignados; M2 queda libre. |
| 57 | 13 | INT | 22 | Ctrl. de interrupciones | IRR={IRQ0} · CPU libre | IRQ0 → ISR timer; sin proceso en CPU |  | Timer: no hay proceso en CPU en este instante; la interrupción se atribuye al Sistema. [INT #22] |
| 58 | 13 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P2] | elegido: P2 |  | Momento de planificación 5 · P3 finalizó. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P2 → elige a P2. |
| 59 | 13 | TRANS |  | Despachador (cambio de contexto) | P2: LISTO · cola listos [P2] | P2: EJECUTANDO · CPU=P2 · cola listos [] | T2: P2 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P2 desde su PCB (PC=2, PTBR → tabla de páginas de P2); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=2. Quantum asignado: 4. |
| 60 | 14 | EXEC |  | CPU | P2: PC=2 | P2: PC=3 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 1 → PA=4096 (0x1000); uso del marco = t14. |
| 61 | 14 | INT | 23 | Ctrl. de interrupciones | IRR={IRQ0, IRQ14} · CPU=P2 | IRQ0 → ISR timer; P2 continúa |  | Timer: P2 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso); IRQ14 espera en el IRR (IF=0 durante la ISR). [INT #23] |
| 62 | 14 | INT | 24 | Ctrl. de interrupciones | IRQ14 pendiente; llegó el EOI de IRQ0 | IRQ14 → ISR de fin de E/S/DMA |  | El disco avisa que terminó la transferencia DMA de la página de P1. [INT #24] |
| 63 | 14 | MEM | 24 | Gestor de memoria | M0:P1.1(cargando) | M0:P1.1 |  | La página P1.1 queda residente; la tabla de páginas de P1 marca presente=1. |
| 64 | 14 | TRANS | 24 | Gestor de procesos | P1: BLOQUEADO · cola disco [P1] · cola listos [] | P1: LISTO · cola disco [] · cola listos [P1] | T5: P1 BLOQUEADO → LISTO | Fin de E/S/DMA (IRQ14): la página 1 de P1 ya está en memoria; P1 podrá reintentar la instrucción que falló. |
| 65 | 14 | SCHED | 24 | Planificador | CPU=P2 | CPU=P2 (sin cambio) |  | RR no expropia cuando un proceso pasa a listos: P2 conserva la CPU y le quedan 3/4 del quantum. Interrupción atendida sin cambio de proceso. |
| 66 | 15 | EXEC |  | CPU | P2: PC=3 | P2: PC=4 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 1 → PA=4096 (0x1000); uso del marco = t15. |
| 67 | 15 | INT | 25 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P2 | IRQ0 → ISR timer; P2 continúa |  | Timer: P2 lleva 2/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #25] |
| 68 | 16 | EXEC |  | CPU | P2: PC=4 | P2: PC=5 |  | Ejecuta cpu:0. MMU: VA=0 → p=0, d=0 · marco 1 → PA=4096 (0x1000); uso del marco = t16. |
| 69 | 16 | INT | 26 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P2 | IRQ0 → ISR timer; P2 continúa |  | Timer: P2 lleva 3/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #26] |
| 70 | 17 | INT | 27 | Ctrl. de interrupciones | P2 ejecuta INT 0x80 (exit) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: P2 pide exit(); cambio de modo usuario→kernel. [INT #27] |
| 71 | 17 | TRANS | 27 | Gestor de procesos | P2: EJECUTANDO · CPU=P2 | P2: TERMINADO · CPU libre | T6: P2 EJECUTANDO → TERMINADO | exit(): P2 ejecutó su última instrucción; salida normal. |
| 72 | 17 | MEM | 27 | Gestor de memoria | M1:P2.0 | M1:libre |  | P2 terminó: el SO libera los recursos asignados; M1 queda libre. |
| 73 | 17 | INT | 28 | Ctrl. de interrupciones | IRR={IRQ0} · CPU libre | IRQ0 → ISR timer; sin proceso en CPU |  | Timer: no hay proceso en CPU en este instante; la interrupción se atribuye al Sistema. [INT #28] |
| 74 | 17 | PLAN |  | Planificador de corto plazo (RR) | cola listos [P1] | elegido: P1 |  | Momento de planificación 5 · P2 finalizó. Criterio: orden de llegada a la cola (la cabeza). Candidatos: P1 → elige a P1. |
| 75 | 17 | TRANS |  | Despachador (cambio de contexto) | P1: LISTO · cola listos [P1] | P1: EJECUTANDO · CPU=P1 · cola listos [] | T2: P1 LISTO → EJECUTANDO | Despacho: (1) el contexto del proceso saliente ya quedó guardado en su PCB; (2) carga el contexto de P1 desde su PCB (PC=4, PTBR → tabla de páginas de P1); (3) cambia el bit de modo a usuario; (4) salta a la instrucción PC=4. Quantum asignado: 4. |
| 76 | 18 | EXEC |  | CPU | P1: PC=4 | P1: PC=5 |  | Ejecuta cpu:1. MMU: VA=4096 → p=1, d=0 · marco 0 → PA=0 (0x0); uso del marco = t18. REINTENTO de la instrucción que falló en t=11. |
| 77 | 18 | INT | 29 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #29] |
| 78 | 19 | EXEC |  | CPU | P1: PC=5 | P1: PC=6 |  | Ejecuta cpu:1. MMU: VA=4096 → p=1, d=0 · marco 0 → PA=0 (0x0); uso del marco = t19. |
| 79 | 19 | INT | 30 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 2/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #30] |
| 80 | 20 | EXEC |  | CPU | P1: PC=6 | P1: PC=7 |  | Ejecuta cpu:1. MMU: VA=4096 → p=1, d=0 · marco 0 → PA=0 (0x0); uso del marco = t20. |
| 81 | 20 | INT | 31 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 3/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #31] |
| 82 | 21 | EXEC |  | CPU | P1: PC=7 | P1: PC=8 |  | Ejecuta cpu:1. MMU: VA=4096 → p=1, d=0 · marco 0 → PA=0 (0x0); uso del marco = t21. |
| 83 | 21 | INT | 32 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: quantum de P1 agotado (4/4), pero la cola de listos está vacía: el planificador decide NO cambiar de proceso y renueva el quantum. [INT #32] |
| 84 | 22 | EXEC |  | CPU | P1: PC=8 | P1: PC=9 |  | Ejecuta cpu:1. MMU: VA=4096 → p=1, d=0 · marco 0 → PA=0 (0x0); uso del marco = t22. |
| 85 | 22 | INT | 33 | Ctrl. de interrupciones | IRR={IRQ0} · CPU=P1 | IRQ0 → ISR timer; P1 continúa |  | Timer: P1 lleva 1/4 del quantum; no se agota y la ISR retorna al mismo proceso (sin cambio de proceso). [INT #33] |
| 86 | 23 | INT | 34 | Ctrl. de interrupciones | P1 ejecuta INT 0x80 (exit) | Vector 0x80 → ISR de llamada al sistema |  | Trap síncrono: P1 pide exit(); cambio de modo usuario→kernel. [INT #34] |
| 87 | 23 | TRANS | 34 | Gestor de procesos | P1: EJECUTANDO · CPU=P1 | P1: TERMINADO · CPU libre | T6: P1 EJECUTANDO → TERMINADO | exit(): P1 ejecutó su última instrucción; salida normal. |
| 88 | 23 | MEM | 34 | Gestor de memoria | M0:P1.1 | M0:libre |  | P1 terminó: el SO libera los recursos asignados; M0 queda libre. |
| 89 | 23 | INT | 35 | Ctrl. de interrupciones | IRR={IRQ0} · CPU libre | IRQ0 → ISR timer; sin proceso en CPU |  | Timer: no hay proceso en CPU en este instante; la interrupción se atribuye al Sistema. [INT #35] |
| 90 | 23 | SCHED |  | Planificador | CPU libre · cola listos [] | CPU ociosa (proceso inactivo) |  | No hay procesos listos: la CPU queda ociosa hasta la próxima interrupción. |

## Colas al final de cada tick

| t | CPU | Listos | Disco | Estados |
|--:|---|---|---|---|
| 0 | CPU=P1 | [P2] | — | P1 EJECUTANDO, P2 LISTO, P3 NUEVO |
| 1 | CPU=P1 | [P2] | — | P1 EJECUTANDO, P2 LISTO, P3 NUEVO |
| 2 | CPU=P1 | [P2, P3] | — | P1 EJECUTANDO, P2 LISTO, P3 LISTO |
| 3 | CPU=P1 | [P2, P3] | — | P1 EJECUTANDO, P2 LISTO, P3 LISTO |
| 4 | CPU=P2 | [P3, P1] | — | P1 LISTO, P2 EJECUTANDO, P3 LISTO |
| 5 | CPU=P2 | [P3, P1] | — | P1 LISTO, P2 EJECUTANDO, P3 LISTO |
| 6 | CPU=P3 | [P1] | P2 hasta t=10 | P1 LISTO, P2 BLOQUEADO, P3 EJECUTANDO |
| 7 | CPU=P3 | [P1] | P2 hasta t=10 | P1 LISTO, P2 BLOQUEADO, P3 EJECUTANDO |
| 8 | CPU=P3 | [P1] | P2 hasta t=10 | P1 LISTO, P2 BLOQUEADO, P3 EJECUTANDO |
| 9 | CPU=P3 | [P1] | P2 hasta t=10 | P1 LISTO, P2 BLOQUEADO, P3 EJECUTANDO |
| 10 | CPU=P1 | [P3, P2] | — | P1 EJECUTANDO, P2 LISTO, P3 LISTO |
| 11 | CPU=P3 | [P2] | P1 hasta t=14 | P1 BLOQUEADO, P2 LISTO, P3 EJECUTANDO |
| 12 | CPU=P3 | [P2] | P1 hasta t=14 | P1 BLOQUEADO, P2 LISTO, P3 EJECUTANDO |
| 13 | CPU=P2 | [] | P1 hasta t=14 | P1 BLOQUEADO, P2 EJECUTANDO, P3 TERMINADO |
| 14 | CPU=P2 | [P1] | — | P1 LISTO, P2 EJECUTANDO, P3 TERMINADO |
| 15 | CPU=P2 | [P1] | — | P1 LISTO, P2 EJECUTANDO, P3 TERMINADO |
| 16 | CPU=P2 | [P1] | — | P1 LISTO, P2 EJECUTANDO, P3 TERMINADO |
| 17 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 18 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 19 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 20 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 21 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 22 | CPU=P1 | [] | — | P1 EJECUTANDO, P2 TERMINADO, P3 TERMINADO |
| 23 | CPU=libre | [] | — | P1 TERMINADO, P2 TERMINADO, P3 TERMINADO |
