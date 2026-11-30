# Estado del proyecto: simulador de SO dirigido por interrupciones

**Curso:** SI421U – Arquitectura de Computador y Sistemas Operativos (UNI-FIIS)
**Repositorio:** https://github.com/devronaldaz/Simulador-de-sistema-operativo-dirigido-por-interrupciones-
**Entregables:** programa (en GitHub) · PPT para exponer · informe monográfico
**Versión del programa:** 2.1

Cómo usarlo: [GUIA_RAPIDA.md](GUIA_RAPIDA.md) y [MANUAL_DE_USO.md](MANUAL_DE_USO.md). Resultados de todas las combinaciones: [MATRIZ_COMBINACIONES.md](MATRIZ_COMBINACIONES.md). Traza de E1 en tablas, para el informe: [TRAZA_E1.md](TRAZA_E1.md).

---

## 1. El programa está completo

| Área | Qué tiene |
|---|---|
| **Interrupciones** | 9 tipos (timer IRQ0, disco/DMA IRQ14, INT 0x80, fallo de página, protección, división por cero, worst time, señal y NMI). Controlador con IRR, IMR (eventos `MASCARA`/`DESMASCARA`), IF, prioridades y anidamiento: la NMI entra aunque IF=0. Contador por tipo y por proceso con invariantes. Timer con 4 resultados: continúa, expropia, renueva o sin proceso |
| **Procesos** | Estados NUEVO, LISTO, EJECUTANDO, BLOQUEADO, ZOMBIE, SUSPENDIDO_LISTO, SUSPENDIDO_BLOQUEADO y TERMINADO; transiciones T1–T13 como tabla, cada una con su porqué. PCB completo, señal kill, recolección de zombies |
| **Planificación** | Los **tres planificadores**: largo plazo (admisión, grado de multiprogramación, rechazo), **mediano plazo** (suspende y reanuda contra la hiperpaginación o para admitir a otro) y corto plazo con despachador separado. FCFS, **LIFO**, SJF con y sin expropiación, Round Robin y Prioridades; prioridad fija o dinámica (inversa al uso de CPU), aging y worst time (4 modos) |
| **Memoria** | MMU paginada con TLB (una por CPU), bits R y M, reemplazo FIFO, LRU, Óptimo y Clock, global o local, escritura a swap solo si M=1, conjunto de trabajo y EAT. MMU contigua con base y límite y ajuste primero, mejor, peor o siguiente |
| **Varias CPU** | 1 a 8 procesadores con cola de listos global, timer local por CPU, expropiación del peor que ejecuta y conteo de migraciones |
| **Visor** | Pantalla de configuración y simulación en pestañas: mapa de estados (muestra solo los estados que la configuración usa), flujo con el porcentaje procesado de cada CPU, línea de tiempo, PCB, historial de procesos, memoria, MMU y TLB, interrupciones y métricas, bitácora. Tema oscuro y claro |
| **Calidad** | 88 pruebas automáticas (CI en Python 3.10 y 3.12), traza dorada de E1, ejemplos de las diapositivas, 250 escenarios aleatorios en cada corrida y búsqueda larga de errores (`py pruebas/test_robustez.py 8000`: 0 problemas) |

## 2. Cambios de la versión 2.1

### 2.1 Lo nuevo

| Tarea | Qué se hizo | Dónde verlo |
|---|---|---|
| A02 · Mediano plazo | Estados suspendidos, T10–T13, decisión con la demanda D = Σ\|W(t, Δ)\| (Semana 14, diap. 44) y con la cola de nuevos | `p10` (32 → 9 fallos), `p11` |
| A03 · LIFO | Nuevo algoritmo, combinable con prioridades | `p9_lifo.json` |
| A04 · Visor | Porcentaje procesado y barra por CPU; pestaña *Historial* con tiempo final y cómo terminó cada proceso | Visor |
| A05 · Interrupciones | Escenario con los 9 tipos, NMI anidada, IRQ14 enmascarada e interrupciones sin cambio de proceso | `i1_todas_las_interrupciones.json` |
| A06 · Memoria | Fallo de TLB sin fallo de página y swap solo si M=1; Belady verificado referencia por referencia contra la diapositiva | `m4_tlb_fallo_y_swap.json`, `s3b` |
| A07 · Traza E1 | Exportada desde el programa en tablas | `docs/TRAZA_E1.md` |
| A10 · Varias CPU | 1 a 8 CPU; estudio con 1, 2, 3 y 4 en la matriz | `c1_varias_cpu.json` |
| Mapa | ZOMBIE y los suspendidos solo aparecen si la configuración los usa | Visor |
| Configuración más simple | Sin columna de guion (los procesos predefinidos lo conservan por dentro); solo se ven las casillas que influyen en el algoritmo elegido; botón *Restablecer* | Visor |

### 2.2 Errores corregidos

Antes de la versión 2.1, 64 de cada 400 escenarios aleatorios fallaban, aunque las 55 pruebas estaban en verde.

