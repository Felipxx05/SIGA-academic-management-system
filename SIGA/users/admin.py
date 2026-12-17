from django.contrib import admin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Student, Teacher


class StudentCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Student
        fields = (
            "username",
            "first_name",
            "last_name",
            "identification_code",
            "date_of_birth",
            "status",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True


class StudentChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Student
        fields = "__all__"


class TeacherCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Teacher
        fields = (
            "username",
            "first_name",
            "last_name",
            "identification_code",
            "date_of_birth",
            "specialty",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True
        self.fields["last_name"].required = True


class TeacherChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Teacher
        fields = "__all__"


class AcademicUserAdmin(admin.ModelAdmin):
    def get_form(self, request, obj=None, **kwargs):
        kwargs["form"] = self.add_form if obj is None else self.form
        return super().get_form(request, obj, **kwargs)

    def get_fieldsets(self, request, obj=None):
        return self.add_fieldsets if obj is None else self.fieldsets


@admin.register(Student)
class StudentAdmin(AcademicUserAdmin):
    form = StudentChangeForm
    add_form = StudentCreationForm
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        (
            "Información académica",
            {"fields": ("identification_code", "date_of_birth", "status")},
        ),
        ("Acceso", {"fields": ("is_active",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "identification_code",
                    "date_of_birth",
                    "status",
                ),
            },
        ),
    )
    list_display = ("identification_code", "first_name", "last_name", "status")
    list_filter = ("status",)
    search_fields = ("identification_code", "username", "first_name", "last_name")


@admin.register(Teacher)
class TeacherAdmin(AcademicUserAdmin):
    form = TeacherChangeForm
    add_form = TeacherCreationForm
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name")}),
        (
            "Información profesional",
            {"fields": ("identification_code", "date_of_birth", "specialty")},
        ),
        ("Acceso", {"fields": ("is_active",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "username",
                    "password1",
                    "password2",
                    "first_name",
                    "last_name",
                    "identification_code",
                    "date_of_birth",
                    "specialty",
                    "is_active",
                ),
            },
        ),
    )
    list_display = (
        "identification_code",
        "first_name",
        "last_name",
        "specialty",
        "is_active",
    )
    list_filter = ("is_active", "specialty")
    search_fields = ("identification_code", "username", "first_name", "last_name")
