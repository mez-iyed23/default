"""Commande ``create_top_authority`` : amorce le premier compte N3.

    python manage.py create_top_authority --matricule ADMIN01 \\
        --first-name Admin --last-name Rectorat

Sans ``--password``, le compte est créé avec un mot de passe inutilisable : il
faut alors définir un mot de passe avec ``python manage.py changepassword
ADMIN01``. Aucun mot de passe n'est jamais affiché par cette commande.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from authorization.services import assign_role, ensure_default_roles

User = get_user_model()


class Command(BaseCommand):
    help = "Crée (ou réutilise) un compte d'autorité supérieure N3."

    def add_arguments(self, parser):
        parser.add_argument("--matricule", required=True)
        parser.add_argument("--first-name", default="Administrateur")
        parser.add_argument("--last-name", default="Rectorat")
        parser.add_argument("--email", default=None)
        parser.add_argument(
            "--password",
            default=None,
            help="Optionnel. Préférer « manage.py changepassword » ensuite.",
        )

    def handle(self, *args, **options):
        ensure_default_roles()

        matricule = User.normalize_matricule(options["matricule"])
        if not matricule:
            raise CommandError("Le matricule est obligatoire.")

        user = User.objects.filter(matricule__iexact=matricule).first()
        created = False
        if user is None:
            user = User(
                matricule=matricule,
                first_name=options["first_name"],
                last_name=options["last_name"],
                email=options["email"],
                source=User.Source.ADMIN,
                is_staff=True,
            )
            if options["password"]:
                user.set_password(options["password"])
            else:
                user.set_unusable_password()
            user.save()
            created = True

        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=["is_staff", "updated_at"])

        grant, was_created = assign_role(
            user, "N3", actor=None, reason="Amorçage de l'autorité supérieure"
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Compte {matricule} {'créé' if created else 'existant'} — "
                f"rôle N3 {'attribué' if was_created else 'déjà présent'}."
            )
        )
        if created and not options["password"]:
            self.stdout.write(
                self.style.WARNING(
                    "Aucun mot de passe défini. Exécutez : "
                    f"python manage.py changepassword {matricule}"
                )
            )
