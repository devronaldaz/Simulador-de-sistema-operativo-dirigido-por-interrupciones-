"""Configuración y carga del escenario JSON (informe, sección 6.2).

Todos los parámetros viven en `Config`; la CLI y el JSON escriben aquí y los
algoritmos se registran en un solo lugar (`planificacion.ALGORITMOS` y
`memoria.reemplazo.POLITICAS`).
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

from .memoria.reemplazo import POLITICAS
from .modelos import PCB, Instruccion
from .planificacion import ALGORITMOS

OPERACIONES = {"cpu", "write", "read", "syscall", "div0", "exit"}
OPCIONES = {
    "planificador": set(ALGORITMOS),
    "reemplazo": set(POLITICAS),
    "prioridad": {"off", "fija", "dinamica"},
    "worst_time_modo": {"rechazar", "truncar", "cota_sjf", "defecto"},
    "politica_zombie": {"inmediata", "recolector"},
    "mmu": {"paginada", "contigua"},
    "ajuste": {"primer", "mejor", "peor", "siguiente"},
    "alcance": {"global", "local"},
    "mediano_plazo": {"off", "on"},
}
EVENTOS = {"NMI", "KILL", "MASCARA", "DESMASCARA"}
PID_VALIDO = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,11}")
PID_RESERVADOS = {"SO", "SISTEMA", "INIT"}
MAX_PROCESOS = 50
MAX_INSTRUCCIONES = 5000      # en total: cada paso guarda una vista completa del sistema


class ErrorEscenario(ValueError):
    """El escenario no cumple el formato esperado."""


@dataclass
class Config:
    # --- planificación de corto plazo ---
    planificador: str = "RR"                 # FCFS | LIFO | SJF | RR | PRIORIDAD
    quantum: int = 4
    expropiativo: bool | None = None         # None = el valor propio del algoritmo
    prioridad: str = "off"                   # off | fija | dinamica (se combina con cualquier algoritmo)
    aging: int = 0                           # ticks en LISTO para mejorar 1 nivel de prioridad (0 = sin aging)
    # --- tiempos ---
    worst_time: int = 0                      # tope de ráfaga (0 = sin tope)
    worst_time_modo: str = "rechazar"        # rechazar | truncar | cota_sjf | defecto
    periodo_timer: int = 1
    latencia_read: int = 4
    latencia_fallo: int = 3
    latencia_swap: int = 2                   # E/S extra al desalojar una página modificada
    # --- procesos ---
    politica_zombie: str = "inmediata"       # inmediata | recolector
    recolector_ticks: int = 3                # ticks que un proceso permanece zombie
    grado_multiprogramacion: int = 0         # máximo de procesos admitidos (0 = sin límite)
    mediano_plazo: str = "off"               # off | on (suspender y reanudar procesos)
    cpus: int = 1                            # procesadores (cola de listos global)
    # --- memoria ---
    mmu: str = "paginada"                    # paginada | contigua
    marcos: int = 3                          # marcos para procesos (paginada)
    marcos_so: int = 0                       # marcos reservados para el SO al inicio de la memoria
    tamano_marco: int = 4096                 # bytes por marco / página
    reemplazo: str = "LRU"                   # LRU | FIFO | OPTIMO | CLOCK
    alcance: str = "global"                  # global | local
    pagina_0_residente_al_admitir: bool = True
    tlb: int = 0                             # entradas de la TLB (0 = sin TLB)
    memoria_total: int = 65536               # bytes (contigua)
    memoria_so: int = 8192                   # bytes reservados al SO (contigua)
    ajuste: str = "primer"                   # primer | mejor | peor | siguiente (contigua)
    ws_delta: int = 6                        # ventana del conjunto de trabajo
    # --- tiempos de acceso para el EAT (Sesión 8) ---
    ma_ns: int = 100
    tlb_ns: int = 20
    trpf_ns: int = 25_000_000
    max_ticks: int = 10_000

    @property
    def es_expropiativo(self) -> bool:
        if self.expropiativo is not None:
            return self.expropiativo
        return ALGORITMOS[self.planificador]["expropiativo"]


@dataclass
class EventoExterno:
    tick: int
    tipo: str              # "NMI" | "KILL" | "MASCARA" | "DESMASCARA" (IRQ14 en el IMR)
    pid: str | None = None


@dataclass
class Escenario:
    nombre: str
    config: Config
    procesos: list[PCB]
    eventos: list[EventoExterno] = field(default_factory=list)


def parsear_instruccion(texto: str, tamano_marco: int = 4096) -> Instruccion:
    """'cpu:0', 'write:1', 'read:0', 'syscall:0:getpid', 'div0:0', 'exit:1' o con dirección: 'cpu:@13322'."""
    partes = texto.split(":")
    if len(partes) < 2 or partes[0] not in OPERACIONES:
        raise ErrorEscenario(f"instrucción inválida '{texto}' (use operación:página)")
    desplazamiento = None
    try:
        if partes[1].startswith("@"):
            direccion = int(partes[1][1:])
            pagina, desplazamiento = divmod(direccion, tamano_marco)
        else:
            pagina = int(partes[1])
    except ValueError as exc:
        raise ErrorEscenario(f"página o dirección no numérica en '{texto}'") from exc
    if pagina < 0:
        raise ErrorEscenario(f"página negativa en '{texto}'")
    nombre = partes[2] if len(partes) > 2 else ""
    if partes[0] == "syscall" and not nombre:
        raise ErrorEscenario(f"falta el nombre del servicio en '{texto}'")
    return Instruccion(partes[0], pagina, nombre, desplazamiento)


def guion_desde_burst(burst: int, paginas: int, es: list[int]) -> list[str]:
    """Notación corta: genera un guion de `burst` ticks de CPU repartidos en `paginas` páginas.

    `es` lista los ticks de su ráfaga tras los cuales el proceso hace una lectura de disco.
    """
    guion = []
    for k in range(burst - 1):
        guion.append(f"cpu:{k * paginas // burst}")
        if k + 1 in es:
            guion.append(f"read:{k * paginas // burst}")
    guion.append(f"exit:{(burst - 1) * paginas // burst}")
    return guion


def _entero(valor: Any, que: str, minimo: int, maximo: int = 10 ** 9) -> int:
    """Exige un entero de verdad: ni texto, ni decimales, ni true/false."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErrorEscenario(f"{que} debe ser un número entero (se recibió {valor!r})")
    if not minimo <= valor <= maximo:
        raise ErrorEscenario(f"{que} debe ser >= {minimo}" if valor < minimo else f"{que} debe ser <= {maximo}")
    return valor


