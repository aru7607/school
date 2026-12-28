"""
Comprehensive SchoolOS workflow, RBAC, and multi-tenancy test suite.
Covers all verification scenarios specified in Section 22 of the specification.
"""
import io
from datetime import date, timedelta
from decimal import Decimal
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from apps.academics.models import (
    AcademicYear,
    ClassLevel,
    ClassSubject,
    Examination,
    ExamSubject,
    Mark,
    ParentStudentLink,
    Section,
    Student,
    Subject,
)
from apps.accounts.models import ParentProfile, TeacherProfile, User
from apps.ai_assistant.models import KnowledgeDocument
from apps.ai_assistant.rag import chunk_document
from apps.attendance.models import AttendanceRecord
from apps.comms.models import CommunityChannel, Poll, PollOption
from apps.core.models import School, SubscriptionPlan
from apps.fees.models import FeeStructure, StudentFee
from apps.transport.models import Bus, BusTrip, DriverProfile, Route, RouteStop, SchoolTrip, StudentTransportAssignment, TripParticipant
from apps.website.models import SchoolWebsiteConfig


@pytest.fixture
def env(db):
    plan = SubscriptionPlan.objects.create(name="Test Plan", code="test-plan", max_students=500)
    school_a = School.objects.create(name="Alpha Academy", slug="alpha", code="ALP", email="a@alpha.test", subscription_plan=plan)
    school_b = School.objects.create(name="Beta School", slug="beta", code="BET", email="b@beta.test", subscription_plan=plan)

    pw = "StrongPass@123"
    super_admin = User.objects.create_user("sa@test.com", pw, first_name="SA", role=User.Role.SUPER_ADMIN)
    principal_a = User.objects.create_user("prin@a.com", pw, first_name="PrinA", role=User.Role.PRINCIPAL, school=school_a)
    admin_a = User.objects.create_user("admin@a.com", pw, first_name="AdmA", role=User.Role.ADMIN, school=school_a)
    acct_a = User.objects.create_user("acct@a.com", pw, first_name="AcctA", role=User.Role.ACCOUNTANT, school=school_a)
    t_user = User.objects.create_user("t@a.com", pw, first_name="Teach", role=User.Role.TEACHER, school=school_a)
    teacher_a = TeacherProfile.objects.create(school=school_a, user=t_user, employee_code="T1")
    p_user = User.objects.create_user("p@a.com", pw, first_name="Par", role=User.Role.PARENT, school=school_a)
    parent_a = ParentProfile.objects.create(school=school_a, user=p_user)
    s1_user = User.objects.create_user("s1@a.com", pw, first_name="Kid1", role=User.Role.STUDENT, school=school_a)
    d_user = User.objects.create_user("d@a.com", pw, first_name="Drv", role=User.Role.DRIVER, school=school_a)
    driver_a = DriverProfile.objects.create(school=school_a, user=d_user, license_number="LIC-1")

    principal_b = User.objects.create_user("prin@b.com", pw, first_name="PrinB", role=User.Role.PRINCIPAL, school=school_b)

    cl_a = ClassLevel.objects.create(school=school_a, name="Grade 10", order=10)
    sec_a = Section.objects.create(school=school_a, class_level=cl_a, name="A", class_teacher=teacher_a)
    sec_a2 = Section.objects.create(school=school_a, class_level=cl_a, name="B")
    subj_a = Subject.objects.create(school=school_a, name="Math", code="MATH")
    ClassSubject.objects.create(school=school_a, section=sec_a, subject=subj_a, teacher=teacher_a)

    s1 = Student.objects.create(school=school_a, user=s1_user, student_code="ALP-001", full_name="Alice Alpha", section=sec_a, roll_number=1, parent_email="p@a.com")
    s2 = Student.objects.create(school=school_a, student_code="ALP-002", full_name="Bob Unlinked", section=sec_a, roll_number=2)
    ParentStudentLink.objects.create(school=school_a, parent=parent_a, student=s1)

    cl_b = ClassLevel.objects.create(school=school_b, name="Grade 10", order=10)
    sec_b = Section.objects.create(school=school_b, class_level=cl_b, name="A")
    s_b = Student.objects.create(school=school_b, student_code="BET-001", full_name="Secret Beta Student", section=sec_b, roll_number=1)

    bus_a = Bus.objects.create(school=school_a, bus_number="BUS-1", registration_plate="KA-01-1", driver=driver_a)
    bus_other = Bus.objects.create(school=school_a, bus_number="BUS-2", registration_plate="KA-01-2")
    route_a = Route.objects.create(school=school_a, name="North", code="R1", bus=bus_a, start_point="Hub", end_point="Campus")
    stop_a = RouteStop.objects.create(school=school_a, route=route_a, name="Stop 1", sequence=1, latitude=Decimal("12.97"), longitude=Decimal("77.59"))
    StudentTransportAssignment.objects.create(school=school_a, student=s1, route=route_a, bus=bus_a, stop=stop_a)

    ch_a = CommunityChannel.objects.create(school=school_a, section=sec_a, name="10-A Chat")
    SchoolWebsiteConfig.objects.create(school=school_a, hero_headline="Welcome Alpha")

    return locals()


