from django.urls import path

from .views import (
    LoginView,
    RefreshTokenView,
    StudentListView,
    TeacherListView,
)

app_name = "users"

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/token/refresh/", RefreshTokenView.as_view(), name="token_refresh"),
    path("users/students/", StudentListView.as_view(), name="student-list"),
    path("users/teachers/", TeacherListView.as_view(), name="teacher-list"),
]
