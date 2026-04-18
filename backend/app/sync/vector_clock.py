"""
Relojes Vectoriales para análisis de causalidad en el sistema distribuido.

Un reloj vectorial V de n nodos permite determinar:
  - Causalidad: A → B si V(A)[i] ≤ V(B)[i] para todo i, y existe al menos un j
    donde V(A)[j] < V(B)[j]
  - Concurrencia: A ∥ B si ninguno precede causalmente al otro

Uso principal:
  - Detectar si dos reservas del mismo asiento son concurrentes (conflicto real)
  - Analizar si un evento fue causado por otro
"""
import asyncio
import logging
from typing import Dict, Optional
from enum import Enum

logger = logging.getLogger(__name__)

# Número de nodos en el sistema
NUM_NODES = 3
NODES = [1, 2, 3]


class CausalRelation(str, Enum):
    BEFORE = "ANTES"         # A ocurrió antes que B (A → B)
    AFTER = "DESPUES"        # B ocurrió antes que A (B → A)
    CONCURRENT = "CONCURRENTE"  # No hay relación causal (A ∥ B)
    EQUAL = "IGUAL"          # Mismos vectores


VectorClockDict = Dict[str, int]


class VectorClock:
    """
    Reloj vectorial para un nodo específico del sistema.
    El vector tiene una entrada por cada nodo (1, 2, 3).
    """

    def __init__(self, node_id: int, initial: Optional[VectorClockDict] = None):
        self.node_id = node_id
        self._lock = asyncio.Lock()
        if initial:
            self._vector = {str(n): initial.get(str(n), 0) for n in NODES}
        else:
            self._vector = {str(n): 0 for n in NODES}

    @property
    def vector(self) -> VectorClockDict:
        return dict(self._vector)

    async def tick(self) -> VectorClockDict:
        """Evento local: incrementa la entrada del nodo actual."""
        async with self._lock:
            self._vector[str(self.node_id)] += 1
            logger.debug(f"[VClock Nodo {self.node_id}] tick → {self._vector}")
            return dict(self._vector)

    async def receive(self, received_vector: VectorClockDict) -> VectorClockDict:
        """
        Recibe un mensaje: actualiza cada componente con el máximo,
        luego incrementa la entrada del nodo actual.
        """
        async with self._lock:
            for n in NODES:
                key = str(n)
                self._vector[key] = max(
                    self._vector.get(key, 0),
                    received_vector.get(key, 0)
                )
            self._vector[str(self.node_id)] += 1
            logger.debug(f"[VClock Nodo {self.node_id}] receive → {self._vector}")
            return dict(self._vector)

    async def merge(self, other_vector: VectorClockDict) -> VectorClockDict:
        """Fusión sin incremento (para sincronización pasiva)."""
        async with self._lock:
            for n in NODES:
                key = str(n)
                self._vector[key] = max(
                    self._vector.get(key, 0),
                    other_vector.get(key, 0)
                )
            return dict(self._vector)

    def snapshot(self) -> VectorClockDict:
        return dict(self._vector)

    def __repr__(self):
        return f"VectorClock(nodo={self.node_id}, vector={self._vector})"


# ─── Funciones de análisis causal ───────────────

def compare_vectors(vc_a: VectorClockDict, vc_b: VectorClockDict) -> CausalRelation:
    """
    Determina la relación causal entre dos eventos con sus relojes vectoriales.

    Retorna:
      BEFORE    → A ocurrió antes que B
      AFTER     → B ocurrió antes que A
      CONCURRENT → Son concurrentes (posible conflicto)
      EQUAL     → Mismo estado del sistema
    """
    a_leq_b = all(vc_a.get(str(n), 0) <= vc_b.get(str(n), 0) for n in NODES)
    b_leq_a = all(vc_b.get(str(n), 0) <= vc_a.get(str(n), 0) for n in NODES)

    if a_leq_b and b_leq_a:
        return CausalRelation.EQUAL
    elif a_leq_b:
        return CausalRelation.BEFORE
    elif b_leq_a:
        return CausalRelation.AFTER
    else:
        return CausalRelation.CONCURRENT


def are_concurrent(vc_a: VectorClockDict, vc_b: VectorClockDict) -> bool:
    """Retorna True si los dos eventos son concurrentes (posible conflicto real)."""
    return compare_vectors(vc_a, vc_b) == CausalRelation.CONCURRENT


def happened_before(vc_a: VectorClockDict, vc_b: VectorClockDict) -> bool:
    """Retorna True si el evento A ocurrió causalmente antes que B."""
    return compare_vectors(vc_a, vc_b) == CausalRelation.BEFORE


def default_vector() -> VectorClockDict:
    """Retorna un reloj vectorial inicial vacío para los 3 nodos."""
    return {str(n): 0 for n in NODES}


# ─── Instancia global para el nodo actual ────────
_vclock_node1 = VectorClock(node_id=1)


def get_vector_clock() -> VectorClock:
    """Retorna el reloj vectorial del nodo actual (Nodo 1)."""
    return _vclock_node1
