from rest_framework import serializers

from .models import Student, Teacher


class StudentListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Student
        fields = (
            "id",
            "identification_code",
            "first_name",
            "last_name",
            "date_of_birth",
            "status",
        )


class TeacherListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Teacher
        fields = (
            "id",
            "identification_code",
            "first_name",
            "last_name",
            "specialty",
            "is_active",
        )
