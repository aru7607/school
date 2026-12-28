from datetime import date, timedelta
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academics.models import ClassLevel, Examination, Homework, Mark, Section, Student, Subject
from apps.academics.views import get_parent_student_ids, get_teacher_section_ids
from apps.accounts.models import StaffProfile, TeacherProfile, User
from apps.attendance.models import AttendanceRecord
from apps.comms.models import Complaint, Notice, Notification, Poll, SchoolEvent
from apps.core.adapters import get_integration_status_snapshot
from apps.core.models import School, SubscriptionPlan
from apps.fees.models import Payment, StudentFee
from apps.transport.models import Bus, BusTrip, EmergencyAlert, SchoolTrip, StudentTransportAssignment


class RoleDashboardView(APIView):
    """Returns real PostgreSQL-aggregated metrics strictly tailored to the authenticated user's role."""

    def get(self, request):
        user = request.user
        role = user.role
        school = user.school
        unread_notifications = Notification.objects.filter(recipient=user, is_read=False).count()

        if role == User.Role.SUPER_ADMIN:
            schools = School.objects.select_related("subscription_plan").all()
            return Response({
                "role": role,
                "unread_notifications": unread_notifications,
                "kpis": {
                    "total_schools": schools.count(),
                    "active_schools": schools.filter(status="ACTIVE").count(),
                    "total_users": User.objects.count(),
                    "total_students": Student.objects.filter(status="ACTIVE").count(),
                    "total_plans": SubscriptionPlan.objects.filter(is_active=True).count(),
                },
                "schools": [
                    {
                        "id": str(s.id),
                        "name": s.name,
                        "slug": s.slug,
                        "code": s.code,
                        "status": s.status,
                        "plan": s.subscription_plan.name if s.subscription_plan else "None",
                        "is_demo": s.is_demo,
                        "students": s.academics_student_set.filter(status="ACTIVE").count(),
                        "users": s.users.count(),
                    }
                    for s in schools
                ],
                "integrations": get_integration_status_snapshot(),
            })

        if not school:
            return Response({"role": role, "detail": "No school assigned."}, status=400)

        if role in (User.Role.PRINCIPAL, User.Role.ADMIN, User.Role.ACCOUNTANT):
            students_qs = Student.objects.filter(school=school, status="ACTIVE")
            teachers_count = TeacherProfile.objects.filter(school=school, is_active=True).count()
            staff_count = StaffProfile.objects.filter(school=school, is_active=True).count()

            # Attendance latest date & 14-day trend
            latest_att_date = AttendanceRecord.objects.filter(school=school).order_by("-date").values_list("date", flat=True).first()
            daily_att_pct = 0.0
            daily_present = 0
            daily_total = 0
            if latest_att_date:
                d_agg = AttendanceRecord.objects.filter(school=school, date=latest_att_date).aggregate(
                    t=Count("id"), p=Count("id", filter=Q(status__in=["PRESENT", "LATE"]))
                )
                daily_total = d_agg["t"] or 0
                daily_present = d_agg["p"] or 0
                daily_att_pct = round(daily_present / daily_total * 100, 1) if daily_total else 0.0

            att_trend = []
            for row in (
                AttendanceRecord.objects.filter(school=school)
                .values("date")
                .annotate(total=Count("id"), present=Count("id", filter=Q(status__in=["PRESENT", "LATE"])), absent=Count("id", filter=Q(status="ABSENT")))
                .order_by("date")[:15]
            ):
                t = row["total"] or 1
                att_trend.append({
                    "date": str(row["date"]),
                    "percentage": round(row["present"] / t * 100, 1),
                    "present": row["present"],
                    "absent": row["absent"],
                })

            class_attendance = []
            for row in (
                AttendanceRecord.objects.filter(school=school, **({"date": latest_att_date} if latest_att_date else {}))
                .values("section__class_level__name", "section__class_level__order")
                .annotate(total=Count("id"), present=Count("id", filter=Q(status__in=["PRESENT", "LATE"])))
                .order_by("section__class_level__order")
            ):
                t = row["total"] or 1
                class_attendance.append({
                    "class_name": row["section__class_level__name"],
                    "percentage": round(row["present"] / t * 100, 1),
                    "present": row["present"],
                    "total": row["total"],
                })

            # Fee metrics
            fee_agg = StudentFee.objects.filter(school=school).aggregate(
                billed=Sum("net_amount"), collected=Sum("paid_amount"),
                overdue=Count("id", filter=Q(status="OVERDUE")),
                pending=Count("id", filter=Q(status="PENDING")),
                partial=Count("id", filter=Q(status="PARTIAL")),
                paid=Count("id", filter=Q(status="PAID")),
            )
            billed = float(fee_agg["billed"] or 0)
            collected = float(fee_agg["collected"] or 0)
            pending_amt = max(0.0, billed - collected)

            # Monthly payment collection chart
            pay_by_month = []
            payments = Payment.objects.filter(school=school, status="SUCCESS").order_by("paid_at")
            month_map = {}
            for p in payments:
                key = p.paid_at.strftime("%b %Y")
                month_map[key] = month_map.get(key, 0.0) + float(p.amount)
            for k, v in list(month_map.items())[-6:]:
                pay_by_month.append({"month": k, "collected": round(v, 2)})

            # Academic performance by subject
            subject_perf = []
            for row in (
                Mark.objects.filter(school=school, is_absent=False)
                .values("exam_subject__subject__name")
                .annotate(avg_score=Avg("marks_obtained"), count=Count("id"))
                .order_by("-avg_score")[:8]
            ):
                subject_perf.append({
                    "subject": row["exam_subject__subject__name"],
                    "average": round(float(row["avg_score"] or 0), 1),
                    "entries": row["count"],
                })

            class_comparison = []
            for row in (
                Mark.objects.filter(school=school, is_absent=False)
                .values("student__section__class_level__name", "student__section__class_level__order")
                .annotate(avg_score=Avg("marks_obtained"))
                .order_by("student__section__class_level__order")
            ):
                class_comparison.append({
                    "class_name": row["student__section__class_level__name"],
                    "avg_score": round(float(row["avg_score"] or 0), 1),
                })

            active_buses = BusTrip.objects.filter(school=school, status__in=["ACTIVE", "DELAYED", "EMERGENCY"]).count()
            total_buses = Bus.objects.filter(school=school).count()
            recent_complaints = list(
                Complaint.objects.filter(school=school).select_related("submitted_by")[:5].values(
                    "id", "title", "category", "priority", "status", "created_at", "submitted_by__first_name", "submitted_by__last_name"
                )
            )
            upcoming_events = list(
                SchoolEvent.objects.filter(school=school, start_date__gte=timezone.now() - timedelta(days=1))[:5].values(
                    "id", "title", "category", "start_date", "location"
                )
            )
            open_emergencies = EmergencyAlert.objects.filter(school=school, is_resolved=False).count()

            return Response({
                "role": role,
                "school": {"name": school.name, "slug": school.slug, "currency": school.currency, "is_demo": school.is_demo},
                "unread_notifications": unread_notifications,
                "kpis": {
                    "total_students": students_qs.count(),
                    "total_teachers": teachers_count,
                    "total_staff": staff_count,
                    "daily_attendance_pct": daily_att_pct,
                    "daily_attendance_date": str(latest_att_date) if latest_att_date else None,
                    "daily_present": daily_present,
                    "daily_total": daily_total,
                    "fee_billed": round(billed, 2),
                    "fee_collected": round(collected, 2),
                    "fee_pending": round(pending_amt, 2),
                    "fee_collection_rate": round(collected / billed * 100, 1) if billed else 0.0,
                    "active_buses": active_buses,
                    "total_buses": total_buses,
                    "open_complaints": Complaint.objects.filter(school=school).exclude(status__in=["RESOLVED", "CLOSED"]).count(),
                    "open_emergencies": open_emergencies,
                    "avg_exam_score": round(float(Mark.objects.filter(school=school, is_absent=False).aggregate(a=Avg("marks_obtained"))["a"] or 0), 1),
                },
                "charts": {
                    "attendance_trend": att_trend,
                    "class_attendance": class_attendance,
                    "fee_collection_monthly": pay_by_month,
                    "fee_status_breakdown": [
                        {"name": "Paid", "value": fee_agg["paid"]},
                        {"name": "Partial", "value": fee_agg["partial"]},
                        {"name": "Pending", "value": fee_agg["pending"]},
                        {"name": "Overdue", "value": fee_agg["overdue"]},
                    ],
                    "academic_performance": subject_perf,
                    "class_comparison": class_comparison,
                },
                "recent_complaints": recent_complaints,
                "upcoming_events": upcoming_events,
                "recent_notices": list(Notice.objects.filter(school=school)[:5].values("id", "title", "audience", "priority", "created_at")),
            })

        if role == User.Role.TEACHER:
            sec_ids = get_teacher_section_ids(user)
            sections = Section.objects.filter(school=school, id__in=sec_ids).select_related("class_level")
            students_cnt = Student.objects.filter(school=school, section_id__in=sec_ids, status="ACTIVE").count()
            hw_cnt = Homework.objects.filter(school=school, section_id__in=sec_ids).count()
            today = AttendanceRecord.objects.filter(school=school, section_id__in=sec_ids).order_by("-date").values_list("date", flat=True).first()
            t_att = AttendanceRecord.objects.filter(school=school, section_id__in=sec_ids, **({"date": today} if today else {})).aggregate(
                t=Count("id"), p=Count("id", filter=Q(status__in=["PRESENT", "LATE"]))
            )
            return Response({
                "role": role,
                "unread_notifications": unread_notifications,
                "kpis": {
                    "assigned_sections": sections.count(),
                    "assigned_students": students_cnt,
                    "active_homework": hw_cnt,
                    "attendance_pct": round((t_att["p"] / t_att["t"]) * 100, 1) if t_att["t"] else 0,
                    "active_polls": Poll.objects.filter(school=school, is_active=True).count(),
                },
                "sections": [{"id": str(s.id), "label": str(s), "students": s.students.filter(status="ACTIVE").count()} for s in sections],
                "recent_notices": list(Notice.objects.filter(school=school, is_published=True, is_approved=True)[:5].values("id", "title", "audience", "priority", "created_at")),
                "upcoming_events": list(SchoolEvent.objects.filter(school=school)[:4].values("id", "title", "start_date", "location")),
            })

        if role == User.Role.PARENT:
            sids = get_parent_student_ids(user)
            children = Student.objects.filter(school=school, id__in=sids).select_related("section__class_level")
            child_cards = []
            for ch in children:
                att = AttendanceRecord.objects.filter(student=ch).aggregate(t=Count("id"), p=Count("id", filter=Q(status__in=["PRESENT", "LATE"])))
                att_pct = round(att["p"] / att["t"] * 100, 1) if att["t"] else 0
                fee_agg = StudentFee.objects.filter(student=ch).aggregate(b=Sum("net_amount"), p=Sum("paid_amount"))
                pending = max(0.0, float(fee_agg["b"] or 0) - float(fee_agg["p"] or 0))
                avg_m = Mark.objects.filter(student=ch, exam_subject__examination__is_published=True, is_absent=False).aggregate(a=Avg("marks_obtained"))["a"]
                assign = StudentTransportAssignment.objects.select_related("bus", "route", "stop").filter(student=ch, is_active=True).first()
                child_cards.append({
                    "id": str(ch.id),
                    "full_name": ch.full_name,
                    "student_code": ch.student_code,
                    "section": str(ch.section),
                    "attendance_pct": att_pct,
                    "pending_fees": round(pending, 2),
                    "avg_marks": round(float(avg_m), 1) if avg_m is not None else None,
                    "bus_id": str(assign.bus_id) if assign and assign.bus_id else None,
                    "bus_number": assign.bus.bus_number if assign and assign.bus else None,
                    "route_name": assign.route.name if assign and assign.route else None,
                })
            return Response({
                "role": role,
                "currency": school.currency,
                "unread_notifications": unread_notifications,
                "children": child_cards,
                "recent_notices": list(Notice.objects.filter(school=school, audience__in=["SCHOOL", "PARENTS", "EMERGENCY"], is_published=True, is_approved=True)[:5].values("id", "title", "priority", "created_at")),
                "my_complaints_open": Complaint.objects.filter(school=school, submitted_by=user).exclude(status__in=["RESOLVED", "CLOSED"]).count(),
            })

        if role == User.Role.STUDENT:
            st = getattr(user, "student_record", None)
            if not st:
                return Response({"role": role, "unread_notifications": unread_notifications, "detail": "Student profile not linked."})
            att = AttendanceRecord.objects.filter(student=st).aggregate(t=Count("id"), p=Count("id", filter=Q(status__in=["PRESENT", "LATE"])))
            avg_m = Mark.objects.filter(student=st, exam_subject__examination__is_published=True, is_absent=False).aggregate(a=Avg("marks_obtained"))["a"]
            hw_list = list(Homework.objects.filter(school=school, section=st.section).order_by("due_date")[:5].values("id", "title", "subject__name", "due_date", "kind"))
            return Response({
                "role": role,
                "unread_notifications": unread_notifications,
                "student": {"id": str(st.id), "full_name": st.full_name, "student_code": st.student_code, "section": str(st.section), "roll_number": st.roll_number},
                "kpis": {
                    "attendance_pct": round(att["p"] / att["t"] * 100, 1) if att["t"] else 0,
                    "avg_marks": round(float(avg_m), 1) if avg_m is not None else 0,
                    "homework_count": Homework.objects.filter(school=school, section=st.section).count(),
                    "active_polls": Poll.objects.filter(school=school, is_active=True).filter(Q(scope="SCHOOL") | Q(target_section=st.section)).count(),
                },
                "upcoming_homework": hw_list,
                "recent_notices": list(Notice.objects.filter(school=school, audience__in=["SCHOOL", "STUDENTS", "EMERGENCY"], is_published=True, is_approved=True)[:5].values("id", "title", "priority", "created_at")),
            })

        if role == User.Role.DRIVER:
            dp = getattr(user, "driver_profile", None)
            buses = Bus.objects.filter(school=school, driver=dp) if dp else Bus.objects.none()
            active_trips = BusTrip.objects.filter(school=school, driver=dp, status__in=["ACTIVE", "DELAYED", "EMERGENCY"]) if dp else BusTrip.objects.none()
            return Response({
                "role": role,
                "unread_notifications": unread_notifications,
                "kpis": {
                    "assigned_buses": buses.count(),
                    "active_trips": active_trips.count(),
                    "completed_trips": BusTrip.objects.filter(school=school, driver=dp, status="COMPLETED").count() if dp else 0,
                },
                "buses": [{"id": str(b.id), "bus_number": b.bus_number, "plate": b.registration_plate, "status": b.status} for b in buses],
            })

        return Response({"role": role, "unread_notifications": unread_notifications})
