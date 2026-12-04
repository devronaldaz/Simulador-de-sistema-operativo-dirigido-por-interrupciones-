# Estado del proyecto: simulador de SO dirigido por interrupciones

**Curso:** SI421U – Arquitectura de Computador y Sistemas Operativos (UNI-FIIS)
**Repositorio:** https://github.com/devronaldaz/Simulador-de-sistema-operativo-dirigido-por-interrupciones-
**Entregables:** programa (en GitHub) · PPT para exponer · informe monográfico
**Versión del programa:** 3.0 (la 2.1, más amplia, está en la etiqueta `v2.1`)

Cómo usarlo: [GUIA_RAPIDA.md](GUIA_RAPIDA.md) y [MANUAL_DE_USO.md](MANUAL_DE_USO.md). Resultados de todas las combinaciones: [MATRIZ_COMBINACIONES.md](MATRIZ_COMBINACIONES.md). Traza de E1 en tablas, para el informe: [TRAZA_E1.md](TRAZA_E1.md).

---

## 1. El programa está completo

| Área | Qué tiene |
|---|---|
| **Interrupciones** | **5 principales:** timer IRQ0, disco/DMA IRQ14, INT 0x80, fallo de página y señal. **3 de ampliación:** NMI, protección y división por cero. Controlador con IRR, IMR, IF, prioridades y anidamiento. Contador por tipo y por proceso con invariantes. Timer con 4 resultados |
| **Procesos** | Estados NUEVO, LISTO, EJECUTANDO, BLOQUEADO, ZOMBIE, SUSPENDIDO_LISTO, SUSPENDIDO_BLOQUEADO y TERMINADO; transiciones T1–T12 como tabla, cada una con su porqué. PCB completo, señal kill, recolección de zombies |
| **Planificación** | **Scheduler:** los 5 momentos, el criterio, los candidatos y el elegido. **Dispatcher:** sus 4 pasos, con los PCB que salen y entran. Planificadores de largo, mediano y corto plazo. FCFS, LIFO, SJF con y sin expropiación, Round Robin y Prioridades (fija o dinámica, con aging). |
| **Memoria** | **MMU paginada:** traducción paso a paso en hexadecimal y binario, tabla con páginas presentes y ausentes, 7 etapas del fallo de página y mapa por frames. Ampliación: TLB, bits R y M, reemplazo FIFO, LRU, Óptimo y Clock, hiperpaginación, conjunto de trabajo y EAT |
| **Visor** | Configuración en 3 bloques, más *Ampliación* cerrada. Simulación en 4 pestañas principales (*Procesos*, *Scheduler y dispatcher*, *Interrupciones* y *MMU*) y 4 de detalle. Tema oscuro y claro |
| **Calidad** | 96 pruebas automáticas, traza dorada de E1, ejemplos de las diapositivas y de la guía de la MMU, 250 escenarios aleatorios en cada corrida y búsqueda larga de errores (`py pruebas/test_robustez.py 8000`) |

## 2. Cambios

### 2.1 Versión 3.0: procesos, interrupciones y MMU

El docente pidió centrarse en la gestión de procesos, con el scheduler y el dispatcher en detalle, en las interrupciones y en cómo trabaja la MMU. El resto pasa a un segundo plano.

| Cambio | Detalle |
|---|---|
| Scheduler | Ahora muestra **todos** los momentos de cada decisión; antes solo guardaba el último, que podía tapar a otros |
| Dispatcher | Sus 4 pasos aparecen por separado, con el PC y los PCB del proceso que sale y del que entra |
| MMU | Traducción por partes, en hexadecimal y binario, páginas ausentes y recorrido del fallo de página. El tamaño de página debe ser potencia de 2 |
| Procesos de la tabla | Sus direcciones de cómputo avanzan de 4 en 4 bytes; antes el offset siempre era 0 |
| Interrupciones | 5 principales. Las otras 4 se muestran y se cuentan solo si ocurren |
| Memoria contigua | Se quitaron su código, su escenario `m2` y sus pruebas |
| Escenarios | El visor muestra 9: demo central, uno por algoritmo, MMU, ZOMBIE con kill y E1 (división entre cero y NMI); además, *Empezar desde cero*. Otros 13 quedan en `pruebas/escenarios/`. Nuevos: `d1` y `g1`. `p11` ahora usa paginación y un límite de 2 procesos. `s1` y `p3` usan datos normales, con los mismos resultados |
| Línea de tiempo | Se llena en vivo, sin mostrar lo que aún no ocurre. Cada interrupción aparece por separado, debajo de su proceso |
| Memoria por frames | Recuadro junto al mapa de estados, con las columnas del ejemplo del profesor más el estado del proceso. Los frames sin proceso dicen **SO**; *Libre* u *Ocupado* indica si están vacíos o reservados |
| Worst time | Se quitó por decisión del equipo: los PDF del curso no lo definen, aunque las indicaciones lo mencionan como un cambio que el profesor puede pedir en vivo. También se quitaron su interrupción, el rechazo en la admisión (antes T9) y el caso `p6`. Las transiciones del mediano plazo pasan a ser T9–T12. La v2.1 todavía lo incluye |
| Contadores y métricas | Tabla de interrupciones por proceso y tipo, y promedios de retorno y respuesta. |
| ZOMBIE | Dura 1 tick por defecto (antes, 3); cada proceso lo cuenta por separado |
| LIFO | Es uno de los 5 algoritmos principales, sin casillas propias |
| Varias CPU | Se quitaron la opción, el escenario `c1` y sus pruebas: siempre se usa 1 CPU. El motor conserva internamente el código que las manejaba |

