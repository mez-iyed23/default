"""Routes M1 (montees sous ``/api/v1/schedule/``)."""
from django.urls import path

from . import views

app_name = "schedule"

urlpatterns = [
    # CDC M1 : grille horaire officielle et calendrier academique
    path("slots/", views.SlotGridView.as_view(), name="slot-grid"),
    path("department-settings/", views.DepartmentSettingsView.as_view(), name="department-settings"),
    path("debt-choices/mine/", views.MyDebtChoicesView.as_view(), name="my-debt-choices"),
    path("debt-choices/<int:pk>/", views.DebtSessionChoiceView.as_view(), name="debt-session-choice"),
    path("calendar/", views.CalendarListCreateView.as_view(), name="calendar-list"),
    path("calendar/<int:pk>/", views.CalendarDetailView.as_view(), name="calendar-detail"),
    # Salles et disponibilite (R13)
    path("rooms/", views.RoomListCreateView.as_view(), name="room-list"),
    path("rooms/availability/", views.RoomAvailabilityView.as_view(), name="room-availability"),
    path("room-bookings/", views.RoomBookingListCreateView.as_view(), name="room-booking-list"),
    path("rooms/<int:pk>/", views.RoomDetailView.as_view(), name="room-detail"),
    # Seances
    path("sessions/", views.SessionListCreateView.as_view(), name="session-list"),
    path("sessions/conflicts/", views.ConflictCheckView.as_view(), name="session-conflicts"),
    path("conflicts/report/", views.ConflictReportView.as_view(), name="conflict-report"),
    path("sessions/<int:pk>/", views.SessionDetailView.as_view(), name="session-detail"),
    path("sessions/<int:pk>/cancel/", views.SessionCancelView.as_view(), name="session-cancel"),
    # Rattrapages (bonus)
    path("sessions/<int:pk>/makeup/", views.MakeupCreateView.as_view(), name="session-makeup"),
    path("sessions/<int:pk>/makeup-decision/", views.MakeupDecisionView.as_view(), name="makeup-decision"),
    # Cours supplementaires demandes par l'enseignant au departement
    path("extra-classes/", views.ExtraClassListCreateView.as_view(), name="extra-class-list"),
    path(
        "extra-classes/<int:pk>/decision/",
        views.ExtraClassDecisionView.as_view(),
        name="extra-class-decision",
    ),
    # M2/M3 : compteur QR de 20 minutes (absence presume + notifications)
    path("qr-deadlines/", views.QrDeadlineListView.as_view(), name="qr-deadline-list"),
    path("sessions/<int:pk>/qr-deadline/", views.SessionNoShowView.as_view(), name="session-qr-deadline"),
    path(
        "sessions/<int:pk>/qr-deadline/reset/",
        views.SessionNoShowResetView.as_view(),
        name="session-qr-deadline-reset",
    ),
    # CDC M3 : absences enseignants
    path("sessions/<int:pk>/absence/", views.SessionAbsenceDeclareView.as_view(), name="session-absence"),
    # CDC M1 : examens (EMD)
    path("exams/", views.ExamListCreateView.as_view(), name="exam-list"),
    path("exams/conflicts/", views.ExamConflictCheckView.as_view(), name="exam-conflicts"),
    path("exams/<int:pk>/", views.ExamDetailView.as_view(), name="exam-detail"),
    path("exams/<int:pk>/publish/", views.ExamPublishView.as_view(), name="exam-publish"),
    path("teacher-absences/", views.TeacherAbsenceListView.as_view(), name="teacher-absence-list"),
    path("teacher-absences/<int:pk>/regularize/", views.TeacherAbsenceDetailView.as_view(), name="teacher-absence-regularize"),
    path("teacher-absences/<int:pk>/decision/", views.TeacherAbsenceDecisionView.as_view(), name="teacher-absence-decision"),
    # Vues d'emploi du temps
    path("timetable/week/", views.WeekTimetableView.as_view(), name="timetable-week"),
    path("timetable/semester/", views.SemesterTimetableView.as_view(), name="timetable-semester"),
    path("timetable/ics/", views.TimetableIcsView.as_view(), name="timetable-ics"),
    path("timetable/overview/", views.SemesterOverviewView.as_view(), name="timetable-overview"),
    # Publication / verrouillage
    path("publications/", views.PublicationListCreateView.as_view(), name="publication-list"),
    path("publications/publish/", views.PublicationPublishView.as_view(), name="publication-publish"),
    path("publications/<int:pk>/approve/", views.PublicationApproveView.as_view(), name="publication-approve"),
    path("publications/<int:pk>/reject/", views.PublicationRejectView.as_view(), name="publication-reject"),
    path("publications/<int:pk>/cancel/", views.PublicationCancelView.as_view(), name="publication-cancel"),
    # CDC M5 / M6 : rapports et editions PDF
    path("reports/occupancy/", views.RoomOccupancyView.as_view(), name="report-occupancy"),
    path("reports/workload/", views.TeacherWorkloadView.as_view(), name="report-workload"),
    path("reports/departments/", views.FacultyComparisonView.as_view(), name="report-departments"),
    path("reports/timetable.pdf", views.TimetablePdfView.as_view(), name="report-timetable-pdf"),
    path("reports/occupancy.pdf", views.OccupancyPdfView.as_view(), name="report-occupancy-pdf"),
    path("reports/workload.pdf", views.WorkloadPdfView.as_view(), name="report-workload-pdf"),
    path("reports/emd.pdf", views.ExamPdfView.as_view(), name="report-exam-pdf"),
]
