# Simulador de SO dirigido por interrupciones

Simulador didáctico de un sistema operativo que realiza **gestión de procesos y de memoria dirigida por interrupciones**: ningún algoritmo corre por iniciativa propia, cada uno se ejecuta como respuesta a una interrupción mediante su rutina de servicio (ISR). No ejecuta código real: los procesos siguen un *guion* (o una ráfaga y un tamaño) y el programa muestra, **paso a paso, qué decidió el sistema y por qué**.

Proyecto del curso **SI421U – Arquitectura de Computador y Sistemas Operativos** (UNI-FIIS).

## Uso rápido

```bash
git clone https://github.com/devronaldaz/Simulador-de-sistema-operativo-dirigido-por-interrupciones-.git
cd Simulador-de-sistema-operativo-dirigido-por-interrupciones-
python -m simulador.servidor --abrir
```

En Windows use `py` en lugar de `python`. Solo requiere Python 3.10 o superior, sin dependencias.

| Comando | Qué hace |
|---|---|
| `python -m simulador ESCENARIO` | Paso a paso en la consola (Enter avanza) |
| `python -m simulador.servidor --abrir` | **Visor web**: elige la planificación y la memoria, y simula en el navegador (http://localhost:8766) |
| `python -m simulador ESCENARIO --visor --abrir` | Visor con la traza de ese escenario, sin servidor |
| `python -m simulador ESCENARIO --modo resumen` | Solo el resumen: contadores, memoria y métricas |
| `python -m simulador ESCENARIO --planificador SJF --expropiativo si` | Cualquier parámetro del JSON se puede cambiar desde la línea de comandos |

**Guía rápida de ejecución:** [docs/GUIA_RAPIDA.md](docs/GUIA_RAPIDA.md) (prenderlo paso a paso, controles del visor y errores comunes).

**Manual completo:** [docs/MANUAL_DE_USO.md](docs/MANUAL_DE_USO.md) (parámetros, formato de escenarios y cómo hacer los cambios en vivo).

## Qué simula

**Lo principal**

- **Procesos:** Nuevo, Listo, Ejecutando, Bloqueado, **Zombie**, los dos **Suspendido** y Terminado, como **tabla de transiciones** (T1–T12). Cada cambio dice su porqué.
- **Scheduler:** los 5 momentos en que actúa, su criterio, los candidatos y el elegido. Algoritmos **FCFS, LIFO, SJF, Round Robin y Prioridades** (fija o **dinámica**, con aging), con o sin expropiación según el caso. Incluye los planificadores de **largo, mediano y corto plazo**.
- **Dispatcher:** los 4 pasos con los que entrega la CPU: guardar el contexto en el PCB del proceso que sale, cargar el del que entra, pasar a modo usuario y saltar al PC.
- **Interrupciones:** timer (IRQ0), disco/DMA (IRQ14), llamadas al sistema (INT 0x80), fallo de página (vector 14) y señal. Se cuentan por tipo y por proceso, y la **línea de tiempo en vivo** muestra cada una debajo de su proceso.
- **MMU:** traduce cada dirección paso a paso, en hexadecimal y binario: VA → página (VPN) y offset → tabla de páginas → marco (PFN) → dirección física. Muestra las páginas presentes y ausentes, las 7 etapas de un fallo de página y el mapa de memoria por frames, que también aparece junto al mapa de estados. Si un frame no tiene proceso, dice **SO**.

**Ampliación** (cerrada por defecto en la configuración, o en los casos de `pruebas/escenarios/`): periodo del timer, reemplazo FIFO, LRU, Óptimo y Clock (global o local), bits R y M, TLB, hiperpaginación, EAT y las demás interrupciones (NMI, protección y división por cero). Si ocurre una de estas interrupciones, se muestra y se cuenta.

El simulador usa una sola CPU. En la versión 3 se quitaron la memoria contigua (base y límite) y la opción de varias CPU; siguen en la etiqueta `v2.1`.

**Visor:** primero se configura la simulación y luego se ve en 4 pestañas principales (*Procesos*, *Scheduler y dispatcher*, *Interrupciones* y *MMU*) y 4 de detalle (*Línea de tiempo*, *PCB*, *Historial y métricas* y *Bitácora*). También hay una consola paso a paso.

## Requisitos del curso

| Req. | Qué pide | Dónde se ve |
|---|---|---|
| R1 | Ver **cómo** procesa, paso a paso | Consola `--modo paso`; visor con controles |
| R2 | Interrupciones y transiciones de estado | `simulador/modelos.py` (tabla), `procesos.py`, `isr.py` |
| R3 | El **porqué** de cada cambio | Campo `causa` de cada paso |
| R4 | Contar interrupciones (total, tipo, proceso) | `contadores.py`; resumen y visor |
| R5 | Visualización tipo mapa de estados | `visor/index.html` |
| R6 | Bitácora transaccional (antes, después, causa) | `bitacora.py`; exportación JSON |

## Pruebas

```bash
python -m unittest discover -s pruebas -t pruebas
```

Hay 96 pruebas, incluidos 250 escenarios aleatorios y la validación de entradas inválidas. Además de la **traza dorada** del ejemplo E1, incluyen los resultados conocidos de las diapositivas:

| Caso | Resultado |
|---|---|
| FCFS 24/3/3 | Espera promedio 17 |
| SJF no expropiativo / expropiativo | 4 / 3 |
| FCFS frente a RR, 10 × 100 | 550 / 995,5 |
| Reemplazo, cadena de la Semana 14 | FIFO 10, LRU 9, Óptimo 7 y Clock 9 fallos |
| Belady | FIFO 9 → 10 |
| MMU | VA 13 322 → PA 37 898; guía del profesor: 0x1A3FF → 0x0B3FF |
| EAT | ≈ 200 ns |
| Conjunto de trabajo | W(13, 6) = {0, 2, 3, 4} |

`python docs/herramientas/matriz.py` corre todas las combinaciones de configuración y genera [docs/MATRIZ_COMBINACIONES.md](docs/MATRIZ_COMBINACIONES.md).

## Estructura

```text
simulador/          motor (Python, sin dependencias)
  nucleo.py           ciclo principal por tick
  controlador_int.py  IRR, IMR, IF, prioridades, anidamiento; único punto de conteo
  ivt.py · isr.py     tabla de vectores y rutinas de servicio
  cpu.py · disco.py   hardware simulado: la CPU accede a la memoria a través de la MMU
  procesos.py         máquina de estados, colas y planificador de largo plazo
  planificacion/      registro de algoritmos, planificadores de corto y mediano plazo, despachador
  memoria/            MMU y memoria paginada (gestor.py) y reemplazo (reemplazo.py)
  contadores.py       contador de interrupciones e invariantes
  bitacora.py         bitácora transaccional y exportación JSON
  metricas.py         métricas y resumen
  consola.py · cli.py interfaz de texto
  servidor.py         servidor local del visor (API /api/simular)
visor/              visor web: configuración + simulación en pestañas
escenarios/         los 9 escenarios de la lista del visor (JSON)
pruebas/            pruebas automáticas y 13 casos para probar el motor (pruebas/escenarios/)
docs/               guía rápida, manual, matriz, traza de E1, estado y herramientas
```

## Integrantes

Alcantara Miranda, Sergio Daniel · Ancajima Cruz, Fabrizzio Alessandro · Ayala Zubilete, Matthews Ronald · Chávez Yauri, Yenny Esther · Flores Sánchez, Héctor David · Huamán Choque, Jairo Jhosimar
