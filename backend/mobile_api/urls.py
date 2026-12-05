"""Routes de l'API mobile (montées sous ``/api/v1/mobile/``)."""

from django.urls import path

from . import auth_views, professor_views, shared_views, student_views, views

app_name = "mobile_api"

urlpatterns = [
    # Double rôle : connexion et profil
    path("auth/login/", auth_views.MobileLoginView.as_view(), name="login"),
    path(
        "profile/", views.MobileProfileView.as_view(), name="profile"
    ),
    # Notifications partagées (étudiant et professeur)
    path(
        "notifications/",
        shared_views.MobileNotificationsView.as_view(),
        name="notifications",
    ),
    path(
        "notifications/<int:pk>/read/",
        shared_views.MobileNotificationReadView.as_view(),
        name="notification-read",
    ),
    path(
        "notifications/read-all/",
        shared_views.MobileNotificationsReadAllView.as_view(),
        name="notifications-read-all",
    ),
    # Espace étudiant (A1)
    path(
        "student/profile/",
        student_views.StudentProfileView.as_view(),
        name="student-profile",
    ),
    path(
        "student/timetable/",
        student_views.StudentTimetableView.as_view(),
        name="student-timetable",
    ),
    path(
        "student/grades/",
        student_views.StudentGradesView.as_view(),
        name="student-grades",
    ),
    path(
        "student/absences/",
        student_views.StudentAbsencesView.as_view(),
        name="student-absences",
    ),
    path(
        "student/attendance/scan/",
        student_views.StudentScanView.as_view(),
        name="student-scan",
    ),
    # Espace professeur (A2)
    path(
        "professor/schedule/",
        professor_views.ProfessorScheduleView.as_view(),
        name="professor-schedule",
    ),
    path(
        "professor/sessions/<int:pk>/qr/start/",
        professor_views.ProfessorQrStartView.as_view(),
        name="professor-qr-start",
    ),
    path(
        "professor/sessions/<int:pk>/roll-call/",
        professor_views.ProfessorRollCallView.as_view(),
        name="professor-roll-call",
    ),
    path(
        "professor/attendance/history/",
        professor_views.ProfessorAttendanceHistoryView.as_view(),
        name="professor-history",
    ),
    path(
        "professor/rollcall-deadlines/",
        professor_views.ProfessorDeadlinesView.as_view(),
        name="professor-deadlines",
    ),
    path(
        "professor/announcements/",
        professor_views.ProfessorAnnouncementView.as_view(),
        name="professor-announcements",
    ),
    path(
        "professor/schedule-requests/",
        professor_views.ProfessorScheduleRequestView.as_view(),
        name="professor-schedule-requests",
    ),
    path(
        "professor/schedule-requests/<int:pk>/decision/",
        professor_views.ProfessorScheduleRequestDecisionView.as_view(),
        name="professor-schedule-request-decision",
    ),
    path(
        "professor/absence-declarations/",
        professor_views.ProfessorAbsenceDeclarationView.as_view(),
        name="professor-absence-declarations",
    ),
    # Écrans historiques de la première version de l'application
    path("dashboard/", views.MobileDashboardView.as_view(), name="dashboard"),
    path("schedule/", views.MobileScheduleView.as_view(), name="schedule"),
    path("exams/", views.MobileExamsView.as_view(), name="exams"),
    path("absences/", views.MobileAbsencesView.as_view(), name="absences"),
    path("debts/", views.MobileDebtsView.as_view(), name="debts"),
    path("resources/", views.MobileResourcesView.as_view(), name="resources"),
    path(
        "justifications/",
        views.MobileJustificationListView.as_view(),
        name="justifications",
    ),
    path(
        "justifications/submit/",
        views.MobileJustificationSubmitView.as_view(),
        name="justification-submit",
    ),
    path(
        "attendance/sheets/",
        views.MobileAttendanceSheetsView.as_view(),
        name="attendance-sheets",
    ),
    path("stats/", views.MobileDepartmentStatsView.as_view(), name="stats"),
]
