"""M0 - fiches de voeux des enseignants et affectation des charges.

Le module est en amont de M1 : une charge confirmee cree une affectation P1
(``academic_structure.TeachingAssignment``), que M1 utilise deja pour autoriser
un enseignant a dispenser un module.
"""
from django.apps import AppConfig


class ChargesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "charges"
    label = "charges"
    verbose_name = "Fiches de voeux et charges (M0)"
