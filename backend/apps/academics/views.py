import csv
import io
from datetime import date, datetime
from decimal import Decimal
import openpyxl
from django.db import transaction
from django.db.models import Avg, Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import (
    ACCOUNTANT,
    ADMIN,
    PARENT,
    PRINCIPAL,
    STUDENT,
    SUPER_ADMIN,
    TEACHER,
    TenantModelViewSet,
    record_audit,
    validate_upload_file,
)

from .models import (
    AcademicTarget,
    AcademicYear,
    ClassLevel,
    ClassSubject,
    Examination,
    ExamSubject,
    Homework,
    HomeworkSubmission,
    ImportJob,
    Mark,
    ParentStudentLink,
    Section,
    Student,
    StudentClassHistory,
    Subject,
    SyllabusItem,
    TimetableEntry,
)
from .serializers import (
    AcademicTargetSerializer,
    AcademicYearSerializer,
    ClassLevelSerializer,
    ClassSubjectSerializer,
    ExaminationSerializer,
    ExamSubjectSerializer,
    HomeworkSerializer,
    HomeworkSubmissionSerializer,
    ImportJobSerializer,
    MarkSerializer,
    SectionSerializer,
    StudentClassHistorySerializer,
    StudentSerializer,
    SubjectSerializer,
    SyllabusItemSerializer,
    TimetableEntrySerializer,
)


def get_teacher_section_ids(user):
    tp = getattr(user, "teacher_profile", None)
    if not tp:
        return set()
    s1 = set(tp.class_subjects.values_list("section_id", flat=True))
    s2 = set(tp.homeroom_sections.values_list("id", flat=True))
    return s1 | s2


def get_parent_student_ids(user):
    pp = getattr(user, "parent_profile", None)
    if not pp:
        return set()
    return set(pp.student_links.values_list("student_id", flat=True))


def get_accessible_student_ids(user):
    if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
        return None  # all within school
    if user.role == TEACHER:
        sec_ids = get_teacher_section_ids(user)
        return set(Student.objects.filter(school=user.school, section_id__in=sec_ids).values_list("id", flat=True))
    if user.role == PARENT:
        return get_parent_student_ids(user)
    if user.role == STUDENT:
        st = getattr(user, "student_record", None)
        return {st.id} if st else set()
    return set()


def get_accessible_section_ids(user):
    if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT):
        return None
    if user.role == TEACHER:
        return get_teacher_section_ids(user)
    if user.role == PARENT:
        sids = get_parent_student_ids(user)
        return set(Student.objects.filter(id__in=sids).values_list("section_id", flat=True))
    if user.role == STUDENT:
        st = getattr(user, "student_record", None)
        return {st.section_id} if st else set()
    return set()


class AcademicYearViewSet(TenantModelViewSet):
    queryset = AcademicYear.objects.all()
    serializer_class = AcademicYearSerializer


class ClassLevelViewSet(TenantModelViewSet):
    queryset = ClassLevel.objects.prefetch_related("sections").all()
    serializer_class = ClassLevelSerializer
    search_fields = ["name"]

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can manage classes.")
        return super().perform_create(serializer)


