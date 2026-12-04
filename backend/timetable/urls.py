"""Routage du module emploi du temps (monté sous ``/api/v1/``)."""

from django.urls import path

from .views import (
    ConflitListView,
    CreneauListView,
    DemandeDecisionView,
    DemandeListCreateView,
    EmploiDuTempsDetailView,
    EmploiDuTempsPublierView,
    EmploiDuTempsValiderView,
    JournalListView,
    NotificationListView,
    NotificationLueView,
    R13MockDisponibiliteView,
    SalleListView,
    SeanceDetailView,
    SeanceListCreateView,
    SemestreListView,
)

urlpatterns = [
    # Référentiels
    path("semestres/", SemestreListView.as_view(), name="semestre-list"),
    path("creneaux/", CreneauListView.as_view(), name="creneau-list"),
    path("salles/", SalleListView.as_view(), name="salle-list"),
    # Emploi du temps et séances
    path("emploi-du-temps/", EmploiDuTempsDetailView.as_view(), name="emploi-du-temps"),
    path(
        "emploi-du-temps/valider/",
        EmploiDuTempsValiderView.as_view(),
        name="emploi-du-temps-valider",
    ),
    path(
        "emploi-du-temps/publier/",
        EmploiDuTempsPublierView.as_view(),
        name="emploi-du-temps-publier",
    ),
    path("emploi-du-temps/conflits/", ConflitListView.as_view(), name="emploi-du-temps-conflits"),
    path("seances/", SeanceListCreateView.as_view(), name="seance-list"),
    path("seances/<int:pk>/", SeanceDetailView.as_view(), name="seance-detail"),
    # Traçabilité (sécurité)
    path("emploi-du-temps/journal/", JournalListView.as_view(), name="emploi-du-temps-journal"),
    # Demandes de modification
    path("demandes/", DemandeListCreateView.as_view(), name="demande-list"),
    path("demandes/<int:pk>/decision/", DemandeDecisionView.as_view(), name="demande-decision"),
    # Notifications in-app
    path("notifications/", NotificationListView.as_view(), name="notification-list"),
    path("notifications/<int:pk>/lue/", NotificationLueView.as_view(), name="notification-lue"),
    # Mock R13
    path(
        "mock/r13/salles/<str:code>/disponibilite/",
        R13MockDisponibiliteView.as_view(),
        name="mock-r13-disponibilite",
    ),
]
