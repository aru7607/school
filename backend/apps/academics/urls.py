from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AcademicTargetViewSet,
    AcademicYearViewSet,
    ClassLevelViewSet,
    ClassSubjectViewSet,
    ExaminationViewSet,
    ExamSubjectViewSet,
    HomeworkSubmissionViewSet,
    HomeworkViewSet,
    ImportJobViewSet,
    MarkViewSet,
    SectionViewSet,
    StudentViewSet,
    SubjectViewSet,
    SyllabusItemViewSet,
    TimetableViewSet,
)

router = DefaultRouter()
router.register("years", AcademicYearViewSet, basename="academic-year")
router.register("classes", ClassLevelViewSet, basename="class-level")
router.register("sections", SectionViewSet, basename="section")
router.register("subjects", SubjectViewSet, basename="subject")
router.register("class-subjects", ClassSubjectViewSet, basename="class-subject")
router.register("students", StudentViewSet, basename="student")
router.register("timetable", TimetableViewSet, basename="timetable")
router.register("homework", HomeworkViewSet, basename="homework")
router.register("homework-submissions", HomeworkSubmissionViewSet, basename="hw-submission")
router.register("examinations", ExaminationViewSet, basename="examination")
router.register("exam-subjects", ExamSubjectViewSet, basename="exam-subject")
router.register("marks", MarkViewSet, basename="mark")
router.register("syllabus", SyllabusItemViewSet, basename="syllabus")
router.register("targets", AcademicTargetViewSet, basename="target")
router.register("import-jobs", ImportJobViewSet, basename="import-job")

urlpatterns = [path("", include(router.urls))]
