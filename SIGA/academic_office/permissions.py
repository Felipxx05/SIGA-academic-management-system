from rest_framework.permissions import BasePermission

from users.models import User


class IsAcademicAdministrator(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or user.role == User.Role.ADMIN)
        )


class CanReadOwnEnrollmentOrAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.is_superuser or user.role in (
            User.Role.ADMIN,
            User.Role.STUDENT,
        )

    def has_object_permission(self, request, view, obj):
        user = request.user
        return bool(
            user.is_superuser
            or user.role == User.Role.ADMIN
            or (user.role == User.Role.STUDENT and obj.student_id == user.pk)
        )


class CanReadTeacherProfile(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                user.is_superuser
                or user.role in (User.Role.ADMIN, User.Role.TEACHER)
            )
        )
