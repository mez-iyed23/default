"""Met a jour l'adresse email de comptes de demo precis (idempotent).

``seed_demo`` ne modifie jamais l'email d'un compte deja cree (voir
``_compte``/``_etudiant``) : si l'adresse change pour un compte deja seede sur
un environnement existant (ex. deploiement Render), il faut la corriger une
fois, explicitement, avant de relancer ``seed_demo`` (qui refuserait sinon un
« collision » : email different de celui attendu).
"""
from __future__ import annotations

from django.core.management.base import BaseCommand

from authentication.models import User

#: (matricule, nouvelle adresse) — tenu en phase avec seed_demo.py.
COMPTES = (
    ("ETU-2026-014", "zeharabdou8@gmail.com"),
    ("ENS-0042", "zeharabdou81@gmail.com"),
    ("N1-DEPARTEMENT", "zeharabdou82@gmail.com"),
)


class Command(BaseCommand):
    help = "Met a jour l'email de comptes de demo precis, sans effet si deja a jour."

    def handle(self, *args, **options):
        for matricule, email in COMPTES:
            utilisateur = User.objects.filter(matricule=matricule).first()
            if utilisateur is None:
                self.stdout.write(f"Aucun compte '{matricule}' : rien a faire.")
                continue
            if utilisateur.email == email:
                continue
            utilisateur.email = email
            utilisateur.save(update_fields=["email"])
            self.stdout.write(self.style.SUCCESS(f"{matricule} -> {email}"))