Los otros 20 escenarios dan **los mismos pasos, estados, métricas y contadores** que en la versión 2.1; solo cambia el texto de algunas causas. E1 conserva sus 90 pasos y 35 interrupciones.

### 2.2 Lo nuevo en la versión 2.1

| Tarea | Qué se hizo | Dónde verlo |
|---|---|---|
| A02 · Mediano plazo | Estados suspendidos, T9–T12, decisión con la demanda D = Σ\|W(t, Δ)\| (Semana 14, diap. 44) y con la cola de nuevos | `p10` (32 → 9 fallos), `p11` |
| A03 · LIFO | Nuevo algoritmo, combinable con prioridades | `p9_lifo.json` |
| A04 · Visor | Porcentaje procesado y barra por CPU; pestaña *Historial* con tiempo final y cómo terminó cada proceso | Visor |
| A05 · Interrupciones | Escenario con los 8 tipos, NMI anidada, IRQ14 enmascarada e interrupciones sin cambio de proceso | `i1_todas_las_interrupciones.json` |
| A06 · Memoria | Fallo de TLB sin fallo de página y swap solo si M=1; Belady verificado referencia por referencia contra la diapositiva | `m4_tlb_fallo_y_swap.json`, `s3b` |
| A07 · Traza E1 | Exportada desde el programa en tablas | `docs/TRAZA_E1.md` |
| A10 · Varias CPU | 1 a 8 CPU (se quitó en la 3.0) | Etiqueta `v2.1` |
| Mapa | ZOMBIE y los suspendidos solo aparecen si la configuración los usa | Visor |
| Configuración más simple | Sin columna de guion (los procesos predefinidos lo conservan por dentro); solo se ven las casillas que influyen en el algoritmo elegido; botón *Restablecer* | Visor |

### 2.3 Errores corregidos en la versión 2.1

Antes de la versión 2.1, 64 de cada 400 escenarios aleatorios fallaban, aunque las 55 pruebas estaban en verde.

| Error | Qué pasaba | Ahora |
|---|---|---|
| Todos los marcos con DMA en curso | El simulador se caía (`RuntimeError`) | El fallo espera a que haya un marco |
| Robo de páginas entre procesos | Con muy pocos marcos, la simulación podía no terminar nunca | Tras 3 robos seguidos, la página queda fijada hasta usarse |
| Eventos en `t=0` | Se perdían (NMI o kill en el primer tick) | Se atienden |
| Dos NMI en el mismo tick | Se contaba una sola | Se atienden todas |
| RR + prioridades | Al agotarse el quantum se expropiaba al proceso aunque los demás fueran peores, y el porqué anunciaba a otro sucesor | Renueva el quantum y lo explica |
| Proceso más grande que toda la memoria contigua | Quedaba en NUEVO para siempre | Se rechazaba al llegar (la memoria contigua se quitó en la 3.0) |
| Página modificada desalojada al admitir | No se contaba la escritura a swap | Se cuenta y se explica |
| Historial con zombies | Mostraba la recolección y no la causa real del fin | Guarda el motivo de fin |
| Datos inválidos | Texto, decimales, PID raros o listas mal formadas daban errores internos | Mensaje claro que dice qué campo corregir |

En la versión 2.1, los 17 escenarios anteriores daban **exactamente la misma traza paso a paso** que antes, salvo `p4_rr_prioridades.json`, que cambió por la corrección de RR + prioridades (6 cambios de contexto en lugar de 7). E1 conservó sus 90 pasos y 35 interrupciones, y S8 sus 63 ticks y 32 fallos.

