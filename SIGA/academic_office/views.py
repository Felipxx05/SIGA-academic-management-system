from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ReadOnlyModelViewSet

from users.models import Teacher, User

from .models import (
    AcademicPeriod,
    AcademicYear,
    Enrollment,
    Grade,
    Section,
    Subject,
    TeachingAssignment,
)
from .permissions import (
    CanReadOwnEnrollmentOrAdmin,
    CanReadTeacherProfile,
    IsAcademicAdministrator,
)
from .serializers import (
    AcademicImportUploadSerializer,
    AcademicPeriodSerializer,
    AcademicYearSerializer,
    EnrollmentSerializer,
    GradeSerializer,
    SectionSerializer,
    SubjectSerializer,
    ImportSummarySerializer,
    TeacherProfileSerializer,
    TeachingAssignmentSerializer,
)
from .importer import ImportFileError, import_records, read_import_file


@extend_schema(tags=["Academic years"])
class AcademicYearViewSet(ReadOnlyModelViewSet):
    queryset = AcademicYear.objects.all()
    serializer_class = AcademicYearSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["Grades"])
class GradeViewSet(ReadOnlyModelViewSet):
    queryset = Grade.objects.all()
    serializer_class = GradeSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["Sections"])
class SectionViewSet(ReadOnlyModelViewSet):
    queryset = Section.objects.select_related("grade")
    serializer_class = SectionSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["Subjects"])
class SubjectViewSet(ReadOnlyModelViewSet):
    queryset = Subject.objects.select_related("grade")
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["Academic periods"])
class AcademicPeriodViewSet(ReadOnlyModelViewSet):
    queryset = AcademicPeriod.objects.select_related("academic_year")
    serializer_class = AcademicPeriodSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(tags=["Enrollments"])
class EnrollmentViewSet(ReadOnlyModelViewSet):
    queryset = Enrollment.objects.select_related(
        "student",
        "section__grade",
        "academic_year",
    )
    serializer_class = EnrollmentSerializer
    permission_classes = [CanReadOwnEnrollmentOrAdmin]

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        if user.is_superuser or user.role == User.Role.ADMIN:
            return queryset
        return queryset.filter(student_id=user.pk)


@extend_schema(tags=["Teaching assignments"])
class TeachingAssignmentViewSet(ReadOnlyModelViewSet):
    queryset = TeachingAssignment.objects.select_related(
        "teacher",
        "subject__grade",
        "section__grade",
        "academic_year",
    )
    serializer_class = TeachingAssignmentSerializer
    permission_classes = [IsAuthenticated]


@extend_schema(
    tags=["Teacher profile"],
    parameters=[
        OpenApiParameter(
            name="teacher_id",
            type=int,
            required=False,
            description="Teacher ID. Available to administrators only.",
        ),
    ],
)
class TeacherProfileView(generics.RetrieveAPIView):
    serializer_class = TeacherProfileSerializer
    permission_classes = [CanReadTeacherProfile]
    http_method_names = ["get", "head", "options"]

    def get_object(self):
        user = self.request.user
        if user.role == User.Role.TEACHER:
            teacher_id = user.pk
        else:
            raw_teacher_id = self.request.query_params.get("teacher_id")
            if raw_teacher_id is None:
                raise ValidationError(
                    {"teacher_id": "Administrators must provide a teacher ID."}
                )
            try:
                teacher_id = int(raw_teacher_id)
            except ValueError as exc:
                raise ValidationError(
                    {"teacher_id": "A valid teacher ID is required."}
                ) from exc

        queryset = Teacher.objects.prefetch_related(
            "teaching_assignments__subject__grade",
            "teaching_assignments__section__grade",
            "teaching_assignments__academic_year",
        )
        return get_object_or_404(queryset, pk=teacher_id)


@extend_schema(
    tags=["Data import"],
    request=AcademicImportUploadSerializer,
    responses={200: ImportSummarySerializer},
    description=(
        "Imports .csv files with a record_type column or .xlsx workbooks with "
        "one worksheet per record type. Supported record types and columns: "
        "academic_year (name, start_date, end_date), grade (level, name), "
        "section (grade_level, name), subject (grade_level, code, name), "
        "academic_period (academic_year, number, start_date, end_date), "
        "student (identification_code, username, first_name, last_name, "
        "date_of_birth, status), teacher (identification_code, username, "
        "first_name, last_name, date_of_birth, specialty, is_active), "
        "enrollment (student_code, academic_year, grade_level, section, status), "
        "and teaching_assignment (teacher_code, subject_code, academic_year, "
        "grade_level, section). Dates use YYYY-MM-DD or DD/MM/YYYY. Rows are "
        "processed in dependency order, each in its own transaction. Existing "
        "records are updated by their natural key. New student and teacher "
        "accounts receive unusable passwords and must be assigned credentials "
        "by an administrator."
    ),
)
class AcademicDataImportView(generics.GenericAPIView):
    serializer_class = AcademicImportUploadSerializer
    permission_classes = [IsAcademicAdministrator]
    parser_classes = [MultiPartParser]

    def post(self, request, *args, **kwargs):
        upload_serializer = self.get_serializer(data=request.data)
        upload_serializer.is_valid(raise_exception=True)
        uploaded_file = upload_serializer.validated_data["file"]

        try:
            records, parse_errors = read_import_file(uploaded_file)
        except ImportFileError as exc:
            raise ValidationError({"file": str(exc)}) from exc

        return Response(import_records(records, initial_errors=parse_errors))
