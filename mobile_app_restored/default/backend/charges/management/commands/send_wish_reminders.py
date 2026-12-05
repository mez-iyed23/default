"""RG-17 : rappel automatique 2 jours avant la fermeture d'une campagne de voeux."""
from django.core.management.base import BaseCommand

from charges.services import send_reminders


class Command(BaseCommand):
    help = "Notifie les enseignants qui n'ont pas depose leurs voeux 2 jours avant la fermeture."

    def handle(self, *args, **options):
        reminded = send_reminders()
        self.stdout.write(f"{len(reminded)} rappel(s) envoye(s).")
