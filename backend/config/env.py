"""Lecture des variables d'environnement.

Ce module évite d'ajouter une dépendance (``python-dotenv``/``django-environ``)
pour un besoin très simple : lire un fichier ``.env`` puis exposer des
accesseurs typés. Il est volontairement minimal et sans effet de bord en
dehors de ``load_dotenv``.

Ordre de priorité : une variable déjà présente dans l'environnement du système
gagne toujours sur la valeur du fichier ``.env``.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

__all__ = ["load_dotenv", "get", "get_bool", "get_int", "get_list", "get_choice"]

_TRUE_VALUES = {"1", "true", "t", "yes", "y", "on", "oui", "vrai"}
_FALSE_VALUES = {"0", "false", "f", "no", "n", "off", "non", "faux"}


def load_dotenv(path: str | Path) -> bool:
    """Charge un fichier ``.env`` dans ``os.environ`` sans écraser l'existant.

    Retourne ``True`` si le fichier a été trouvé et lu. Le format accepté est
    volontairement restreint : ``CLE=valeur``, commentaires commençant par
    ``#``, valeurs éventuellement entourées de guillemets simples ou doubles.
    """
    dotenv_path = Path(path)
    if not dotenv_path.is_file():
        return False

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        # Ignore une éventuelle ligne ``export CLE=valeur``.
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        # ``setdefault`` : l'environnement réel reste prioritaire.
        os.environ.setdefault(key, value)
    return True


def get(name: str, default: str | None = None) -> str | None:
    """Retourne la valeur brute d'une variable, ``default`` si absente/vide."""
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip()
    return value if value != "" else default


def get_bool(name: str, default: bool = False) -> bool:
    """Interprète une variable comme un booléen (``true/1/oui`` ...)."""
    raw = get(name)
    if raw is None:
        return default
    lowered = raw.lower()
    if lowered in _TRUE_VALUES:
        return True
    if lowered in _FALSE_VALUES:
        return False
    return default


def get_int(name: str, default: int) -> int:
    """Interprète une variable comme un entier, ``default`` si invalide."""
    raw = get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def get_list(name: str, default: Iterable[str] | None = None) -> list[str]:
    """Interprète une variable comme une liste séparée par des virgules."""
    raw = get(name)
    if raw is None:
        return list(default or [])
    return [item.strip() for item in raw.split(",") if item.strip()]


def get_choice(name: str, choices: Iterable[str], default: str) -> str:
    """Retourne la valeur uniquement si elle fait partie des choix autorisés."""
    allowed = {str(choice).lower(): str(choice) for choice in choices}
    raw = get(name)
    if raw is None:
        return default
    return allowed.get(raw.lower(), default)
