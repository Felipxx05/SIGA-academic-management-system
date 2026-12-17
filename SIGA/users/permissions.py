from rest_framework.permissions import BasePermission

from .models import User


class RoleListPermission(BasePermission):
    allowed_role = None

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                user.is_superuser
                or user.role in (User.Role.ADMIN, self.allowed_role)
            )
        )


class CanListStudents(RoleListPermission):
    allowed_role = User.Role.TEACHER


class CanListTeachers(RoleListPermission):
    allowed_role = User.Role.STUDENT