## 3. Resultados verificados

| Caso | Esperado (diapositivas / plan) | Obtenido |
|---|---|---|
| FCFS P1=24, P2=3, P3=3 | Espera promedio 17 | ✅ |
| SJF no expropiativo / expropiativo | Espera 4 / 3, con el Gantt de la diapositiva | ✅ |
| FCFS frente a RR (10 × 100, q=1) | Retorno 550 y 995,5 | ✅ |
| Reemplazo, cadena de la Semana 14 | FIFO 10, LRU 9, Óptimo 7, Clock 9 | ✅ |
| Belady (Semana 14, diap. 40) | 3 marcos F F F F F F F A A F F A (9); 4 marcos F F F F A A F F F F F F (10) | ✅ referencia por referencia |
| MMU | VA 13 322 → PA 37 898; VA 21 005 → PA 49 677 | ✅ |
| Guía del profesor para la MMU | 0x1A3FF → página 0x1A, offset 0x3FF, marco 0x0B → 0x0B3FF | ✅ con su misma tabla |
| EAT con p = 0,00001 | ≈ 200 ns | ✅ |
| Conjunto de trabajo | W(13, 6) = {0, 2, 3, 4} | ✅ |
| Aging (B de prioridad 5) | Primer despacho en t=16 (sin aging, t=24) | ✅ |
| Prioridad inversa al uso de CPU | El I/O-bound espera menos con prioridad dinámica | ✅ espera 20 → 12 |
| Ejemplo E1 del informe | 90 pasos (83 de la traza dorada + 7 PLAN), 35 interrupciones | ✅ |
| Mediano plazo contra la hiperpaginación | Menos fallos | ✅ 32 → 9 |
| Mediano plazo para admitir a otro (`p11`) | P3 termina antes | ✅ t=18 → t=12 |
| Demo central (`d1`) | Recorre el ciclo sin reemplazos | ✅ 17 ticks, 80 pasos, 27 interrupciones, 1 fallo de página |

## 4. Lo que falta (fuera del programa)

| Pendiente | Responsables |
|---|---|
| Actualizar y condensar el **informe monográfico** a la versión 3 (su ejemplo es **E1**, que se exporta a `TRAZA_E1.md` con `docs/herramientas/exportar_traza.py`; la **demo central** es para la exposición) | Fabrizzio, Yenny |
| **PPT** y ensayos | Fabrizzio, Yenny |
| **Simulacros** cronometrados de los cambios en vivo | Todos |
| Consultar al docente las **preguntas abiertas** (abajo) | Ronald |

## 5. Decisiones tomadas sin confirmar con el profesor (todas son parámetros)

| Decisión | Valor por defecto | Alternativas |
|---|---|---|
| Zombie | `inmediata` por defecto y `recolector` en la demo central. En ZOMBIE conserva su PCB **y su memoria** hasta T8, como indica el resumen de las acotaciones del profesor y de forma parecida a xv6. Linux suelta la memoria antes y deja solo información mínima. Comparación y fuentes: [manual, sección 5.3](MANUAL_DE_USO.md#53-cómo-explicar-zombie) | `recolector` / `inmediata` |
| Mediano plazo | `off` (para no alterar los ejemplos de las diapositivas) | `on` |
| Varias CPU | Se quitó la opción (el docente la pidió como opcional) | Etiqueta `v2.1` |
| Prioridad | Menor número = mayor prioridad | — |
| Señal kill a un proceso que no está en la CPU | Queda pendiente en su PCB y se entrega cuando vuelve a ejecutar | — |
| Copia a swap del mediano plazo | No consume ticks; el costo aparece como fallos de página al volver | — |
| Cambio de contexto | No consume ticks, como en la comparación de la diap. 25; en un sistema real hay latencia del despachador | — |
| Contexto guardado | Se simula el PC, y se indican el cambio de tabla de páginas (PTBR) y de modo; no hay otros registros | — |
| Memoria contigua | Se quitó para centrarse en la MMU paginada | Etiqueta `v2.1` |
| Interrupciones aleatorias del ejemplo Java | No se copiaron: el simulador es determinista para que cada ejecución sea reproducible | — |

**Preguntas abiertas para el docente:** si basta con explicar MLQ, MLFQ y los algoritmos de reemplazo; si hay que agregar procesos durante la ejecución o basta con cambiar los datos y volver a iniciar; si el visor web con servidor local le sirve; la fecha y duración de la exposición.