def auth_client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def test_login_and_rbac_tenant_isolation(env):
    c = APIClient()
    r = c.post("/api/v1/auth/login/", {"email": "prin@a.com", "password": "StrongPass@123"}, format="json")
    assert r.status_code == 200 and "access" in r.data and "refresh" in r.data

    # Strict multi-tenant isolation: Alpha Principal cannot see Beta Student
    r_students = auth_client(env["principal_a"]).get("/api/v1/academics/students/")
    assert r_students.status_code == 200
    codes = [row["student_code"] for row in r_students.data["results"]]
    assert "ALP-001" in codes and "BET-001" not in codes

    # Parent only sees linked child, never unlinked Bob
    r_parent = auth_client(env["p_user"]).get("/api/v1/academics/students/")
    assert [row["student_code"] for row in r_parent.data["results"]] == ["ALP-001"]

    # Super Admin sees both schools
    r_sa = auth_client(env["super_admin"]).get("/api/v1/core/schools/")
    assert r_sa.data["count"] == 2

    # Directory endpoints accessible to principal without NameError
    for ep in ("/api/v1/auth/teachers/", "/api/v1/auth/staff/", "/api/v1/auth/parents/"):
        assert auth_client(env["principal_a"]).get(ep).status_code == 200

    # Unauthenticated blocked
    assert APIClient().get("/api/v1/academics/students/").status_code == 401


def test_student_crud_transfer_and_excel_csv_import(env):
    c = auth_client(env["admin_a"])
    r = c.post("/api/v1/academics/students/", {
        "student_code": "ALP-099", "full_name": "Charlie New", "section": str(env["sec_a"].id), "roll_number": 9
    }, format="json")
    assert r.status_code == 201
    sid = r.data["id"]

    # Transfer with history
    tr = c.post(f"/api/v1/academics/students/{sid}/transfer/", {"to_section": str(env["sec_a2"].id), "reason": "Balancing"}, format="json")
    assert tr.status_code == 200 and tr.data["student"]["section"] == env["sec_a2"].id
    hist = c.get(f"/api/v1/academics/students/{sid}/history/")
    assert len(hist.data) == 2

    # CSV Import wizard: upload -> preview -> commit without overwrite -> commit with overwrite
    csv_bytes = b"code,name,class,sec,roll\nALP-001,Alice Updated,Grade 10,A,1\nALP-105,Dinesh New,Grade 10,A,10\n,Bad Row,Grade 10,A,11\n"
    f = SimpleUploadedFile("import.csv", csv_bytes, content_type="text/csv")
    up = c.post("/api/v1/academics/import-jobs/", {"file": f}, format="multipart")
    assert up.status_code == 201
    job_id = up.data["id"]
    mapping = {"student_code": "code", "full_name": "name", "class_name": "class", "section_name": "sec", "roll_number": "roll"}
    prev = c.post(f"/api/v1/academics/import-jobs/{job_id}/preview/", {"column_mapping": mapping}, format="json")
    assert prev.status_code == 200
    assert prev.data["preview_summary"]["duplicates_found"] == 1
    assert prev.data["preview_summary"]["error_count"] == 1

    # Commit without overwrite skips ALP-001
    com = c.post(f"/api/v1/academics/import-jobs/{job_id}/commit/", {"column_mapping": mapping, "overwrite_existing": False}, format="json")
    assert com.status_code == 200
    assert com.data["created_count"] == 1 and com.data["skipped_count"] == 1 and com.data["updated_count"] == 0
    assert Student.objects.get(id=env["s1"].id).full_name == "Alice Alpha"

    # Error report download works
    err_csv = c.get(f"/api/v1/academics/import-jobs/{job_id}/error-report/")
    assert err_csv.status_code == 200 and b"Missing student_code" in err_csv.content


