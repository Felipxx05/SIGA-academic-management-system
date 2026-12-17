from pathlib import Path

from rest_framework import serializers

from .importer import MAX_IMPORT_FILE_SIZE
from .models import (
    AcademicPeriod,
    AcademicYear,
    Enrollment,
    Grade,
    Section,
    Subject,
    Teacher,
    TeachingAssignment,
)


class AcademicYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = ("id", "name", "start_date", "end_date")
        read_only_fields = ("id",)


class GradeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Grade
        fields = ("id", "name", "level")
        read_only_fields = ("id",)


class SectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Section
        fields = ("id", "grade", "name")
        read_only_fields = ("id",)


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ("id", "grade", "code", "name")
        read_only_fields = ("id",)


class AcademicPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicPeriod
        fields = ("id", "academic_year", "number", "start_date", "end_date")
        read_only_fields = ("id",)


class EnrollmentSerializer(serializers.ModelSerializer):
    grade = serializers.IntegerField(source="section.grade_id", read_only=True)

    class Meta:
        model = Enrollment
        fields = (
            "id",
            "student",
            "grade",
            "section",
            "academic_year",
            "status",
            "enrolled_at",
        )
        read_only_fields = ("id", "grade", "enrolled_at")


class TeachingAssignmentSerializer(serializers.ModelSerializer):
    grade = serializers.IntegerField(source="section.grade_id", read_only=True)

    class Meta:
        model = TeachingAssignment
        fields = (
            "id",
            "teacher",
            "subject",
            "grade",
            "section",
            "academic_year",
        )
        read_only_fields = ("id", "grade")


class TeachingAssignmentSummarySerializer(serializers.ModelSerializer):
    grade = GradeSerializer(source="section.grade", read_only=True)
    section = SectionSerializer(read_only=True)
    subject = SubjectSerializer(read_only=True)
    academic_year = AcademicYearSerializer(read_only=True)

    class Meta:
        model = TeachingAssignment
        fields = ("id", "subject", "grade", "section", "academic_year")


class TeacherProfileSerializer(serializers.ModelSerializer):
    teaching_assignments = TeachingAssignmentSummarySerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Teacher
        fields = (
            "id",
            "identification_code",
            "first_name",
            "last_name",
            "specialty",
            "is_active",
            "teaching_assignments",
        )


class AcademicImportUploadSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, uploaded_file):
        extension = Path(uploaded_file.name).suffix.lower()
        if extension not in (".csv", ".xlsx"):
            raise serializers.ValidationError(
                "Only .csv and .xlsx files are supported."
            )
        if uploaded_file.size > MAX_IMPORT_FILE_SIZE:
            raise serializers.ValidationError("Import files cannot exceed 10 MB.")
        return uploaded_file


class ImportResultSerializer(serializers.Serializer):
    sheet = serializers.CharField()
    row = serializers.IntegerField()
    record_type = serializers.CharField(allow_blank=True)
    action = serializers.ChoiceField(choices=("created", "updated"))
    id = serializers.IntegerField()


class ImportErrorSerializer(serializers.Serializer):
    sheet = serializers.CharField()
    row = serializers.IntegerField()
    record_type = serializers.CharField(allow_blank=True)
    detail = serializers.JSONField()


class ImportSummarySerializer(serializers.Serializer):
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    failed = serializers.IntegerField()
    results = ImportResultSerializer(many=True)
    errors = ImportErrorSerializer(many=True)
