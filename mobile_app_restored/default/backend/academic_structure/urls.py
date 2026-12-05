"""Routes de la structure académique (montées sous ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AcademicYearViewSet,
    DebtEnrollmentViewSet,
    DepartmentViewSet,
    FacultyViewSet,
    ModuleViewSet,
    ProgramViewSet,
    SemesterViewSet,
    StudentEnrollmentViewSet,
    TeachingAssignmentViewSet,
    TeachingUnitViewSet,
)

app_name = "academic_structure"

router = DefaultRouter()
router.register("faculties", FacultyViewSet, basename="faculty")
router.register("departments", DepartmentViewSet, basename="department")
router.register("programs", ProgramViewSet, basename="program")
router.register("academic-years", AcademicYearViewSet, basename="academic-year")
router.register("semesters", SemesterViewSet, basename="semester")
router.register("teaching-units", TeachingUnitViewSet, basename="teaching-unit")
router.register("modules", ModuleViewSet, basename="module")
router.register("enrollments", StudentEnrollmentViewSet, basename="enrollment")
router.register("teaching-assignments", TeachingAssignmentViewSet, basename="teaching-assignment")
router.register("debt-enrollments", DebtEnrollmentViewSet, basename="debt-enrollment")

urlpatterns = [path("", include(router.urls))]