def _lista(valor: Any, que: str, tipo: type) -> list:
    if not isinstance(valor, list) or not all(isinstance(x, tipo) for x in valor):
        raise ErrorEscenario(f"{que} debe ser una lista de {'objetos' if tipo is dict else 'textos'}")
    return valor


def _validar_config(cfg: Config) -> None:
    for nombre, opciones in OPCIONES.items():
        valor = getattr(cfg, nombre)
        if not isinstance(valor, str) or valor not in opciones:
            raise ErrorEscenario(f"{nombre} = '{valor}' no válido; use {sorted(opciones)}")
    for nombre in ("quantum", "marcos", "periodo_timer", "latencia_read", "latencia_fallo", "tamano_marco",
                   "recolector_ticks", "ws_delta", "memoria_total", "max_ticks", "ma_ns", "trpf_ns"):
        _entero(getattr(cfg, nombre), f"'{nombre}'", 1)
    for nombre in ("aging", "worst_time", "grado_multiprogramacion", "marcos_so", "tlb", "latencia_swap",
                   "memoria_so", "tlb_ns"):
        _entero(getattr(cfg, nombre), f"'{nombre}'", 0)
    _entero(cfg.cpus, "'cpus'", 1, 8)
    _entero(cfg.marcos + cfg.marcos_so, "el total de marcos", 1, 1024)
    _entero(cfg.max_ticks, "'max_ticks'", 1, 20_000)
    if cfg.memoria_so >= cfg.memoria_total:
        raise ErrorEscenario("'memoria_so' debe ser menor que 'memoria_total'")
    if not isinstance(cfg.pagina_0_residente_al_admitir, bool):
        raise ErrorEscenario("'pagina_0_residente_al_admitir' debe ser true o false")
    if cfg.expropiativo is not None and not isinstance(cfg.expropiativo, bool):
        raise ErrorEscenario("'expropiativo' debe ser true, false o null")


def _leer_eventos(datos: dict[str, Any], procesos: list[PCB]) -> list[EventoExterno]:
    eventos = []
    for e in _lista(datos.get("eventos_externos", []), "'eventos_externos'", dict):
        tipo = e.get("tipo")
        if tipo not in EVENTOS:
            raise ErrorEscenario(f"evento externo inválido: {e} (use {sorted(EVENTOS)})")
        tick = _entero(e.get("tick"), f"el tick del evento {tipo}", 0)
        if tipo == "KILL" and not any(q.pid == e.get("pid") for q in procesos):
            raise ErrorEscenario(f"KILL a un PID inexistente: {e}")
        eventos.append(EventoExterno(tick, tipo, e.get("pid")))
    # Si la máscara nunca se quitara, los procesos que esperan al disco no terminarían nunca.
    mascaras = [e.tick for e in eventos if e.tipo == "MASCARA"]
    if mascaras and max(mascaras) >= max((e.tick for e in eventos if e.tipo == "DESMASCARA"), default=-1):
        raise ErrorEscenario("todo evento MASCARA necesita un DESMASCARA en un tick posterior")
    return eventos