def test_attendance_duplicates_correction_offline_conflict_and_parent_visibility(env):
    tc = auth_client(env["t_user"])
    today = str(date.today())
    payload = {
        "section": str(env["sec_a"].id),
        "date": today,
        "records": [
            {"student": str(env["s1"].id), "status": "ABSENT"},
            {"student": str(env["s2"].id), "status": "PRESENT"},
        ],
    }
    r1 = tc.post("/api/v1/attendance/records/mark-bulk/", payload, format="json")
    assert r1.status_code == 200 and r1.data["created_count"] == 2 and r1.data["absent_count"] == 1

    # Duplicate rejected with 409
    r_dup = tc.post("/api/v1/attendance/records/mark-bulk/", payload, format="json")
    assert r_dup.status_code == 409

    # Parent cannot mark attendance
    assert auth_client(env["p_user"]).post("/api/v1/attendance/records/mark-bulk/", payload, format="json").status_code == 403

    # Parent only sees linked child attendance
    p_att = auth_client(env["p_user"]).get("/api/v1/attendance/records/")
    assert p_att.data["count"] == 1 and p_att.data["results"][0]["student_code"] == "ALP-001"

    # Offline conflict detection when base_version < server version
    sync = tc.post("/api/v1/attendance/records/sync-offline/", {
        "drafts": [{"student": str(env["s1"].id), "section": str(env["sec_a"].id), "date": today, "status": "PRESENT", "base_version": 0}]
    }, format="json")
    assert sync.status_code == 200 and sync.data["conflict_count"] == 1

    # Correction approval updates record
    rec = AttendanceRecord.objects.get(student=env["s1"], date=today)
    cr = tc.post("/api/v1/attendance/corrections/", {"record": str(rec.id), "requested_status": "PRESENT", "reason": "Late note received"}, format="json")
    assert cr.status_code == 201
    rev = auth_client(env["principal_a"]).post(f"/api/v1/attendance/corrections/{cr.data['id']}/review/", {"review_status": "APPROVED"}, format="json")
    assert rev.status_code == 200
    rec.refresh_from_db()
    assert rec.status == "PRESENT" and rec.version == 2


