from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Student, Teacher, User


class UserAuthenticationTests(APITestCase):
    password = "Safe-password-123!"

    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="admin",
            password="Safe-admin-password-123!",
        )
        self.client.force_login(self.admin)

    def test_admin_lists_student_and_teacher_models_separately(self):
        response = self.client.get(reverse("admin:index"))

        self.assertContains(response, "Students")
        self.assertContains(response, "Teachers")

    def test_registration_endpoint_is_removed(self):
        response = self.client.post("/api/auth/register/", {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_creates_student_with_hashed_password_and_no_email(self):
        response = self.client.post(
            reverse("admin:users_student_add"),
            {
                "username": "student1",
                "password1": self.password,
                "password2": self.password,
                "first_name": "Ada",
                "last_name": "Lovelace",
                "identification_code": "STU-001",
                "date_of_birth": "2005-12-10",
                "status": Student.Status.ACTIVE,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        student = Student.objects.get(username="student1")
        self.assertEqual(student.role, User.Role.STUDENT)
        self.assertTrue(student.check_password(self.password))
        self.assertEqual(student.email, "")

    def test_admin_creates_teacher_with_hashed_password(self):
        response = self.client.post(
            reverse("admin:users_teacher_add"),
            {
                "username": "teacher1",
                "password1": self.password,
                "password2": self.password,
                "first_name": "Grace",
                "last_name": "Hopper",
                "identification_code": "TCH-001",
                "date_of_birth": "1980-12-09",
                "specialty": "Computer science",
                "is_active": "on",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)
        teacher = Teacher.objects.get(username="teacher1")
        self.assertEqual(teacher.role, User.Role.TEACHER)
        self.assertTrue(teacher.is_active)
        self.assertTrue(teacher.check_password(self.password))

    def test_login_and_refresh_use_username_and_password_without_email(self):
        student = Student.objects.create_user(
            username="student1",
            password=self.password,
            first_name="Ada",
            last_name="Lovelace",
            identification_code="STU-001",
            date_of_birth="2005-12-10",
        )

        login_response = self.client.post(
            reverse("users:login"),
            {"username": student.username, "password": self.password},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_response.data)
        self.assertIn("refresh", login_response.data)

        refresh_response = self.client.post(
            reverse("users:token_refresh"),
            {"refresh": login_response.data["refresh"]},
            format="json",
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_response.data)


class DirectoryEndpointTests(APITestCase):
    def setUp(self):
        self.student = Student.objects.create_user(
            username="student1",
            password="Safe-student-password-123!",
            email="student@example.com",
            first_name="Ada",
            last_name="Lovelace",
            identification_code="STU-001",
            date_of_birth="2005-12-10",
        )
        self.teacher = Teacher.objects.create_user(
            username="teacher1",
            password="Safe-teacher-password-123!",
            email="teacher@example.com",
            first_name="Grace",
            last_name="Hopper",
            identification_code="TCH-001",
            date_of_birth="1980-12-09",
            specialty="Computer science",
        )
        self.admin = User.objects.create_superuser(
            username="directory-admin",
            password="Safe-admin-password-123!",
        )

    def test_teacher_can_list_students_without_private_account_fields(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(reverse("users:student-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["identification_code"], "STU-001")
        self.assertNotIn("email", response.data[0])
        self.assertNotIn("username", response.data[0])

    def test_student_cannot_list_students(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(reverse("users:student-list"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_student_can_list_teachers_without_private_account_fields(self):
        self.client.force_authenticate(user=self.student)

        response = self.client.get(reverse("users:teacher-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["specialty"], "Computer science")
        self.assertNotIn("email", response.data[0])
        self.assertNotIn("username", response.data[0])

    def test_teacher_cannot_list_teachers(self):
        self.client.force_authenticate(user=self.teacher)

        response = self.client.get(reverse("users:teacher-list"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_list_students_and_teachers(self):
        self.client.force_authenticate(user=self.admin)

        student_response = self.client.get(reverse("users:student-list"))
        teacher_response = self.client.get(reverse("users:teacher-list"))

        self.assertEqual(student_response.status_code, status.HTTP_200_OK)
        self.assertEqual(teacher_response.status_code, status.HTTP_200_OK)

    def test_anonymous_user_cannot_list_students_or_teachers(self):
        student_response = self.client.get(reverse("users:student-list"))
        teacher_response = self.client.get(reverse("users:teacher-list"))

        self.assertEqual(student_response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(teacher_response.status_code, status.HTTP_401_UNAUTHORIZED)
