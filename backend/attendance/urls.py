"""Routes du module presences (montees sous ``/api/v1/attendance/``)."""
from django.urls import path

from . import views

app_name = "attendance"

urlpatterns = [
    # M1 / M2 - feuilles de presence
    path("sessions/", views.SessionListCreateView.as_view(), name="session-list"),
    path("sessions/<int:pk>/roster/", views.SessionRosterView.as_view(), name="session-roster"),
    path("sessions/<int:pk>/records/", views.SessionMarkView.as_view(), name="session-mark"),
    path("sessions/<int:pk>/records/bulk/", views.SessionBulkMarkView.as_view(), name="session-bulk-mark"),
    path("sessions/<int:pk>/close/", views.SessionCloseView.as_view(), name="session-close"),
    # M2 - QR dynamique
    path("sessions/<int:pk>/qr/start/", views.QrStartView.as_view(), name="qr-start"),
    path("sessions/<int:pk>/qr/", views.QrStateView.as_view(), name="qr-state"),
    path("sessions/<int:pk>/qr/close/", views.QrCloseView.as_view(), name="qr-close"),
    path("qr/scan/", views.QrScanView.as_view(), name="qr-scan"),
    # M3 - justificatifs
    path("me/absences/", views.MyAbsencesView.as_view(), name="my-absences"),
    path("absences/<int:pk>/justification/", views.JustificationCreateView.as_view(), name="justification-create"),
    path("justifications/", views.JustificationListView.as_view(), name="justification-list"),
    path("justifications/<int:pk>/decision/", views.JustificationDecisionView.as_view(), name="justification-decision"),
    path("justifications/<int:pk>/document/", views.JustificationDocumentView.as_view(), name="justification-document"),
    # M4 / M5 - compteurs et alertes
    path("counters/", views.AbsenceCounterListView.as_view(), name="counter-list"),
    path("modules/<int:pk>/absence-policy/", views.ModuleAbsencePolicyView.as_view(), name="module-absence-policy"),
    path("alerts/", views.AlertListView.as_view(), name="alert-list"),
    path("alerts/<int:pk>/decision/", views.AlertDecisionView.as_view(), name="alert-decision"),
    # B1 - rapports
    path("reports/", views.ReportView.as_view(), name="report"),
    path("reports/decision/", views.ReportDecisionView.as_view(), name="report-decision"),
    # B2 - exclusion d'examen
    path("exclusions/", views.ExclusionListCreateView.as_view(), name="exclusion-list"),
    path("exclusions/preview/", views.ExclusionPreviewView.as_view(), name="exclusion-preview"),
    path("exclusions/<int:pk>/decision/", views.ExclusionDecisionView.as_view(), name="exclusion-decision"),
    path("exclusions/<int:pk>/document/", views.ExclusionDocumentView.as_view(), name="exclusion-document"),
    path("exclusions/verify/<str:token>/", views.ExclusionVerifyView.as_view(), name="exclusion-verify"),
    # B3 - PROGRES
    path("progres/status/", views.ProgresStatusView.as_view(), name="progres-status"),
    path("progres/sync/", views.ProgresSyncView.as_view(), name="progres-sync"),
]
