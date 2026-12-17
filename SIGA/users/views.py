from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.serializers import (
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import Student, Teacher
from .permissions import CanListStudents, CanListTeachers
from .serializers import StudentListSerializer, TeacherListSerializer


@extend_schema(tags=["Users"])
class StudentListView(generics.ListAPIView):
    queryset = Student.objects.order_by("last_name", "first_name", "id")
    serializer_class = StudentListSerializer
    permission_classes = [CanListStudents]


@extend_schema(tags=["Users"])
class TeacherListView(generics.ListAPIView):
    queryset = Teacher.objects.order_by("last_name", "first_name", "id")
    serializer_class = TeacherListSerializer
    permission_classes = [CanListTeachers]


@extend_schema(
    tags=["Authentication"],
    request=TokenObtainPairSerializer,
    responses=TokenObtainPairSerializer,
)
class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]


@extend_schema(
    tags=["Authentication"],
    request=TokenRefreshSerializer,
    responses=TokenRefreshSerializer,
)
class RefreshTokenView(TokenRefreshView):
    permission_classes = [AllowAny]
