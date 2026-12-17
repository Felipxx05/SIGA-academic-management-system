from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AcademicPeriodViewSet,
    AcademicYearViewSet,
    AcademicDataImportView,
    EnrollmentViewSet,
    GradeViewSet,
    SectionViewSet,
    SubjectViewSet,
    TeachingAssignmentViewSet,
    TeacherProfileView,
)

app_name = "academic_office"

router = DefaultRouter()
router.register("years", AcademicYearViewSet, basename="academic-year")
router.register("grades", GradeViewSet, basename="grade")
router.register("sections", SectionViewSet, basename="section")
router.register("subjects", SubjectViewSet, basename="subject")
router.register("periods", AcademicPeriodViewSet, basename="academic-period")
router.register("enrollments", EnrollmentViewSet, basename="enrollment")
router.register(
    "teaching-assignments",
    TeachingAssignmentViewSet,
    basename="teaching-assignment",
)

urlpatterns = router.urls
urlpatterns += [
    path("import/", AcademicDataImportView.as_view(), name="data-import"),
    path("teachers/me/", TeacherProfileView.as_view(), name="teacher-profile"),
]
