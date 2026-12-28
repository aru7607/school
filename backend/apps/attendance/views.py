import io
from datetime import date, datetime
import openpyxl
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.academics.models import Section, Student
from apps.academics.views import get_accessible_student_ids, get_teacher_section_ids
from apps.core.adapters import NotificationAdapter
from apps.core.permissions import (
    ADMIN,
    PRINCIPAL,
    SUPER_ADMIN,
    TEACHER,
    TenantModelViewSet,
    record_audit,
)

from .models import AttendanceCorrectionRequest, AttendanceRecord
from .serializers import AttendanceCorrectionRequestSerializer, AttendanceRecordSerializer


class AttendanceRecordViewSet(TenantModelViewSet):
    queryset = AttendanceRecord.objects.select_related(
        "student", "section__class_level", "marked_by", "updated_by"
    ).all()
    serializer_class = AttendanceRecordSerializer
    filterset_fields = ["section", "student", "date", "status"]
    search_fields = ["student__full_name", "student__student_code"]

    def get_queryset(self):
        qs = super().get_queryset()
        allowed = get_accessible_student_ids(self.request.user)
        if allowed is not None:
            qs = qs.filter(student_id__in=allowed)
        date_from = self.request.query_params.get("date_from")
        date_to = self.request.query_params.get("date_to")
        if date_from:
            qs = qs.filter(date__gte=date_from)
        if date_to:
            qs = qs.filter(date__lte=date_to)
        return qs

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only teachers or management can mark attendance.")
        section = serializer.validated_data["section"]
        if self.request.user.role == TEACHER and section.id not in get_teacher_section_ids(self.request.user):
            raise PermissionDenied("You can only mark attendance for your assigned classes.")
        return serializer.save(school=self.get_school(), marked_by=self.request.user, updated_by=self.request.user)

    @action(detail=False, methods=["post"], url_path="mark-bulk")
    def mark_bulk(self, request):
        """Mark attendance for an entire section on a given date; rejects duplicates unless overwrite=True."""
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not authorized to mark attendance.")

        section_id = request.data.get("section")
        att_date_str = request.data.get("date") or str(date.today())
        records = request.data.get("records", [])
        overwrite = bool(request.data.get("overwrite", False))
        send_absence_alerts = bool(request.data.get("send_absence_alerts", True))

        section = Section.objects.select_related("class_level").filter(id=section_id, school=request.user.school).first()
        if not section:
            return Response({"detail": "Section not found in your school."}, status=404)
        if request.user.role == TEACHER and section.id not in get_teacher_section_ids(request.user):
            raise PermissionDenied("You can only mark attendance for your assigned classes.")

        existing_qs = AttendanceRecord.objects.filter(school=section.school, section=section, date=att_date_str)
        if existing_qs.exists() and not overwrite:
            return Response(
                {
                    "detail": "Attendance already recorded for this class and date. Submit a correction request or confirm update.",
                    "existing_count": existing_qs.count(),
                },
                status=409,
            )

        created_count, updated_count, absent_students = 0, 0, []
        with transaction.atomic():
            for item in records:
                student = Student.objects.filter(id=item.get("student"), school=section.school, section=section).first()
                if not student:
                    continue
                st_val = item.get("status", "PRESENT")
                if st_val not in ("PRESENT", "ABSENT", "LATE"):
                    return Response({"detail": f"Invalid status '{st_val}'"}, status=400)
                remarks = str(item.get("remarks", ""))[:200]
                existing = AttendanceRecord.objects.filter(
                    school=section.school, student=student, section=section, date=att_date_str
                ).first()
                if existing:
                    if existing.status != st_val or existing.remarks != remarks:
                        existing.status = st_val
                        existing.remarks = remarks
                        existing.updated_by = request.user
                        existing.version += 1
                        existing.save()
                        updated_count += 1
                else:
                    AttendanceRecord.objects.create(
                        school=section.school,
                        student=student,
                        section=section,
                        date=att_date_str,
                        status=st_val,
                        remarks=remarks,
                        marked_by=request.user,
                        updated_by=request.user,
                    )
                    created_count += 1
                if st_val == "ABSENT":
                    absent_students.append(student)

        if send_absence_alerts and absent_students:
            from apps.comms.models import Notification
            for st in absent_students:
                if st.parent_email:
                    NotificationAdapter.send_email(
                        section.school,
                        st.parent_email,
                        f"Absence Alert: {st.full_name} ({att_date_str})",
                        f"{st.full_name} ({section}) was marked ABSENT on {att_date_str}.",
                    )
                if st.parent_phone:
                    NotificationAdapter.send_sms(
                        section.school,
                        st.parent_phone,
                        f"[SchoolOS] {st.full_name} marked ABSENT on {att_date_str}.",
                    )
                for link in st.parent_links.select_related("parent__user").all():
                    Notification.objects.create(
                        school=section.school,
                        recipient=link.parent.user,
                        title=f"Absence Alert: {st.full_name}",
                        message=f"{st.full_name} was marked absent in {section} on {att_date_str}.",
                        category="ATTENDANCE",
                    )

        record_audit(
            request, "MARK_ATTENDANCE", "AttendanceRecord", section.pk,
            f"Marked {section} on {att_date_str}: {created_count} new, {updated_count} updated, {len(absent_students)} absent",
        )
        return Response({
            "date": att_date_str,
            "section": str(section),
            "created_count": created_count,
            "updated_count": updated_count,
            "absent_count": len(absent_students),
            "notifications_mode": "MOCK_ADAPTER_AND_IN_APP",
        })

    @action(detail=False, methods=["post"], url_path="sync-offline")
    def sync_offline(self, request):
        """
        Sync offline attendance drafts with optimistic version conflict detection.
        Each item: {student, section, date, status, remarks, base_version}
        """
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not authorized to sync attendance.")
        drafts = request.data.get("drafts", [])
        synced, conflicts = [], []

        for item in drafts:
            section = Section.objects.filter(id=item.get("section"), school=request.user.school).first()
            student = Student.objects.filter(id=item.get("student"), school=request.user.school).first()
            if not section or not student:
                continue
            if request.user.role == TEACHER and section.id not in get_teacher_section_ids(request.user):
                continue
            att_date = item.get("date")
            base_version = int(item.get("base_version", 0))
            existing = AttendanceRecord.objects.filter(
                school=request.user.school, student=student, section=section, date=att_date
            ).first()
            if existing and base_version < existing.version and existing.status != item.get("status"):
                conflicts.append({
                    "student": str(student.id),
                    "student_name": student.full_name,
                    "date": att_date,
                    "client_status": item.get("status"),
                    "server_status": existing.status,
                    "server_version": existing.version,
                    "updated_by": existing.updated_by.get_full_name() if existing.updated_by else "",
                })
                continue
            if existing:
                existing.status = item.get("status", existing.status)
                existing.remarks = str(item.get("remarks", existing.remarks))[:200]
                existing.updated_by = request.user
                existing.version += 1
                existing.save()
                synced.append({"student": str(student.id), "date": att_date, "action": "updated", "version": existing.version})
            else:
                rec = AttendanceRecord.objects.create(
                    school=request.user.school,
                    student=student,
                    section=section,
                    date=att_date,
                    status=item.get("status", "PRESENT"),
                    remarks=str(item.get("remarks", ""))[:200],
                    marked_by=request.user,
                    updated_by=request.user,
                )
                synced.append({"student": str(student.id), "date": att_date, "action": "created", "version": rec.version})

        return Response({"synced_count": len(synced), "conflict_count": len(conflicts), "synced": synced, "conflicts": conflicts})

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        """Daily or monthly attendance summary aggregated directly from DB."""
        qs = self.get_queryset()
        agg = qs.aggregate(
            total=Count("id"),
            present=Count("id", filter=Q(status="PRESENT")),
            late=Count("id", filter=Q(status="LATE")),
            absent=Count("id", filter=Q(status="ABSENT")),
        )
        total = agg["total"] or 0
        pct = round(((agg["present"] + agg["late"]) / total) * 100, 1) if total else 0
        by_class = list(
            qs.values("section__id", "section__class_level__name", "section__name")
            .annotate(
                total=Count("id"),
                present=Count("id", filter=Q(status="PRESENT")),
                late=Count("id", filter=Q(status="LATE")),
                absent=Count("id", filter=Q(status="ABSENT")),
            )
            .order_by("section__class_level__name", "section__name")
        )
        for row in by_class:
            t = row["total"] or 1
            row["percentage"] = round(((row["present"] + row["late"]) / t) * 100, 1)
        by_date = list(
            qs.values("date")
            .annotate(
                total=Count("id"),
                present=Count("id", filter=Q(status__in=["PRESENT", "LATE"])),
                absent=Count("id", filter=Q(status="ABSENT")),
            )
            .order_by("date")
        )
        for row in by_date:
            t = row["total"] or 1
            row["percentage"] = round((row["present"] / t) * 100, 1)
        return Response({**agg, "percentage": pct, "by_class": by_class, "by_date": by_date})

    @action(detail=False, methods=["get"], url_path="export")
    def export_excel(self, request):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not permitted to export attendance.")
        qs = self.filter_queryset(self.get_queryset())[:5000]
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Attendance"
        ws.append(["Date", "Class", "Student Code", "Student Name", "Status", "Remarks", "Marked By", "Updated At"])
        for r in qs:
            ws.append([
                str(r.date), str(r.section), r.student.student_code, r.student.full_name,
                r.status, r.remarks, r.marked_by.get_full_name() if r.marked_by else "",
                r.updated_at.strftime("%Y-%m-%d %H:%M"),
            ])
        out = io.BytesIO()
        wb.save(out)
        record_audit(request, "EXPORT", "AttendanceRecord", "", f"Exported {qs.count()} attendance records")
        resp = HttpResponse(
            out.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="attendance_report.xlsx"'
        return resp


class AttendanceCorrectionViewSet(TenantModelViewSet):
    queryset = AttendanceCorrectionRequest.objects.select_related(
        "record__student", "record__section__class_level", "requested_by", "reviewed_by"
    ).all()
    serializer_class = AttendanceCorrectionRequestSerializer
    filterset_fields = ["review_status"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        if self.request.user.role == TEACHER:
            return qs.filter(requested_by=self.request.user)
        return qs.none()

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only teachers or management can request corrections.")
        rec = serializer.validated_data["record"]
        return serializer.save(
            school=self.get_school(),
            requested_by=self.request.user,
            current_status=rec.status,
        )

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can approve attendance corrections.")
        corr = self.get_object()
        decision = request.data.get("review_status")
        if decision not in ("APPROVED", "REJECTED"):
            return Response({"detail": "review_status must be APPROVED or REJECTED."}, status=400)
        with transaction.atomic():
            corr.review_status = decision
            corr.review_note = request.data.get("review_note", "")[:255]
            corr.reviewed_by = request.user
            corr.reviewed_at = timezone.now()
            corr.save()
            if decision == "APPROVED":
                rec = corr.record
                rec.status = corr.requested_status
                rec.updated_by = request.user
                rec.version += 1
                rec.save()
        record_audit(
            request, "ATTENDANCE_CORRECTION", "AttendanceCorrectionRequest", corr.pk,
            f"{decision} correction for {corr.record.student.full_name} on {corr.record.date}",
        )
        return Response(self.get_serializer(corr).data)
