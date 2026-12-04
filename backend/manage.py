#!/usr/bin/env python
"""Utilitaire en ligne de commande de Django pour les tâches administratives.

Toutes les commandes du projet passent par ce fichier, par exemple :

    python manage.py check
    python manage.py makemigrations
    python manage.py migrate
    python manage.py runserver 127.0.0.1:8000
"""

import os
import sys
from pathlib import Path


def main() -> None:
    """Lance une commande d'administration Django."""
    # Le dossier ``backend/`` doit être sur le chemin d'import pour que les
    # applications (authentication, authorization, ...) soient trouvables.
    base_dir = Path(__file__).resolve().parent
    if str(base_dir) not in sys.path:
        sys.path.insert(0, str(base_dir))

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