def desde_dict(datos: dict[str, Any], **sobrescribir: Any) -> Escenario:
    """Valida un escenario ya leído y aplica los parámetros de la línea de comandos."""
    if not isinstance(datos, dict) or not isinstance(datos.get("config", {}), dict):
        raise ErrorEscenario("el escenario y su 'config' deben ser objetos JSON")
    cfg_datos = dict(datos.get("config", {}))
    cfg_datos.update({k: v for k, v in sobrescribir.items() if v is not None})
    validos = {f.name for f in fields(Config)}
    desconocidos = set(cfg_datos) - validos
    if desconocidos:
        raise ErrorEscenario(f"parámetros de configuración desconocidos: {sorted(desconocidos)}")
    cfg = Config(**cfg_datos)
    _validar_config(cfg)

    procesos: list[PCB] = []
    for p in _lista(datos.get("procesos", []), "'procesos'", dict):
        pid = p.get("pid")
        if not pid:
            raise ErrorEscenario("todo proceso necesita 'pid'")
        if not isinstance(pid, str) or not PID_VALIDO.fullmatch(pid) or pid.upper() in PID_RESERVADOS:
            raise ErrorEscenario(f"PID inválido {pid!r}: empiece con una letra y use hasta 12 letras, números, '_' o '-' "
                                 f"(no puede ser {', '.join(sorted(PID_RESERVADOS))})")
        if any(q.pid == pid for q in procesos):
            raise ErrorEscenario(f"PID repetido: {pid}")
        burst, tamano = p.get("burst"), p.get("tamano")
        if tamano is not None:
            _entero(tamano, f"{pid}: el tamaño", 1)
        if burst is not None:
            _entero(burst, f"{pid}: el burst", 1, MAX_INSTRUCCIONES)
        if "guion" in p:
            textos = _lista(p["guion"], f"{pid}: el guion", str)
        else:                                         # notación corta: burst y tamaño
            if burst is None:
                if cfg.worst_time and cfg.worst_time_modo == "defecto":
                    burst = cfg.worst_time
                else:
                    raise ErrorEscenario(f"{pid}: falta el burst-time (o un 'guion' en el JSON)")
            _entero(burst, f"{pid}: el burst", 1, MAX_INSTRUCCIONES)
            paginas = max(1, math.ceil(tamano / cfg.tamano_marco)) if tamano else 1
            es = p.get("es", [])
            if not isinstance(es, list):
                raise ErrorEscenario(f"{pid}: 'es' debe ser una lista de ticks")
            for x in es:
                _entero(x, f"{pid}: cada tick de E/S", 1)
                if x >= burst:
                    raise ErrorEscenario(f"{pid}: la E/S tras el tick {x} no cabe en un burst de {burst} "
                                         f"(use valores de 1 a {burst - 1})")
            textos = guion_desde_burst(burst, paginas, es)
        guion = [parsear_instruccion(i, cfg.tamano_marco) for i in textos]
        if not guion or guion[-1].op not in ("exit", "div0"):
            raise ErrorEscenario(f"el guion de {pid} debe terminar en exit o div0")
        if any(i.op in ("exit", "div0") for i in guion[:-1]):
            raise ErrorEscenario(f"en el guion de {pid}, exit o div0 solo puede ser la última instrucción")
        llegada = _entero(p.get("llegada", 0), f"{pid}: la llegada", 0, cfg.max_ticks - 1)
        prioridad = _entero(p.get("prioridad", 1), f"{pid}: la prioridad", 0)
        procesos.append(PCB(pid=pid, llegada=llegada, guion=guion, prioridad=prioridad,
                            prioridad_inicial=prioridad, burst=burst, tamano=tamano))
    if not procesos:
        raise ErrorEscenario("el escenario no tiene procesos")
    if len(procesos) > MAX_PROCESOS or sum(len(p.guion) for p in procesos) > MAX_INSTRUCCIONES:
        raise ErrorEscenario(f"escenario demasiado grande: hasta {MAX_PROCESOS} procesos y {MAX_INSTRUCCIONES} "
                             "instrucciones en total")

    return Escenario(str(datos.get("nombre", "sin nombre")), cfg, procesos, _leer_eventos(datos, procesos))


def cargar_escenario(ruta: str | Path, **sobrescribir: Any) -> Escenario:
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ErrorEscenario(f"JSON inválido en {ruta}: {exc}") from exc
    return desde_dict(datos, **sobrescribir)
