"""Routes M1 (montees sous ``/api/v1/schedule/``)."""
from django.urls import path

from . import views

app_name = "schedule"

urlpatterns = [
    # Salles et disponibilite (R13)
    path("rooms/", views.RoomListCreateView.as_view(), name="room-list"),
    path("rooms/availability/", views.RoomAvailabilityView.as_view(), name="room-availability"),
    path("rooms/<int:pk>/", views.RoomDetailView.as_view(), name="room-detail"),
    # Seances
    path("sessions/", views.SessionListCreateView.as_view(), name="session-list"),
    path("sessions/conflicts/", views.ConflictCheckView.as_view(), name="session-conflicts"),
    path("sessions/<int:pk>/", views.SessionDetailView.as_view(), name="session-detail"),
    path("sessions/<int:pk>/cancel/", views.SessionCancelView.as_view(), name="session-cancel"),
    # Rattrapages (bonus)
    path("sessions/<int:pk>/makeup/", views.MakeupCreateView.as_view(), name="session-makeup"),
    path("sessions/<int:pk>/makeup-decision/", views.MakeupDecisionView.as_view(), name="makeup-decision"),
    # Vues d'emploi du temps
    path("timetable/week/", views.WeekTimetableView.as_view(), name="timetable-week"),
    path("timetable/semester/", views.SemesterTimetableView.as_view(), name="timetable-semester"),
    path("timetable/ics/", views.TimetableIcsView.as_view(), name="timetable-ics"),
    path("timetable/overview/", views.SemesterOverviewView.as_view(), name="timetable-overview"),
    # Publication / verrouillage
    path("publications/", views.PublicationListCreateView.as_view(), name="publication-list"),
    path("publications/<int:pk>/approve/", views.PublicationApproveView.as_view(), name="publication-approve"),
    path("publications/<int:pk>/reject/", views.PublicationRejectView.as_view(), name="publication-reject"),
    path("publications/<int:pk>/cancel/", views.PublicationCancelView.as_view(), name="publication-cancel"),
]
