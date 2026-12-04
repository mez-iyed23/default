"""Commande ``seed_roles`` : garantit la présence du référentiel des rôles.

    python manage.py seed_roles

Idempotente : peut être rejouée sans effet de bord.
"""

from django.core.management.base import BaseCommand

from authorization.services import DEFAULT_ROLES, ensure_default_roles


class Command(BaseCommand):
    help = "Crée les rôles manquants (A1, A2, A3, N1, N2, N3)."

    def handle(self, *args, **options):
        roles = ensure_default_roles()
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(roles)} rôle(s) disponibles : "
                + ", ".join(sorted(roles))
            )
        )
        for code, label, level, _ in DEFAULT_ROLES:
            self.stdout.write(f"  {code:<3} niveau {level:<3} {label}")
