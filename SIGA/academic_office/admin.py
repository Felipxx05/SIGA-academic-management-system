from django.contrib import admin

from .models import (
    AcademicPeriod,
    AcademicYear,
    Enrollment,
    Grade,
    Section,
    Subject,
    TeachingAssignment,
)


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date")
    ordering = ("-start_date",)


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("level", "name")
    ordering = ("level",)


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("name", "grade")
    list_filter = ("grade",)
    search_fields = ("name", "grade__name")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "grade")
    list_filter = ("grade",)
    search_fields = ("code", "name", "grade__name")


@admin.register(AcademicPeriod)
class AcademicPeriodAdmin(admin.ModelAdmin):
    list_display = ("academic_year", "number", "start_date", "end_date")
    list_filter = ("academic_year",)
    ordering = ("academic_year", "number")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "grade", "section", "academic_year", "status")
    list_filter = ("academic_year", "section__grade", "section", "status")
    search_fields = (
        "student__identification_code",
        "student__first_name",
        "student__last_name",
    )
    readonly_fields = ("enrolled_at",)


@admin.register(TeachingAssignment)
class TeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = ("teacher", "subject", "grade", "section", "academic_year")
    list_filter = ("academic_year", "section__grade", "section", "subject")
    search_fields = (
        "teacher__identification_code",
        "teacher__first_name",
        "teacher__last_name",
        "subject__name",
    )
