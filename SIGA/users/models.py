from django.contrib.auth.models import AbstractUser
from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrador"
        STUDENT = "student", "Estudiante"
        TEACHER = "teacher", "Profesor"

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.STUDENT,
    )


class Student(User):
    class Meta:
        verbose_name = "Student"
        verbose_name_plural = "Students"

    class Status(models.TextChoices):
        ACTIVE = "active", "Activo"
        INACTIVE = "inactive", "Inactivo"
        WITHDRAWN = "withdrawn", "Retirado"

    identification_code = models.CharField(max_length=30, unique=True)
    date_of_birth = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    def save(self, *args, **kwargs):
        self.role = User.Role.STUDENT
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.identification_code})"


class Teacher(User):
    class Meta:
        verbose_name = "Teacher"
        verbose_name_plural = "Teachers"

    identification_code = models.CharField(max_length=30, unique=True)
    date_of_birth = models.DateField()
    specialty = models.CharField(max_length=100)

    def save(self, *args, **kwargs):
        self.role = User.Role.TEACHER
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.identification_code})"
