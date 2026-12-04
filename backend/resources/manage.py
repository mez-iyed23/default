#!/usr/bin/env python
"""Point d'entrée Django du backend P4 — M3 (gestion des ressources)."""

import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:  # pragma: no cover - dépend de l'environnement
        raise ImportError(
            "Django est introuvable. Activez l'environnement virtuel puis "
            "installez les dépendances : pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
