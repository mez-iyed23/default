"""Administration Django du module emploi du temps."""

from django.contrib import admin

from .models import (
    Creneau,
    DemandeModification,
    EmploiDuTemps,
    JournalAction,
    Notification,
    Salle,
    Seance,
    Semestre,
)


@admin.register(Semestre)
class SemestreAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "annee_universitaire", "date_debut", "date_fin")
    list_filter = ("annee_universitaire",)
    search_fields = ("code", "libelle")


@admin.register(EmploiDuTemps)
class EmploiDuTempsAdmin(admin.ModelAdmin):
    list_display = ("semestre", "statut", "verrouille", "valide_le", "publie_le")
    list_filter = ("statut", "verrouille")


@admin.register(Creneau)
class CreneauAdmin(admin.ModelAdmin):
    list_display = ("ordre", "heure_debut", "heure_fin")
    ordering = ("ordre",)


@admin.register(Salle)
class SalleAdmin(admin.ModelAdmin):
    list_display = ("code", "batiment", "capacite", "statut")
    list_filter = ("statut", "batiment")
    search_fields = ("code", "batiment")


@admin.register(Seance)
class SeanceAdmin(admin.ModelAdmin):
    list_display = (
        "module", "type", "groupe", "enseignant", "salle", "jour", "creneau",
        "date_ponctuelle", "statut", "semestre",
    )
    list_filter = ("semestre", "type", "statut", "jour", "salle")
    search_fields = ("module__code", "enseignant__username", "salle__code")
    autocomplete_fields = ("groupe",)
    raw_id_fields = ("module", "enseignant", "created_by")


@admin.register(DemandeModification)
class DemandeModificationAdmin(admin.ModelAdmin):
    list_display = ("seance", "type", "demandeur", "statut", "date_proposee", "created_at")
    list_filter = ("statut", "type")
    readonly_fields = ("decide_par", "decide_le", "seance_creee")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("utilisateur", "titre", "type", "lu", "created_at")
    list_filter = ("type", "lu")
    search_fields = ("titre", "utilisateur__username")


@admin.register(JournalAction)
class JournalActionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "utilisateur", "action", "cible_type", "cible_id")
    list_filter = ("action", "cible_type")
    readonly_fields = ("utilisateur", "action", "cible_type", "cible_id", "details")
