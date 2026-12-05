"""Administration des notes de module (lecture seule dans l'application).

Les notes sont saisies ici (ou importées) : l'API mobile ne monte aucune
route d'écriture, une note ne peut jamais être modifiée depuis le téléphone.
"""

from django.contrib import admin

from .models import StudentGrade

__all__ = ["StudentGradeAdmin"]


@admin.register(StudentGrade)
class StudentGradeAdmin(admin.ModelAdmin):
    list_display = ("student", "module", "td", "tp", "exam", "moyenne")
    list_filter = ("module__teaching_unit__program",)
    search_fields = (
        "student__matricule",
        "student__last_name",
        "module__code",
        "module__name",
    )
    autocomplete_fields = ("student", "module")

    @admin.display(description="Moyenne")
    def moyenne(self, obj):
        return obj.moyenne
