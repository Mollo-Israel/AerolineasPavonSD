"""
Reloj de Lamport para ordenación lógica de eventos distribuidos.

El reloj de Lamport garantiza que si el evento A ocurre antes que B,
entonces timestamp(A) < timestamp(B). La inversa no es necesariamente cierta.

Reglas:
  - Al generar un evento local: incrementar reloj local en 1
  - Al recibir un mensaje: reloj = max(reloj_local, reloj_recibido) + 1
"""
import asyncio
import logging

logger = logging.getLogger(__name__)


class LamportClock:
    """
    Implementación thread-safe del reloj de Lamport.
    Cada nodo tiene su instancia propia.
    """

    def __init__(self, node_id: int, initial_value: int = 0):
        self.node_id = node_id
        self._time = initial_value
        self._lock = asyncio.Lock()

    @property
    def time(self) -> int:
        return self._time

    async def tick(self) -> int:
        """Genera un nuevo evento local. Incrementa el reloj y retorna el nuevo valor."""
        async with self._lock:
            self._time += 1
            logger.debug(f"[Lamport Nodo {self.node_id}] tick → {self._time}")
            return self._time

    async def receive(self, received_time: int) -> int:
        """
        Procesa un evento recibido de otro nodo.
        Actualiza el reloj: max(local, recibido) + 1
        """
        async with self._lock:
            self._time = max(self._time, received_time) + 1
            logger.debug(
                f"[Lamport Nodo {self.node_id}] receive({received_time}) → {self._time}"
            )
            return self._time

    async def sync(self, remote_time: int) -> int:
        """Sincroniza con el tiempo de un nodo remoto sin incrementar."""
        async with self._lock:
            self._time = max(self._time, remote_time)
            return self._time

    def snapshot(self) -> int:
        """Lee el tiempo actual sin modificarlo."""
        return self._time

    def __repr__(self):
        return f"LamportClock(nodo={self.node_id}, tiempo={self._time})"


# ─── Instancia global por nodo ───────────────────
# El nodo actual es siempre el 1 (backend primario).
# Los otros nodos actualizan sus relojes vía sincronización.
_lamport_node1 = LamportClock(node_id=1)


def get_lamport_clock() -> LamportClock:
    """Retorna el reloj de Lamport del nodo actual (Nodo 1)."""
    return _lamport_node1


def compare_events(ts_a: int, node_a: int, ts_b: int, node_b: int) -> int:
    """
    Comparación de eventos con desempate por ID de nodo.
    Retorna: -1 si A < B, 0 si A == B, 1 si A > B

    En caso de empate en timestamp de Lamport, el nodo con menor ID
    tiene prioridad (política determinista de resolución de conflictos).
    """
    if ts_a != ts_b:
        return -1 if ts_a < ts_b else 1
    if node_a != node_b:
        return -1 if node_a < node_b else 1
    return 0
