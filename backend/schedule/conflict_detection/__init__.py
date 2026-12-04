"""Detection des conflits d'emploi du temps (enseignant, salle, groupe)."""
from .services import find_conflicts, lock_slots, raise_if_conflicts

__all__ = ["find_conflicts", "lock_slots", "raise_if_conflicts"]
