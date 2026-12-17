from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.urls import reverse
from openpyxl import Workbook
from rest_framework import status
from rest_framework.test import APITestCase

from users.models import Student, Teacher, User

from .models import (
    AcademicPeriod,
    AcademicYear,
    Enrollment,
    Grade,
    Section,
    Subject,
    TeachingAssignment,
)


class AcademicOfficeApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="academic-admin",
            password="Safe-admin-password-123!",
        )
        self.student = Student.objects.create_user(
            username="student1",
            password="Safe-student-password-123!",
            first_name="Ada",
            last_name="Lovelace",
            identification_code="STU-001",
            date_of_birth="2005-12-10",
        )
        self.teacher = Teacher.objects.create_user(
            username="teacher1",
            password="Safe-teacher-password-123!",
            first_name="Grace",
            last_name="Hopper",
            identification_code="TCH-001",
            date_of_birth="1980-12-09",
            specialty="Computer science",
        )
        self.academic_year = AcademicYear.objects.create(
            name="2026-2027",
            start_date=date(2026, 9, 1),
            end_date=date(2027, 7, 15),
        )
        self.grade = Grade.objects.create(name="First Grade", level=1)
        self.other_grade = Grade.objects.create(name="Second Grade", level=2)
        self.section = Section.objects.create(grade=self.grade, name="A")
        self.subject = Subject.objects.create(
            grade=self.grade,
            code="MATH-01",
            name="Mathematics",
        )
        self.other_subject = Subject.objects.create(
            grade=self.other_grade,
            code="SCI-02",
            name="Science",
        )
        self.client.force_authenticate(user=self.admin)

    def test_authenticated_users_can_read_academic_structure(self):
        self.client.force_authenticate(user=self.student)

        routes = (
            "academic-year-list",
            "grade-list",
            "section-list",
            "subject-list",
            "academic-period-list",
            "teaching-assignment-list",
        )
        for route in routes:
            with self.subTest(route=route):
                response = self.client.get(
                    reverse(f"academic_office:{route}")
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_academic_crud_endpoints_are_read_only(self):
        assignment = TeachingAssignment.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            section=self.section,
            academic_year=self.academic_year,
        )

        requests = (
            (
                "post",
                reverse("academic_office:academic-year-list"),
                {"name": "2027-2028"},
            ),
            (
                "put",
                reverse(
                    "academic_office:grade-detail",
                    args=[self.grade.pk],
                ),
                {"name": "Updated Grade", "level": self.grade.level},
            ),
            (
                "patch",
                reverse(
                    "academic_office:section-detail",
                    args=[self.section.pk],
                ),
                {"name": "B"},
            ),
            (
                "delete",
                reverse(
                    "academic_office:subject-detail",
                    args=[self.subject.pk],
                ),
                None,
            ),
            (
                "post",
                reverse("academic_office:enrollment-list"),
                {},
            ),
            (
                "post",
                reverse("academic_office:teaching-assignment-list"),
                {},
            ),
            (
                "delete",
                reverse(
                    "academic_office:teaching-assignment-detail",
                    args=[assignment.pk],
                ),
                None,
            ),
        )
        for method, url, data in requests:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data, format="json")
                self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_academic_period_model_validation_rejects_out_of_year_dates(self):
        period = AcademicPeriod(
            academic_year=self.academic_year,
            number=1,
            start_date=date(2026, 8, 31),
            end_date=date(2026, 12, 15),
        )

        with self.assertRaises(ValidationError):
            period.full_clean()

    def test_academic_period_model_validation_rejects_overlaps(self):
        AcademicPeriod.objects.create(
            academic_year=self.academic_year,
            number=1,
            start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 15),
        )
        overlapping_period = AcademicPeriod(
            academic_year=self.academic_year,
            number=2,
            start_date=date(2026, 12, 1),
            end_date=date(2027, 3, 15),
        )

        with self.assertRaises(ValidationError):
            overlapping_period.full_clean()

    def test_enrollment_read_api_returns_grade_and_academic_year(self):
        enrollment = Enrollment.objects.create(
            student=self.student,
            section=self.section,
            academic_year=self.academic_year,
        )

        response = self.client.get(
            reverse("academic_office:enrollment-detail", args=[enrollment.pk])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["grade"], self.grade.pk)
        self.assertEqual(response.data["academic_year"], self.academic_year.pk)

    def test_student_can_only_read_their_own_enrollments(self):
        own_enrollment = Enrollment.objects.create(
            student=self.student,
            section=self.section,
            academic_year=self.academic_year,
        )
        other_student = Student.objects.create_user(
            username="student2",
            password="Safe-student-password-456!",
            first_name="Katherine",
            last_name="Johnson",
            identification_code="STU-002",
            date_of_birth="2006-08-26",
        )
        other_enrollment = Enrollment.objects.create(
            student=other_student,
            section=self.section,
            academic_year=AcademicYear.objects.create(
                name="2027-2028",
                start_date=date(2027, 9, 1),
                end_date=date(2028, 7, 15),
            ),
        )
        self.client.force_authenticate(user=self.student)

        list_response = self.client.get(
            reverse("academic_office:enrollment-list")
        )
        other_response = self.client.get(
            reverse(
                "academic_office:enrollment-detail",
                args=[other_enrollment.pk],
            )
        )
        update_response = self.client.patch(
            reverse(
                "academic_office:enrollment-detail",
                args=[own_enrollment.pk],
            ),
            {"status": Enrollment.Status.WITHDRAWN},
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in list_response.data],
            [own_enrollment.pk],
        )
        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_teacher_assignment_model_validation_matches_grade(self):
        assignment = TeachingAssignment(
            teacher=self.teacher,
            subject=self.other_subject,
            section=self.section,
            academic_year=self.academic_year,
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_teacher_can_view_own_profile_and_teaching_assignments(self):
        assignment = TeachingAssignment.objects.create(
            teacher=self.teacher,
            subject=self.subject,
            section=self.section,
            academic_year=self.academic_year,
        )
        other_teacher = Teacher.objects.create_user(
            username="teacher2",
            password="Safe-teacher-password-456!",
            first_name="Mary",
            last_name="Jackson",
            identification_code="TCH-002",
            date_of_birth="1921-04-09",
            specialty="Mathematics",
        )
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(
            reverse("academic_office:teacher-profile"),
            {"teacher_id": other_teacher.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.teacher.pk)
        self.assertEqual(len(response.data["teaching_assignments"]), 1)
        self.assertEqual(
            response.data["teaching_assignments"][0]["id"],
            assignment.pk,
        )
        self.assertNotIn("email", response.data)

    def test_admin_can_view_a_teacher_profile_by_id(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(
            reverse("academic_office:teacher-profile"),
            {"teacher_id": self.teacher.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.teacher.pk)

    def test_anonymous_users_cannot_read_academic_data(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(reverse("academic_office:grade-list"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_csv_import_keeps_valid_rows_and_reports_invalid_row_number(self):
        csv_content = (
            "record_type,level,name\n"
            "grade,3,Third Grade\n"
            "grade,invalid,Bad Grade\n"
            "grade,4,Fourth Grade\n"
        )
        upload = SimpleUploadedFile(
            "grades.csv",
            csv_content.encode("utf-8"),
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("academic_office:data-import"),
            {"file": upload},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 2)
        self.assertEqual(response.data["updated"], 0)
        self.assertEqual(response.data["failed"], 1)
        self.assertEqual(response.data["errors"][0]["row"], 3)
        self.assertEqual(Grade.objects.filter(level__in=(3, 4)).count(), 2)

    def test_csv_import_updates_existing_records(self):
        csv_content = (
            "record_type,level,name\n"
            "grade,3,Third Grade\n"
        )
        upload = SimpleUploadedFile(
            "grades.csv",
            csv_content.encode("utf-8"),
            content_type="text/csv",
        )

        first_response = self.client.post(
            reverse("academic_office:data-import"),
            {"file": upload},
            format="multipart",
        )
        update_upload = SimpleUploadedFile(
            "grades.csv",
            b"record_type,level,name\ngrade,3,Updated Grade\n",
            content_type="text/csv",
        )
        update_response = self.client.post(
            reverse("academic_office:data-import"),
            {"file": update_upload},
            format="multipart",
        )

        self.assertEqual(first_response.data["created"], 1)
        self.assertEqual(update_response.data["updated"], 1)
        self.assertEqual(Grade.objects.get(level=3).name, "Updated Grade")

    def test_xlsx_import_processes_related_records_in_dependency_order(self):
        workbook = Workbook()
        workbook.remove(workbook.active)
        sheets = {
            "teaching_assignments": (
                ("teacher_code", "subject_code", "academic_year", "grade_level", "section"),
                ("TCH-900", "MATH-900", "2025-2026", 9, "A"),
            ),
            "enrollments": (
                ("student_code", "academic_year", "grade_level", "section"),
                ("STU-900", "2025-2026", 9, "A"),
            ),
            "students": (
                (
                    "identification_code",
                    "username",
                    "first_name",
                    "last_name",
                    "date_of_birth",
                    "status",
                ),
                ("STU-900", "student900", "Ada", "Lovelace", date(2008, 12, 10), "active"),
            ),
            "teachers": (
                (
                    "identification_code",
                    "username",
                    "first_name",
                    "last_name",
                    "date_of_birth",
                    "specialty",
                    "is_active",
                ),
                ("TCH-900", "teacher900", "Grace", "Hopper", date(1980, 12, 9), "Math", True),
            ),
            "academic_periods": (
                ("academic_year", "number", "start_date", "end_date"),
                ("2025-2026", 1, date(2025, 9, 1), date(2025, 12, 15)),
            ),
            "subjects": (
                ("grade_level", "code", "name"),
                (9, "MATH-900", "Mathematics"),
            ),
            "sections": (
                ("grade_level", "name"),
                (9, "A"),
            ),
            "grades": (
                ("level", "name"),
                (9, "Ninth Grade"),
            ),
            "academic_years": (
                ("name", "start_date", "end_date"),
                ("2025-2026", date(2025, 9, 1), date(2026, 7, 15)),
            ),
        }
        for sheet_name, (headers, row) in sheets.items():
            worksheet = workbook.create_sheet(sheet_name)
            worksheet.append(headers)
            worksheet.append(row)

        file_buffer = BytesIO()
        workbook.save(file_buffer)
        upload = SimpleUploadedFile(
            "school.xlsx",
            file_buffer.getvalue(),
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

        response = self.client.post(
            reverse("academic_office:data-import"),
            {"file": upload},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["created"], 9)
        self.assertEqual(response.data["failed"], 0)
        self.assertEqual(Enrollment.objects.count(), 1)
        self.assertEqual(TeachingAssignment.objects.count(), 1)
        self.assertFalse(Student.objects.get(username="student900").has_usable_password())
        self.assertFalse(Teacher.objects.get(username="teacher900").has_usable_password())

    def test_only_administrators_can_import_data(self):
        self.client.force_authenticate(user=self.student)
        upload = SimpleUploadedFile(
            "grades.csv",
            b"record_type,level,name\ngrade,3,Third Grade\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("academic_office:data-import"),
            {"file": upload},
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
