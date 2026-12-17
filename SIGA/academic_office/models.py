from django.core.exceptions import ValidationError
from django.db import models

from users.models import Student, Teacher


class AcademicYear(models.Model):
    name = models.CharField(max_length=20, unique=True)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ("-start_date",)

    def clean(self):
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            raise ValidationError({"end_date": "End date must be after start date."})

    def __str__(self):
        return self.name


class Grade(models.Model):
    name = models.CharField(max_length=100)
    level = models.PositiveSmallIntegerField(unique=True)

    class Meta:
        ordering = ("level",)

    def __str__(self):
        return self.name


class Section(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name="sections")
    name = models.CharField(max_length=20)

    class Meta:
        ordering = ("grade__level", "name")
        constraints = [
            models.UniqueConstraint(
                fields=("grade", "name"),
                name="unique_section_per_grade",
            ),
        ]

    def __str__(self):
        return f"{self.grade} - {self.name}"


class Subject(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name="subjects")
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ("grade__level", "name")

    def __str__(self):
        return f"{self.name} ({self.grade})"


class AcademicPeriod(models.Model):
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="periods",
    )
    number = models.PositiveSmallIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ("academic_year__start_date", "number")
        constraints = [
            models.UniqueConstraint(
                fields=("academic_year", "number"),
                name="unique_period_number_per_year",
            ),
            models.CheckConstraint(
                condition=models.Q(number__gt=0),
                name="academic_period_number_positive",
            ),
        ]

    def clean(self):
        errors = {}
        if self.start_date and self.end_date and self.start_date >= self.end_date:
            errors["end_date"] = "End date must be after start date."

        if self.academic_year_id and self.start_date and self.end_date:
            academic_year = self.academic_year
            if (
                self.start_date < academic_year.start_date
                or self.end_date > academic_year.end_date
            ):
                errors["start_date"] = (
                    "Period dates must be within the academic year dates."
                )
            overlapping_periods = AcademicPeriod.objects.filter(
                academic_year_id=self.academic_year_id,
                start_date__lt=self.end_date,
                end_date__gt=self.start_date,
            ).exclude(pk=self.pk)
            if overlapping_periods.exists():
                errors["start_date"] = "Academic periods cannot overlap."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.academic_year} - Period {self.number}"


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        WITHDRAWN = "withdrawn", "Withdrawn"

    student = models.ForeignKey(
        Student,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="enrollments",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-academic_year__start_date", "student__last_name")
        constraints = [
            models.UniqueConstraint(
                fields=("student", "academic_year"),
                condition=models.Q(status="active"),
                name="unique_student_enrollment_per_year",
            ),
        ]

    @property
    def grade(self):
        return self.section.grade

    def __str__(self):
        return f"{self.student} - {self.academic_year} - {self.section}"


class TeachingAssignment(models.Model):
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.PROTECT,
        related_name="teaching_assignments",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="teaching_assignments",
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="teaching_assignments",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="teaching_assignments",
    )

    class Meta:
        ordering = (
            "-academic_year__start_date",
            "section__grade__level",
            "section__name",
            "subject__name",
        )
        constraints = [
            models.UniqueConstraint(
                fields=("subject", "section", "academic_year"),
                name="unique_subject_assignment_per_section_year",
            ),
        ]

    @property
    def grade(self):
        return self.section.grade

    def clean(self):
        errors = {}
        if self.subject_id and self.section_id:
            if self.subject.grade_id != self.section.grade_id:
                errors["subject"] = (
                    "The subject must belong to the section's grade."
                )

        if self.teacher_id and not self.teacher.is_active:
            errors["teacher"] = "Inactive teachers cannot receive assignments."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f"{self.teacher} - {self.subject} - {self.section} "
            f"({self.academic_year})"
        )