class SectionViewSet(TenantModelViewSet):
    queryset = Section.objects.select_related("class_level", "class_teacher__user").all()
    serializer_class = SectionSerializer
    filterset_fields = ["class_level", "class_teacher"]
    search_fields = ["name", "class_level__name", "room_number"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(id__in=sec_ids)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can manage sections.")
        return super().perform_create(serializer)


class SubjectViewSet(TenantModelViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer
    search_fields = ["name", "code", "department"]
    filterset_fields = ["is_elective", "department"]


class ClassSubjectViewSet(TenantModelViewSet):
    queryset = ClassSubject.objects.select_related("section__class_level", "subject", "teacher__user").all()
    serializer_class = ClassSubjectSerializer
    filterset_fields = ["section", "subject", "teacher"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs


class StudentViewSet(TenantModelViewSet):
    queryset = Student.objects.select_related("section__class_level").all()
    serializer_class = StudentSerializer
    search_fields = ["student_code", "full_name", "parent_name", "parent_email", "parent_phone", "contact_email"]
    filterset_fields = ["section", "section__class_level", "status", "gender"]
    ordering_fields = ["full_name", "student_code", "roll_number", "admission_date", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = get_accessible_student_ids(self.request.user)
        if allowed is not None:
            return qs.filter(id__in=allowed)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can create student records.")
        student = super().perform_create(serializer)
        StudentClassHistory.objects.create(
            school=student.school,
            student=student,
            from_section=None,
            to_section=student.section,
            effective_date=student.admission_date or date.today(),
            reason="Initial Admission",
            changed_by=self.request.user,
        )
        return student

    def perform_update(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can edit student records.")
        return super().perform_update(serializer)

    def perform_destroy(self, instance):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can delete student records.")
        return super().perform_destroy(instance)

    @action(detail=True, methods=["post"], url_path="transfer")
    def transfer(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can transfer students.")
        student = self.get_object()
        to_section_id = request.data.get("to_section")
        reason = request.data.get("reason", "Section transfer")
        effective_date = request.data.get("effective_date") or str(date.today())
        new_section = Section.objects.filter(id=to_section_id, school=student.school).first()
        if not new_section:
            return Response({"detail": "Target section not found in this school."}, status=400)
        old_section = student.section
        if old_section.id == new_section.id:
            return Response({"detail": "Student is already in that section."}, status=400)
        with transaction.atomic():
            student.section = new_section
            student.save(update_fields=["section", "updated_at"])
            hist = StudentClassHistory.objects.create(
                school=student.school,
                student=student,
                from_section=old_section,
                to_section=new_section,
                effective_date=effective_date,
                reason=reason,
                changed_by=request.user,
            )
            record_audit(
                request,
                "TRANSFER",
                "Student",
                student.pk,
                f"Transferred {student.full_name} from {old_section} to {new_section}",
                school=student.school,
            )
        return Response({"student": StudentSerializer(student).data, "history": StudentClassHistorySerializer(hist).data})

    @action(detail=True, methods=["get"], url_path="history")
    def history(self, request, pk=None):
        student = self.get_object()
        qs = student.class_history.select_related("from_section__class_level", "to_section__class_level", "changed_by")
        return Response(StudentClassHistorySerializer(qs, many=True).data)

    @action(detail=False, methods=["get"], url_path="export")
    def export_students(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, ACCOUNTANT, TEACHER):
            raise PermissionDenied("Not permitted to export student lists.")
        fmt = request.query_params.get("export_format", "xlsx").lower()
        qs = self.filter_queryset(self.get_queryset())
        headers = [
            "Student ID", "Full Name", "Class", "Section", "Roll No",
            "Gender", "DOB", "Parent Name", "Parent Phone", "Parent Email",
            "Admission Date", "Emergency Contact", "Status",
        ]
        rows = [
            [
                s.student_code, s.full_name, s.section.class_level.name, s.section.name,
                s.roll_number or "", s.gender, str(s.date_of_birth or ""), s.parent_name,
                s.parent_phone, s.parent_email, str(s.admission_date or ""),
                s.emergency_contact, s.status,
            ]
            for s in qs
        ]
        record_audit(request, "EXPORT", "Student", "", f"Exported {len(rows)} students as {fmt}")
        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(headers)
            writer.writerows(rows)
            resp = HttpResponse(buf.getvalue(), content_type="text/csv")
            resp["Content-Disposition"] = 'attachment; filename="students_export.csv"'
            return resp
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Students"
        ws.append(headers)
        for r in rows:
            ws.append(r)
        out = io.BytesIO()
        wb.save(out)
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="students_export.xlsx"'
        return resp


class TimetableViewSet(TenantModelViewSet):
    queryset = TimetableEntry.objects.select_related("section__class_level", "subject", "teacher__user").all()
    serializer_class = TimetableEntrySerializer
    filterset_fields = ["section", "teacher", "day_of_week"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs


class HomeworkViewSet(TenantModelViewSet):
    queryset = Homework.objects.select_related("section__class_level", "subject", "teacher__user").all()
    serializer_class = HomeworkSerializer
    filterset_fields = ["section", "subject", "kind", "teacher"]
    search_fields = ["title", "description"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only teachers or management can assign homework.")
        teacher = getattr(self.request.user, "teacher_profile", None)
        return serializer.save(school=self.get_school(), teacher=teacher)


class HomeworkSubmissionViewSet(TenantModelViewSet):
    queryset = HomeworkSubmission.objects.select_related("homework", "student").all()
    serializer_class = HomeworkSubmissionSerializer
    filterset_fields = ["homework", "student"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = get_accessible_student_ids(self.request.user)
        if allowed is not None:
            return qs.filter(student_id__in=allowed)
        return qs


class ExaminationViewSet(TenantModelViewSet):
    queryset = Examination.objects.all()
    serializer_class = ExaminationSerializer
    filterset_fields = ["term", "is_published"]
    search_fields = ["name", "term"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role in (STUDENT, PARENT):
            return qs.filter(is_published=True)
        return qs


class ExamSubjectViewSet(TenantModelViewSet):
    queryset = ExamSubject.objects.select_related("examination", "section__class_level", "subject").all()
    serializer_class = ExamSubjectSerializer
    filterset_fields = ["examination", "section", "subject"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs


class MarkViewSet(TenantModelViewSet):
    queryset = Mark.objects.select_related(
        "exam_subject__examination", "exam_subject__subject", "exam_subject__section__class_level", "student"
    ).all()
    serializer_class = MarkSerializer
    filterset_fields = ["exam_subject", "student", "exam_subject__examination", "exam_subject__section"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = get_accessible_student_ids(self.request.user)
        if allowed is not None:
            qs = qs.filter(student_id__in=allowed)
        if self.request.user.role in (STUDENT, PARENT):
            qs = qs.filter(exam_subject__examination__is_published=True)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only teachers or management can enter marks.")
        return serializer.save(school=self.get_school(), entered_by=self.request.user)

    @action(detail=False, methods=["post"], url_path="bulk-upload")
    def bulk_upload(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not authorized to upload marks.")
        exam_subject_id = request.data.get("exam_subject")
        entries = request.data.get("entries", [])
        es = ExamSubject.objects.filter(id=exam_subject_id, school=request.user.school).first()
        if not es:
            return Response({"detail": "Exam subject not found."}, status=404)
        if request.user.role == TEACHER and es.section_id not in get_teacher_section_ids(request.user):
            raise PermissionDenied("Teachers can only enter marks for assigned classes.")
        saved = 0
        with transaction.atomic():
            for row in entries:
                student = Student.objects.filter(id=row.get("student"), school=es.school, section=es.section).first()
                if not student:
                    continue
                val = Decimal(str(row.get("marks_obtained", 0)))
                if val < 0 or val > es.max_marks:
                    return Response(
                        {"detail": f"Marks for {student.full_name} must be between 0 and {es.max_marks}."}, status=400
                    )
                Mark.objects.update_or_create(
                    school=es.school,
                    exam_subject=es,
                    student=student,
                    defaults={
                        "marks_obtained": val,
                        "is_absent": bool(row.get("is_absent", False)),
                        "remarks": str(row.get("remarks", ""))[:160],
                        "entered_by": request.user,
                    },
                )
                saved += 1
        record_audit(request, "BULK_MARKS", "Mark", es.pk, f"Uploaded {saved} marks for {es.subject.name}")
        return Response({"saved_count": saved})

    @action(detail=False, methods=["get"], url_path="report-card")
    def report_card(self, request):
        student_id = request.query_params.get("student")
        exam_id = request.query_params.get("examination")
        if not student_id:
            if request.user.role == STUDENT and hasattr(request.user, "student_record"):
                student_id = str(request.user.student_record.id)
            else:
                return Response({"detail": "student query param required"}, status=400)
        allowed = get_accessible_student_ids(request.user)
        student = Student.objects.select_related("section__class_level").filter(id=student_id, school=request.user.school).first()
        if not student:
            return Response({"detail": "Student not found."}, status=404)
        if allowed is not None and student.id not in allowed:
            raise PermissionDenied("You cannot view another student's report card.")
        qs = Mark.objects.select_related("exam_subject__examination", "exam_subject__subject").filter(student=student)
        if exam_id:
            qs = qs.filter(exam_subject__examination_id=exam_id)
        if request.user.role in (STUDENT, PARENT):
            qs = qs.filter(exam_subject__examination__is_published=True)
        items = MarkSerializer(qs, many=True).data
        total_obt = sum(float(m.marks_obtained) for m in qs if not m.is_absent)
        total_max = sum(float(m.exam_subject.max_marks) for m in qs)
        pct = round(total_obt / total_max * 100, 1) if total_max else 0
        return Response(
            {
                "student": {"id": str(student.id), "full_name": student.full_name, "student_code": student.student_code, "section": str(student.section)},
                "total_obtained": total_obt,
                "total_max": total_max,
                "overall_percentage": pct,
                "subjects": items,
            }
        )


class SyllabusItemViewSet(TenantModelViewSet):
    queryset = SyllabusItem.objects.select_related("section__class_level", "subject").all()
    serializer_class = SyllabusItemSerializer
    filterset_fields = ["section", "subject", "status"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs


class AcademicTargetViewSet(TenantModelViewSet):
    queryset = AcademicTarget.objects.select_related("section__class_level", "subject").all()
    serializer_class = AcademicTargetSerializer
    filterset_fields = ["section", "horizon"]

    def get_queryset(self):
        qs = super().get_queryset()
        sec_ids = get_accessible_section_ids(self.request.user)
        if sec_ids is not None:
            return qs.filter(section_id__in=sec_ids)
        return qs

    def perform_create(self, serializer):
        return serializer.save(school=self.get_school(), created_by=self.request.user)


def _read_tabular_file(file_obj):
    name = file_obj.name.lower()
    file_obj.seek(0)
    if name.endswith(".csv"):
        content = file_obj.read().decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(content))
        headers = list(reader.fieldnames or [])
        rows = [dict(r) for r in reader]
        return headers, rows
    wb = openpyxl.load_workbook(file_obj, data_only=True)
    ws = wb.active
    raw = list(ws.iter_rows(values_only=True))
    if not raw:
        return [], []
    headers = [str(h or "").strip() for h in raw[0]]
    rows = []
    for r in raw[1:]:
        if all(c is None or str(c).strip() == "" for c in r):
            continue
        rows.append({headers[i]: ("" if i >= len(r) or r[i] is None else str(r[i]).strip()) for i in range(len(headers))})
    return headers, rows


class ImportJobViewSet(TenantModelViewSet):
    """
    Multi-step Excel/CSV Import Wizard:
    1. POST /import-jobs/ -> Upload & preserve original file, extract headers.
    2. POST /import-jobs/{id}/preview/ -> Column mapping, validation, duplicate detection.
    3. POST /import-jobs/{id}/commit/ -> Execute import (requires explicit overwrite_existing flag to update).
    4. GET /import-jobs/{id}/error-report/ -> Download CSV error report.
    """

    queryset = ImportJob.objects.select_related("uploaded_by").all()
    serializer_class = ImportJobSerializer

    def get_queryset(self):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return ImportJob.objects.none()
        return super().get_queryset()

    def create(self, request, *args, **kwargs):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only management can import data.")
        f = request.FILES.get("file")
        if not f:
            return Response({"detail": "Please attach a CSV or Excel (.xlsx) file."}, status=400)
        validate_upload_file(f)
        if not f.name.lower().endswith((".csv", ".xlsx")):
            return Response({"detail": "Only .csv and .xlsx files are supported for import."}, status=400)
        headers, rows = _read_tabular_file(f)
        f.seek(0)
        job = ImportJob.objects.create(
            school=self.get_school(),
            entity_type=request.data.get("entity_type", "STUDENTS"),
            original_filename=f.name,
            uploaded_file=f,
            headers=headers,
            total_rows=len(rows),
            status=ImportJob.Status.UPLOADED,
            uploaded_by=request.user,
        )
        record_audit(request, "IMPORT_UPLOAD", "ImportJob", job.pk, f"Uploaded {f.name} ({len(rows)} rows)")
        return Response(self.get_serializer(job).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="preview")
    def preview(self, request, pk=None):
        job = self.get_object()
        mapping = request.data.get("column_mapping") or job.column_mapping
        job.column_mapping = mapping
        with job.uploaded_file.open("rb") as f:
            _, rows = _read_tabular_file(f)

        existing_codes = set(
            Student.objects.filter(school=job.school).values_list("student_code", flat=True)
        )
        errors = []
        duplicates = []
        valid_preview = []
        seen_in_file = set()

        for idx, row in enumerate(rows, start=2):
            code = str(row.get(mapping.get("student_code", "student_code"), "")).strip()
            name = str(row.get(mapping.get("full_name", "full_name"), "")).strip()
            cls_name = str(row.get(mapping.get("class_name", "class_name"), "")).strip()
            sec_name = str(row.get(mapping.get("section_name", "section_name"), "A")).strip() or "A"

            row_errs = []
            if not code:
                row_errs.append("Missing student_code")
            if not name:
                row_errs.append("Missing full_name")
            if not cls_name:
                row_errs.append("Missing class_name")
            if code and code in seen_in_file:
                row_errs.append(f"Duplicate student_code '{code}' inside uploaded file")
            seen_in_file.add(code)

            if row_errs:
                errors.append({"row": idx, "student_code": code, "full_name": name, "errors": row_errs})
            else:
                is_dup = code in existing_codes
                if is_dup:
                    duplicates.append({"row": idx, "student_code": code, "full_name": name})
                if len(valid_preview) < 15:
                    valid_preview.append({
                        "row": idx, "student_code": code, "full_name": name,
                        "class_name": cls_name, "section_name": sec_name, "is_duplicate": is_dup,
                    })

        job.error_rows = errors
        job.error_count = len(errors)
        job.total_rows = len(rows)
        job.preview_summary = {
            "total_rows": len(rows),
            "valid_new": len(rows) - len(errors) - len(duplicates),
            "duplicates_found": len(duplicates),
            "error_count": len(errors),
            "sample_rows": valid_preview,
        }
        job.status = ImportJob.Status.PREVIEWED
        job.save()
        return Response(self.get_serializer(job).data)

    @action(detail=True, methods=["post"], url_path="commit")
    def commit(self, request, pk=None):
        job = self.get_object()
        overwrite = bool(request.data.get("overwrite_existing", False))
        mapping = request.data.get("column_mapping") or job.column_mapping
        if not mapping:
            return Response({"detail": "Column mapping is required before commit."}, status=400)

        with job.uploaded_file.open("rb") as f:
            _, rows = _read_tabular_file(f)

        created, updated, skipped = 0, 0, 0
        errors = []

        with transaction.atomic():
            for idx, row in enumerate(rows, start=2):
                code = str(row.get(mapping.get("student_code", "student_code"), "")).strip()
                name = str(row.get(mapping.get("full_name", "full_name"), "")).strip()
                cls_name = str(row.get(mapping.get("class_name", "class_name"), "")).strip()
                sec_name = str(row.get(mapping.get("section_name", "section_name"), "A")).strip() or "A"
                row_errs = []
                if not code:
                    row_errs.append("Missing student_code")
                if not name:
                    row_errs.append("Missing full_name")
                if not cls_name:
                    row_errs.append("Missing class_name")
                if row_errs:
                    errors.append({"row": idx, "student_code": code, "full_name": name, "errors": row_errs})
                    continue

                class_obj, _ = ClassLevel.objects.get_or_create(school=job.school, name=cls_name)
                section_obj, _ = Section.objects.get_or_create(
                    school=job.school, class_level=class_obj, name=sec_name
                )
                roll_raw = str(row.get(mapping.get("roll_number", ""), "")).strip()
                roll_no = int(roll_raw) if roll_raw.isdigit() else None
                defaults = {
                    "full_name": name,
                    "section": section_obj,
                    "roll_number": roll_no,
                    "parent_name": str(row.get(mapping.get("parent_name", ""), "")).strip(),
                    "parent_phone": str(row.get(mapping.get("parent_phone", ""), "")).strip(),
                    "parent_email": str(row.get(mapping.get("parent_email", ""), "")).strip(),
                    "emergency_contact": str(row.get(mapping.get("emergency_contact", ""), "")).strip(),
                    "gender": str(row.get(mapping.get("gender", ""), "OTHER")).strip().upper()
                    if str(row.get(mapping.get("gender", ""), "")).strip().upper() in ("MALE", "FEMALE", "OTHER")
                    else "OTHER",
                }
                existing = Student.objects.filter(school=job.school, student_code=code).first()
                if existing:
                    if not overwrite:
                        skipped += 1
                        continue
                    for k, v in defaults.items():
                        setattr(existing, k, v)
                    existing.save()
                    updated += 1
                else:
                    Student.objects.create(school=job.school, student_code=code, **defaults)
                    created += 1

        job.overwrite_existing = overwrite
        job.created_count = created
        job.updated_count = updated
        job.skipped_count = skipped
        job.error_rows = errors
        job.error_count = len(errors)
        job.status = ImportJob.Status.COMPLETED
        job.save()
        record_audit(
            request, "IMPORT_COMMIT", "ImportJob", job.pk,
            f"Committed {job.original_filename}: +{created} created, {updated} updated, {skipped} skipped",
        )
        return Response(self.get_serializer(job).data)

    @action(detail=True, methods=["get"], url_path="error-report")
    def error_report(self, request, pk=None):
        job = self.get_object()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Row", "Student Code", "Full Name", "Errors"])
        for e in job.error_rows:
            writer.writerow([e.get("row"), e.get("student_code", ""), e.get("full_name", ""), "; ".join(e.get("errors", []))])
        resp = HttpResponse(buf.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="import-errors-{job.id}.csv"'
        return resp