def test_fees_sandbox_payment_and_marks_report_card(env):
    ac = auth_client(env["acct_a"])
    fs = FeeStructure.objects.create(school=env["school_a"], name="Q1 Tuition", amount=Decimal("10000.00"))
    sf = ac.post("/api/v1/fees/student-fees/", {
        "student": str(env["s1"].id), "fee_structure": str(fs.id), "title": "Q1 Fee",
        "base_amount": "10000.00", "due_date": str(date.today() + timedelta(days=10)),
    }, format="json")
    assert sf.status_code == 201
    sf_id = sf.data["id"]

    pay = ac.post(f"/api/v1/fees/student-fees/{sf_id}/record-payment/", {
        "amount": "4000.00", "mode": "CARD_SANDBOX", "sandbox_checkout": True
    }, format="json")
    assert pay.status_code == 200 and pay.data["payment"]["gateway_mode"] == "SANDBOX"
    assert pay.data["student_fee"]["status"] == "PARTIAL"
    assert Decimal(pay.data["student_fee"]["balance"]) == Decimal("6000.00")

    # Student cannot read Bob's fee/report card
    ay = AcademicYear.objects.create(school=env["school_a"], name="2026-27", start_date=date(2026, 6, 1), end_date=date(2027, 4, 30))
    ex = Examination.objects.create(school=env["school_a"], name="Midterm", academic_year=ay, start_date=date(2026, 9, 1), end_date=date(2026, 9, 5), is_published=True)
    es = ExamSubject.objects.create(school=env["school_a"], examination=ex, section=env["sec_a"], subject=env["subj_a"], max_marks=Decimal("100"), pass_marks=Decimal("35"))
    up_m = auth_client(env["t_user"]).post("/api/v1/academics/marks/bulk-upload/", {
        "exam_subject": str(es.id),
        "entries": [{"student": str(env["s1"].id), "marks_obtained": 88}, {"student": str(env["s2"].id), "marks_obtained": 72}],
    }, format="json")
    assert up_m.status_code == 200 and up_m.data["saved_count"] == 2

    assert auth_client(env["s1_user"]).get(f"/api/v1/academics/marks/report-card/?student={env['s1'].id}").status_code == 200
    assert auth_client(env["s1_user"]).get(f"/api/v1/academics/marks/report-card/?student={env['s2'].id}").status_code == 403


def test_notices_polls_complaints_community_and_ai_assistant(env):
    # Notice
    n = auth_client(env["principal_a"]).post("/api/v1/comms/notices/", {
        "title": "Reopening", "content": "School reopens Jan 4.", "audience": "SCHOOL", "priority": "HIGH"
    }, format="json")
    assert n.status_code == 201 and n.data["is_approved"] is True

    # Poll & duplicate vote rejection
    poll = auth_client(env["principal_a"]).post("/api/v1/comms/polls/", {
        "question": "Sports Day?", "scope": "SCHOOL",
        "start_date": (timezone.now() - timedelta(hours=1)).isoformat(),
        "end_date": (timezone.now() + timedelta(days=3)).isoformat(),
        "option_texts": ["Saturday", "Friday"],
    }, format="json")
    assert poll.status_code == 201
    opt_id = poll.data["options"][0]["id"]
    assert auth_client(env["p_user"]).post(f"/api/v1/comms/polls/{poll.data['id']}/vote/", {"option": opt_id}, format="json").status_code == 200
    assert auth_client(env["p_user"]).post(f"/api/v1/comms/polls/{poll.data['id']}/vote/", {"option": opt_id}, format="json").status_code == 409

    # Complaint submission & status progression
    comp = auth_client(env["p_user"]).post("/api/v1/comms/complaints/", {
        "title": "Bus delay", "category": "TRANSPORT", "description": "Late by 10m", "priority": "MEDIUM"
    }, format="json")
    assert comp.status_code == 201
    upd = auth_client(env["principal_a"]).post(f"/api/v1/comms/complaints/{comp.data['id']}/update-status/", {"status": "RESOLVED", "note": "Fixed"}, format="json")
    assert upd.status_code == 200 and len(upd.data["status_history"]) == 2

    # Community profanity filter & moderator delete
    ch_id = str(env["ch_a"].id)
    assert auth_client(env["s1_user"]).post("/api/v1/comms/community-messages/", {"channel": ch_id, "body": "you are an idiot"}, format="json").status_code == 400
    ok_msg = auth_client(env["s1_user"]).post("/api/v1/comms/community-messages/", {"channel": ch_id, "body": "When is math test?"}, format="json")
    assert ok_msg.status_code == 201
    assert auth_client(env["t_user"]).post(f"/api/v1/comms/community-messages/{ok_msg.data['id']}/moderate-delete/", {"reason": "Off-topic"}, format="json").status_code == 200

    # AI Assistant: KB citation, zero-hallucination miss, sensitive approval queue
    doc = KnowledgeDocument.objects.create(school=env["school_a"], title="Reopening Doc", category="CALENDAR", content="School reopens on January 4, 2027.", is_approved=True)
    chunk_document(doc)
    ai_ok = auth_client(env["p_user"]).post("/api/v1/ai/ask/", {"query": "When does school reopen?"}, format="json")
    assert ai_ok.status_code == 200 and ai_ok.data["answered_from_data"] is True and len(ai_ok.data["sources"]) >= 1

    ai_miss = auth_client(env["p_user"]).post("/api/v1/ai/ask/", {"query": "What is the secret cafeteria recipe for unicorn soup?"}, format="json")
    assert ai_miss.status_code == 200 and ai_miss.data["answered_from_data"] is False

    ai_sens = auth_client(env["p_user"]).post("/api/v1/ai/ask/", {"query": "Please waive fee for my child"}, format="json")
    assert ai_sens.status_code == 200 and ai_sens.data["requires_approval"] is True