| Error | Qué pasaba | Ahora |
|---|---|---|
| Todos los marcos con DMA en curso | El simulador se caía (`RuntimeError`) | El fallo espera a que haya un marco |
| Robo de páginas entre procesos | Con muy pocos marcos, la simulación podía no terminar nunca | Tras 3 robos seguidos, la página queda fijada hasta usarse |
| Eventos en `t=0` | Se perdían (NMI o kill en el primer tick) | Se atienden |
| Dos NMI en el mismo tick | Se contaba una sola | Se atienden todas |
| Worst time `truncar` | Si el tope llegaba en una llamada al sistema, el proceso lo superaba | Se corta antes de seguir |
| RR + prioridades | Al agotarse el quantum se expropiaba al proceso aunque los demás fueran peores, y el porqué anunciaba a otro sucesor | Renueva el quantum y lo explica |
| Proceso más grande que toda la memoria contigua | Quedaba en NUEVO para siempre | Se rechaza al llegar |
| Página modificada desalojada al admitir | No se contaba la escritura a swap | Se cuenta y se explica |
| Historial con zombies | Mostraba la recolección y no la causa real del fin | Guarda el motivo de fin |
| Datos inválidos | Texto, decimales, PID raros o listas mal formadas daban errores internos | Mensaje claro que dice qué campo corregir |

Los 17 escenarios anteriores dan **exactamente la misma traza paso a paso** que antes, salvo `p4_rr_prioridades.json`, que cambia por la corrección de RR + prioridades (6 cambios de contexto en lugar de 7). E1 conserva sus 90 pasos y 35 interrupciones, y S8 sus 63 ticks y 32 fallos.

## 3. Resultados verificados

| Caso | Esperado (diapositivas / plan) | Obtenido |
|---|---|---|
| FCFS P1=24, P2=3, P3=3 | Espera promedio 17 | ✅ |
| SJF no expropiativo / expropiativo | Espera 4 / 3, con el Gantt de la diapositiva | ✅ |
| FCFS frente a RR (10 × 100, q=1) | Retorno 550 y 995,5 | ✅ |
| Reemplazo, cadena de la Semana 14 | FIFO 10, LRU 9, Óptimo 7, Clock 9 | ✅ |
| Belady (Semana 14, diap. 40) | 3 marcos F F F F F F F A A F F A (9); 4 marcos F F F F A A F F F F F F (10) | ✅ referencia por referencia |
| MMU | VA 13 322 → PA 37 898; VA 21 005 → PA 49 677 | ✅ |
| Base y límite | 4120 / 4999 / excepción; 5799; 9120 | ✅ |
| Ajustes con 212 KiB | Primero H2, mejor H4, peor H2 | ✅ |
| EAT con p = 0,00001 | ≈ 200 ns | ✅ |
| Conjunto de trabajo | W(13, 6) = {0, 2, 3, 4} | ✅ |
| Aging (B de prioridad 5) | Primer despacho en t=16 (sin aging, t=24) | ✅ |
| Prioridad inversa al uso de CPU | El I/O-bound espera menos con prioridad dinámica | ✅ espera 20 → 12 |
| Ejemplo E1 del informe | 90 pasos (83 de la traza dorada + 7 PLAN), 35 interrupciones | ✅ |
| Mediano plazo contra la hiperpaginación | Menos fallos | ✅ 32 → 9 |
| Varias CPU | Menos tiempo total con más CPU | ✅ 52 → 27 → 16 ticks |

## 4. Lo que falta (fuera del programa)

| Pendiente | Responsables |
|---|---|
| Actualizar y condensar el **informe monográfico** a la versión 2.1 (las cifras salen de `docs/TRAZA_E1.md` y `docs/MATRIZ_COMBINACIONES.md`) | Fabrizzio, Yenny |
| **PPT** y ensayos | Fabrizzio, Yenny |
| **Simulacros** cronometrados de los cambios en vivo | Todos |
| Consultar al docente las **preguntas abiertas** (abajo) | Ronald |

## 5. Decisiones tomadas sin confirmar con el profesor (todas son parámetros)

| Decisión | Valor por defecto | Alternativas |
|---|---|---|
| Worst time | `rechazar` (como el tope de 100 del ejemplo del profesor) | `truncar`, `cota_sjf`, `defecto` |
| Zombie | `inmediata` (para no alterar el ejemplo E1) | `recolector` |
| Mediano plazo | `off` (para no alterar los ejemplos de las diapositivas) | `on` |
| CPU | 1 | 2 a 8 |
| MMU | `paginada` | `contigua` |
| Prioridad | Menor número = mayor prioridad | — |
| Señal kill a un proceso que no está en la CPU | Queda pendiente en su PCB y se entrega cuando vuelve a ejecutar | — |
| Copia a swap del mediano plazo | No consume ticks; en memoria paginada el costo aparece como fallos de página al volver | — |
| Interrupciones aleatorias del ejemplo Java | No se copiaron: el simulador es determinista para que cada ejecución sea reproducible | — |

**Preguntas abiertas para el docente:** qué significa exactamente el worst time de 50; quién libera al zombie (el padre con `wait` o un recolector del SO); si espera el estudio con varias CPU; si el visor web con servidor local le sirve; la fecha y duración de la exposición.