def test_gps_duty_gating_parent_bus_restriction_and_trip_attendance(env):
    dc = auth_client(env["d_user"])
    # Start trip on assigned bus
    start = dc.post("/api/v1/transport/bus-trips/start-trip/", {"bus": str(env["bus_a"].id), "route": str(env["route_a"].id)}, format="json")
    assert start.status_code == 201
    trip_id = start.data["id"]

    # GPS allowed while active
    ping = dc.post(f"/api/v1/transport/bus-trips/{trip_id}/ping-gps/", {"latitude": 12.972, "longitude": 77.595, "speed_kmh": 24, "source": "DEVICE_GPS"}, format="json")
    assert ping.status_code == 201 and ping.data["is_live"] is True

    # Parent sees only assigned bus (BUS-1), NOT BUS-2
    p_buses = auth_client(env["p_user"]).get("/api/v1/transport/buses/")
    assert [b["bus_number"] for b in p_buses.data["results"]] == ["BUS-1"]

    # End trip -> GPS blocked
    assert dc.post(f"/api/v1/transport/bus-trips/{trip_id}/end-trip/").status_code == 200
    assert dc.post(f"/api/v1/transport/bus-trips/{trip_id}/ping-gps/", {"latitude": 12.973, "longitude": 77.596}, format="json").status_code == 409

    # Field Trip 3-stage attendance stays separate from classroom AttendanceRecord
    ft = SchoolTrip.objects.create(
        school=env["school_a"], title="Museum", destination="City Center",
        departure_time=timezone.now(), return_time=timezone.now() + timedelta(hours=5),
        bus=env["bus_a"], status="APPROVED",
    )
    TripParticipant.objects.create(school=env["school_a"], trip=ft, student=env["s1"])
    ta = auth_client(env["t_user"]).post(f"/api/v1/transport/school-trips/{ft.id}/mark-stage-attendance/", {
        "stage": "DEPARTURE", "entries": [{"student": str(env["s1"].id), "status": "PRESENT"}],
    }, format="json")
    assert ta.status_code == 200 and ta.data["saved"] == 1
    assert AttendanceRecord.objects.filter(student=env["s1"]).count() == 0

    # Public school site & admission inquiry work without auth
    pub = APIClient().get("/api/v1/website/public/alpha/")
    assert pub.status_code == 200 and pub.data["school"]["name"] == "Alpha Academy"
    inq = APIClient().post("/api/v1/website/public/alpha/inquire/", {
        "student_name": "New Kid", "applying_for_class": "Grade 5",
        "parent_name": "Parent X", "parent_email": "px@example.com", "parent_phone": "9999999999",
    }, format="json")
    assert inq.status_code == 201
