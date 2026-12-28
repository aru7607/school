"""
Idempotent seed command creating realistic 100% FICTIONAL demo data for SchoolOS:
- Greenfield Public Academy: 900 students, 50 teachers, 20 staff, 12 classes x 3 sections,
  14 school days of attendance, fee structures & payments, exams & marks, notices, complaints,
  polls, moderated class communities, 8 buses/drivers/routes/stops, field trip, AI KB docs,
  and public website CMS content.
- Oakridge International: second isolated tenant school for multi-tenancy verification.
"""
import random
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.academics.models import (
    AcademicTarget,
    AcademicYear,
    ClassLevel,
    ClassSubject,
    Examination,
    ExamSubject,
    Homework,
    Mark,
    ParentStudentLink,
    Section,
    Student,
    StudentClassHistory,
    Subject,
    SyllabusItem,
    TimetableEntry,
)
from apps.accounts.models import ParentProfile, StaffProfile, TeacherProfile, User
from apps.ai_assistant.models import KnowledgeDocument
from apps.ai_assistant.rag import chunk_document
from apps.attendance.models import AttendanceRecord
from apps.comms.models import (
    CommunityChannel,
    CommunityMessage,
    Complaint,
    ComplaintComment,
    ComplaintStatusHistory,
    Notice,
    Notification,
    Poll,
    PollOption,
    PollVote,
    SchoolEvent,
)
from apps.core.models import IntegrationConfig, PlatformConfig, School, SubscriptionPlan
from apps.fees.models import FeeDiscount, FeeInstallment, FeeStructure, Payment, StudentFee
from apps.transport.models import (
    Bus,
    BusTrip,
    DriverProfile,
    GPSLocation,
    Route,
    RouteStop,
    SchoolTrip,
    StudentTransportAssignment,
    TripAttendance,
    TripParticipant,
)
from apps.website.models import AdmissionInquiry, GalleryItem, SchoolWebsiteConfig

FIRST_NAMES = [
    "Aarav", "Ananya", "Vihaan", "Diya", "Arjun", "Isha", "Reyansh", "Kavya",
    "Aditya", "Meera", "Kabir", "Saanvi", "Rohan", "Nisha", "Siddharth", "Pooja",
    "Karan", "Sneha", "Dev", "Tanvi", "Harsh", "Riya", "Pranav", "Aisha",
    "Nikhil", "Shruti", "Vikram", "Zoya", "Akash", "Maya", "Rahul", "Priya",
]
LAST_NAMES = [
    "Sharma", "Patel", "Verma", "Nair", "Iyer", "Reddy", "Mehta", "Kapoor",
    "Singh", "Gupta", "Kulkarni", "Joshi", "Rao", "Das", "Malhotra", "Choudhary",
    "Bhat", "Desai", "Menon", "Khan", "Banerjee", "Tiwari", "Agarwal", "Mishra",
]
DEMO_PASSWORD = "Password@123"


class Command(BaseCommand):
    help = "Seed fictional demo data for SchoolOS (900 students, 50 teachers, 20 staff + second tenant)."

    def handle(self, *args, **options):
        rng = random.Random(2026)

        if School.objects.filter(slug="greenfield").exists():
            self.stdout.write(self.style.WARNING("Demo data already seeded (greenfield exists). Skipping."))
            return

        self.stdout.write("Seeding SchoolOS fictional demo dataset...")
        # Compute password hash once for speed on bulk user inserts
        from django.contrib.auth.hashers import make_password
        pw_hash = make_password(DEMO_PASSWORD)

        with transaction.atomic():
            # 1. Subscription Plans & Platform Config
            starter = SubscriptionPlan.objects.create(
                name="Starter Campus", code="starter", max_students=500, max_staff=60, max_buses=5, monthly_price_usd=199
            )
            growth = SubscriptionPlan.objects.create(
                name="Growth SaaS", code="growth", max_students=1500, max_staff=150, max_buses=20, monthly_price_usd=449,
                features={"ai_assistant": True, "live_gps": True, "custom_domain": True},
            )
            SubscriptionPlan.objects.create(
                name="Enterprise District", code="enterprise", max_students=10000, max_staff=1000, max_buses=100, monthly_price_usd=1299
            )
            PlatformConfig.objects.create(
                key="maintenance_mode", value={"enabled": False}, description="Global maintenance flag", is_public=True
            )
            PlatformConfig.objects.create(
                key="default_ai_provider", value={"provider": "extractive", "note": "Configure AI_API_KEY for LLM"}, is_public=False
            )

            # 2. Super Admin
            super_admin = User.objects.create(
                email="superadmin@schoolos.demo",
                first_name="Arundhati",
                last_name="Menon",
                role=User.Role.SUPER_ADMIN,
                is_staff=True,
                is_superuser=True,
                password=pw_hash,
                phone="+91-90000-00001",
            )

            # 3. Primary School: Greenfield Public Academy (900 students, 50 teachers, 20 staff)
            school = School.objects.create(
                name="Greenfield Public Academy",
                slug="greenfield",
                code="GPA",
                email="info@greenfield.demo",
                phone="+91-80-4100-2200",
                website="https://greenfield.demo",
                address="42 Academic Boulevard, Indiranagar",
                city="Bengaluru",
                state="Karnataka",
                country="India",
                currency="INR",
                academic_year_label="2026-2027",
                subscription_plan=growth,
                is_demo=True,
                settings_json={"demo_notice": "100% fictional demo dataset", "min_attendance_alert_pct": 75},
            )

            # Integration configs (honestly marked mock/sandbox)
            for ptype, pname, note in [
                ("EMAIL", "mock", "Mock Email Adapter — configure SMTP env vars for live emails"),
                ("SMS", "mock", "Mock SMS Adapter — configure Twilio env vars"),
                ("WHATSAPP", "mock", "Mock WhatsApp Adapter — configure Cloud API token"),
                ("PAYMENT", "sandbox", "Sandbox Payment Mode — no real transactions"),
                ("AI_LLM", "extractive", "Grounded Extractive RAG — set AI_API_KEY for external LLM"),
                ("STORAGE", "local", "Local filesystem media — configure S3/MinIO for cloud"),
                ("MAPS", "osm", "OpenStreetMap via Leaflet (no key required)"),
            ]:
                IntegrationConfig.objects.create(
                    school=school, provider_type=ptype, provider_name=pname,
                    is_enabled=(ptype in ("PAYMENT", "MAPS", "AI_LLM")), is_mock_mode=(ptype != "MAPS"), status_note=note,
                )

            # Academic Year
            ay = AcademicYear.objects.create(
                school=school, name="2026-2027", start_date=date(2026, 6, 1), end_date=date(2027, 4, 30), is_current=True
            )

            # 4. Staff (20 total: 1 Principal, 1 Admin, 1 Accountant, 17 support/admin staff)
            principal_user = User.objects.create(
                email="principal@greenfield.demo", first_name="Dr. Vikram", last_name="Deshmukh",
                role=User.Role.PRINCIPAL, school=school, password=pw_hash, phone="+91-98450-10001",
            )
            StaffProfile.objects.create(school=school, user=principal_user, employee_code="STF-001", designation="Principal", category="ADMIN", joining_date=date(2019, 4, 1))

            admin_user = User.objects.create(
                email="admin@greenfield.demo", first_name="Sunita", last_name="Rao",
                role=User.Role.ADMIN, school=school, password=pw_hash, phone="+91-98450-10002",
            )
            StaffProfile.objects.create(school=school, user=admin_user, employee_code="STF-002", designation="Vice Principal & Registrar", category="ADMIN", joining_date=date(2020, 6, 1))

            accountant_user = User.objects.create(
                email="accountant@greenfield.demo", first_name="Rajesh", last_name="Kulkarni",
                role=User.Role.ACCOUNTANT, school=school, password=pw_hash, phone="+91-98450-10003",
            )
            StaffProfile.objects.create(school=school, user=accountant_user, employee_code="STF-003", designation="Chief Accountant", category="ACCOUNTING", joining_date=date(2021, 1, 10))

            staff_roles_designations = [
                ("Librarian", "LIBRARY"), ("Senior Lab Assistant", "LAB"), ("Front Desk Officer", "ADMIN"),
                ("Accounts Executive", "ACCOUNTING"), ("IT Support Specialist", "SUPPORT"), ("Nurse", "SUPPORT"),
                ("Sports Coordinator", "SUPPORT"), ("Security Supervisor", "SECURITY"), ("Estate Manager", "SUPPORT"),
                ("Transport Coordinator", "TRANSPORT"), ("Admissions Counselor", "ADMIN"), ("Physics Lab Tech", "LAB"),
                ("Chemistry Lab Tech", "LAB"), ("Junior Librarian", "LIBRARY"), ("Office Clerk", "ADMIN"),
                ("Gate Security Officer", "SECURITY"), ("Maintenance Lead", "SUPPORT"),
            ]
            for i, (desig, cat) in enumerate(staff_roles_designations, start=4):
                u = User.objects.create(
                    email=f"staff{i}@greenfield.demo",
                    first_name=rng.choice(FIRST_NAMES),
                    last_name=rng.choice(LAST_NAMES),
                    role=User.Role.ADMIN if cat == "ADMIN" else (User.Role.ACCOUNTANT if cat == "ACCOUNTING" else User.Role.ADMIN),
                    school=school,
                    password=pw_hash,
                    phone=f"+91-98450-2{i:04d}",
                )
                StaffProfile.objects.create(
                    school=school, user=u, employee_code=f"STF-{i:03d}", designation=desig, category=cat, joining_date=date(2022, 6, 15)
                )

            # 5. Teachers (50 total)
            departments = ["Mathematics", "Science", "English", "Social Studies", "Computer Science", "Languages", "Arts & PE"]
            teachers = []
            for i in range(1, 51):
                dept = departments[(i - 1) % len(departments)]
                email = f"teacher{i}@greenfield.demo"
                fn = "Kavitha" if i == 1 else rng.choice(FIRST_NAMES)
                ln = "Nair" if i == 1 else rng.choice(LAST_NAMES)
                u = User.objects.create(
                    email=email, first_name=fn, last_name=ln,
                    role=User.Role.TEACHER, school=school, password=pw_hash, phone=f"+91-98451-{i:05d}",
                )
                tp = TeacherProfile.objects.create(
                    school=school, user=u, employee_code=f"TCH-{i:03d}",
                    department=dept, qualification="M.Sc., B.Ed." if dept in ("Mathematics", "Science") else "M.A., B.Ed.",
                    specialization=dept, joining_date=date(2020 + (i % 5), 6, 1),
                )
                teachers.append(tp)

            # 6. Subjects (10)
            subject_defs = [
                ("Mathematics", "MATH", "Mathematics"), ("Physics", "PHY", "Science"),
                ("Chemistry", "CHEM", "Science"), ("Biology", "BIO", "Science"),
                ("English Literature", "ENG", "English"), ("History & Civics", "HIST", "Social Studies"),
                ("Geography", "GEO", "Social Studies"), ("Computer Science", "CS", "Computer Science"),
                ("Hindi", "HIN", "Languages"), ("Physical Education", "PE", "Arts & PE"),
            ]
            subjects = [Subject.objects.create(school=school, name=n, code=c, department=d) for n, c, d in subject_defs]

            # 7. Classes (12) x Sections (3: A, B, C) = 36 Sections
            classes = []
            sections = []
            for g in range(1, 13):
                cl = ClassLevel.objects.create(school=school, name=f"Grade {g}", order=g)
                classes.append(cl)
                for s_idx, s_name in enumerate(["A", "B", "C"]):
                    homeroom = teachers[0] if (g == 10 and s_name == "A") else teachers[(g * 3 + s_idx) % 50]
                    sec = Section.objects.create(
                        school=school, class_level=cl, name=s_name, room_number=f"{g}0{s_idx+1}", capacity=30, class_teacher=homeroom
                    )
                    sections.append(sec)
                    CommunityChannel.objects.create(
                        school=school, section=sec, name=f"{sec} Class Community",
                        description=f"Moderated discussion channel for {sec}. No external access.",
                    )

            # Assign subjects & teachers (ensure teacher1 covers Grade 10-A and Grade 9-A)
            class_subjects = []
            sec_10a = next(s for s in sections if s.class_level.order == 10 and s.name == "A")
            sec_9a = next(s for s in sections if s.class_level.order == 9 and s.name == "A")
            for sec in sections:
                sec_subjs = subjects[:6] if sec.class_level.order >= 6 else [subjects[0], subjects[4], subjects[5], subjects[8], subjects[9]]
                for idx, subj in enumerate(sec_subjs):
                    if sec in (sec_10a, sec_9a) and subj.code == "MATH":
                        t = teachers[0]
                    else:
                        t = teachers[(sec.class_level.order + idx * 7) % 50]
                    class_subjects.append(ClassSubject(school=school, section=sec, subject=subj, teacher=t, periods_per_week=5 if idx == 0 else 4))
            ClassSubject.objects.bulk_create(class_subjects)

            # 8. Students: EXACTLY 900 students (36 sections x 25 students = 900)
            student1_user = User.objects.create(
                email="student1@greenfield.demo", first_name="Aarav", last_name="Sharma",
                role=User.Role.STUDENT, school=school, password=pw_hash, phone="+91-98452-00001",
            )
            parent1_user = User.objects.create(
                email="parent1@greenfield.demo", first_name="Suresh", last_name="Sharma",
                role=User.Role.PARENT, school=school, password=pw_hash, phone="+91-98453-00001",
            )
            parent1 = ParentProfile.objects.create(
                school=school, user=parent1_user, occupation="Software Architect", relation_default="Father", address="18 Lakeview Colony, Bengaluru"
            )

            students_to_create = []
            code_counter = 1
            demo_student_1_code = None
            demo_student_2_code = None

            # Put Grade 10-A first student as demo student1 for instant teacher1/parent1/student1 overlap!
            ordered_sections = [sec_10a] + [s for s in sections if s != sec_10a]
            for sec in ordered_sections:
                for roll in range(1, 26):
                    s_code = f"GPA-{code_counter:04d}"
                    is_demo_1 = (sec == sec_10a and roll == 1)
                    is_demo_2 = (sec == sec_9a and roll == 1)
                    fn = "Aarav" if is_demo_1 else ("Ananya" if is_demo_2 else rng.choice(FIRST_NAMES))
                    ln = "Sharma" if (is_demo_1 or is_demo_2) else rng.choice(LAST_NAMES)
                    if is_demo_1:
                        demo_student_1_code = s_code
                    if is_demo_2:
                        demo_student_2_code = s_code
                    birth_year = 2026 - (5 + sec.class_level.order)
                    students_to_create.append(Student(
                        school=school,
                        user=student1_user if is_demo_1 else None,
                        student_code=s_code,
                        full_name=f"{fn} {ln}",
                        date_of_birth=date(birth_year, rng.randint(1, 12), rng.randint(1, 28)),
                        gender=rng.choice(["MALE", "FEMALE"]),
                        section=sec,
                        roll_number=roll,
                        parent_name="Suresh Sharma" if (is_demo_1 or is_demo_2) else f"{rng.choice(FIRST_NAMES)} {ln}",
                        parent_phone="+91-98453-00001" if (is_demo_1 or is_demo_2) else f"+91-98453-{code_counter:05d}",
                        parent_email="parent1@greenfield.demo" if (is_demo_1 or is_demo_2) else f"parent.{s_code.lower()}@greenfield.demo",
                        contact_email="student1@greenfield.demo" if is_demo_1 else f"{s_code.lower()}@greenfield.demo",
                        admission_date=date(2024 - (sec.class_level.order % 4), 6, 10),
                        address=f"{rng.randint(1, 120)} Green Park Road, Bengaluru",
                        emergency_contact=f"+91-98453-{code_counter:05d}",
                        blood_group=rng.choice(["A+", "B+", "O+", "AB+", "O-"]),
                        status=Student.Status.ACTIVE,
                    ))
                    code_counter += 1

            Student.objects.bulk_create(students_to_create, batch_size=500)
            all_students = list(Student.objects.filter(school=school).select_related("section__class_level"))
            demo_student_1 = next(s for s in all_students if s.student_code == demo_student_1_code)
            demo_student_2 = next(s for s in all_students if s.student_code == demo_student_2_code)

            ParentStudentLink.objects.create(school=school, parent=parent1, student=demo_student_1, relationship="Father", is_primary=True)
            ParentStudentLink.objects.create(school=school, parent=parent1, student=demo_student_2, relationship="Father", is_primary=True)

            StudentClassHistory.objects.bulk_create([
                StudentClassHistory(school=school, student=s, from_section=None, to_section=s.section, effective_date=s.admission_date or date(2025, 6, 1), reason="Initial Admission", changed_by=admin_user)
                for s in all_students
            ], batch_size=500)

            # 9. Transport: 8 Buses, 8 Drivers, 8 Routes, 32 Stops
            base_lat, base_lng = 12.9716, 77.5946
            drivers, buses, routes = [], [], []
            route_names = [
                "North Indiranagar Loop", "Koramangala Express", "Whitefield Tech Corridor",
                "Jayanagar Heritage Route", "HSR Layout Line", "Hebbal Lake Route",
                "Electronic City Shuttle", "Malleshwaram Central",
            ]
            for i in range(1, 9):
                du = User.objects.create(
                    email=f"driver{i}@greenfield.demo",
                    first_name="Mahesh" if i == 1 else rng.choice(FIRST_NAMES),
                    last_name="Gowda" if i == 1 else rng.choice(LAST_NAMES),
                    role=User.Role.DRIVER, school=school, password=pw_hash, phone=f"+91-98454-0000{i}",
                )
                dp = DriverProfile.objects.create(
                    school=school, user=du, license_number=f"KA01-DRV-{2020+i}-0{i}",
                    license_expiry=date(2030, 12, 31), badge_number=f"BDG-{i:02d}", emergency_contact=f"+91-98454-9990{i}"
                )
                drivers.append(dp)
                bus = Bus.objects.create(
                    school=school, bus_number=f"BUS-{i:02d}", registration_plate=f"KA-01-SC-{4000+i}",
                    capacity=45, model_name="Tata Starbus Ultra", driver=dp, gps_device_id=f"GPS-DEV-{i:02d}", status="ACTIVE"
                )
                buses.append(bus)
                rt = Route.objects.create(
                    school=school, name=route_names[i - 1], code=f"RT-{i:02d}", bus=bus,
                    start_point=f"{route_names[i-1].split()[0]} Hub", end_point="Greenfield Campus",
                    distance_km=Decimal(str(8 + i * 1.5)), morning_start_time=time(7, 15), afternoon_start_time=time(15, 30),
                )
                routes.append(rt)
                for seq in range(1, 5):
                    RouteStop.objects.create(
                        school=school, route=rt, name=f"{rt.name.split()[0]} Stop {seq}",
                        sequence=seq,
                        latitude=Decimal(str(round(base_lat + (i - 4) * 0.012 + seq * 0.006, 6))),
                        longitude=Decimal(str(round(base_lng + (i - 4) * 0.011 + seq * 0.005, 6))),
                        estimated_pickup_time=time(7 + (15 + seq * 8) // 60, (15 + seq * 8) % 60),
                        estimated_drop_time=time(15 + (35 + seq * 8) // 60, (35 + seq * 8) % 60),
                    )

            # Assign demo student 1 & 2 and ~200 students to buses
            first_stop = routes[0].stops.first()
            StudentTransportAssignment.objects.create(school=school, student=demo_student_1, route=routes[0], bus=buses[0], stop=first_stop)
            StudentTransportAssignment.objects.create(school=school, student=demo_student_2, route=routes[0], bus=buses[0], stop=first_stop)
            t_assigns = []
            for idx, st in enumerate(all_students[:240]):
                if st.id in (demo_student_1.id, demo_student_2.id):
                    continue
                b_idx = idx % 8
                stop = routes[b_idx].stops.all()[idx % 4]
                t_assigns.append(StudentTransportAssignment(school=school, student=st, route=routes[b_idx], bus=buses[b_idx], stop=stop))
            StudentTransportAssignment.objects.bulk_create(t_assigns)

            # Active demo bus trips with clearly labeled SIMULATED_TEST coordinates
            for b_idx in range(3):
                bt = BusTrip.objects.create(
                    school=school, bus=buses[b_idx], route=routes[b_idx], driver=drivers[b_idx],
                    shift=BusTrip.Shift.MORNING_PICKUP, status=BusTrip.Status.ACTIVE,
                    notes="Demo seeded trip (simulated coordinates)",
                )
                stop_mid = routes[b_idx].stops.all()[1]
                GPSLocation.objects.create(
                    school=school, bus=buses[b_idx], bus_trip=bt,
                    latitude=stop_mid.latitude, longitude=stop_mid.longitude,
                    speed_kmh=Decimal("28.5"), accuracy_meters=Decimal("12.0"),
                    source=GPSLocation.Source.SIMULATED_TEST,
                    recorded_at=timezone.now() - timedelta(seconds=35),
                )

            # 10. Attendance: 14 school days across all 900 students (12,600 records via bulk_create!)
            school_days = []
            cur = date.today()
            while len(school_days) < 14:
                if cur.weekday() < 5:
                    school_days.append(cur)
                cur -= timedelta(days=1)
            school_days.sort()

            att_batch = []
            t1_user = teachers[0].user
            for d_idx, d in enumerate(school_days):
                for st in all_students:
                    r = rng.random()
                    if r < 0.89:
                        status_val = "PRESENT"
                    elif r < 0.94:
                        status_val = "LATE"
                    else:
                        status_val = "ABSENT"
                    att_batch.append(AttendanceRecord(
                        school=school, student=st, section=st.section, date=d,
                        status=status_val, marked_by=t1_user, updated_by=t1_user,
                    ))
            AttendanceRecord.objects.bulk_create(att_batch, batch_size=2500)

            # 11. Timetable, Homework, Syllabus, Targets, Exams & Marks
            tt_batch = []
            for sec in [sec_10a, sec_9a]:
                for day in range(5):
                    for period in range(1, 6):
                        subj = subjects[(day + period) % 6]
                        tt_batch.append(TimetableEntry(
                            school=school, section=sec, subject=subj, teacher=teachers[(period + day) % 10],
                            day_of_week=day, period_number=period,
                            start_time=time(8 + period - 1, 30), end_time=time(9 + period - 1, 15),
                            room=sec.room_number,
                        ))
            TimetableEntry.objects.bulk_create(tt_batch)

            for sec in [sec_10a, sec_9a]:
                for i in range(3):
                    Homework.objects.create(
                        school=school, section=sec, subject=subjects[i], teacher=teachers[0],
                        title=f"{subjects[i].name} Practice Sheet #{i+1}",
                        description=f"Complete exercises 1 to 10 from Chapter {i+2} and upload your solution.",
                        due_date=date.today() + timedelta(days=2 + i * 2),
                        kind="HOMEWORK" if i % 2 == 0 else "ASSIGNMENT", max_points=25,
                    )
                for i in range(4):
                    SyllabusItem.objects.create(
                        school=school, section=sec, subject=subjects[i],
                        unit_title=f"Unit {i+1}: Core Concepts of {subjects[i].name}",
                        target_date=date.today() + timedelta(days=10 * (i + 1)),
                        completion_percent=100 if i == 0 else (65 if i == 1 else 25),
                        status="COMPLETED" if i == 0 else ("IN_PROGRESS" if i == 1 else "NOT_STARTED"),
                    )
                AcademicTarget.objects.create(
                    school=school, section=sec, subject=subjects[0], title="Complete Quadratic Equations Module",
                    horizon="WEEKLY", period_start=date.today() - timedelta(days=2), period_end=date.today() + timedelta(days=5),
                    target_metric="100% worksheet submission", progress_percent=72, created_by=t1_user,
                )

            midterm = Examination.objects.create(
                school=school, name="Mid-Term Assessment 2026", term="Term 1", academic_year=ay,
                start_date=date(2026, 9, 14), end_date=date(2026, 9, 25), is_published=True,
                description="Comprehensive mid-term evaluation across core subjects.",
            )
            Examination.objects.create(
                school=school, name="Final Annual Examination 2027", term="Term 2", academic_year=ay,
                start_date=date(2027, 3, 10), end_date=date(2027, 3, 24), is_published=False,
                description="Annual summative examination for Grades 1–12.",
            )
            mark_batch = []
            # Create marks for Grade 9, 10, 11, 12 A-sections (100+ students) for rich analytics
            sample_secs = [s for s in sections if s.name == "A" and s.class_level.order >= 6]
            for sec in sample_secs:
                sec_students = [s for s in all_students if s.section_id == sec.id]
                for subj in subjects[:5]:
                    es = ExamSubject.objects.create(
                        school=school, examination=midterm, section=sec, subject=subj,
                        exam_date=date(2026, 9, 15), max_marks=Decimal("100"), pass_marks=Decimal("35"),
                    )
                    for st in sec_students:
                        score = Decimal(str(round(rng.uniform(52, 98), 1)))
                        mark_batch.append(Mark(
                            school=school, exam_subject=es, student=st, marks_obtained=score,
                            is_absent=False, remarks="Good progress" if score >= 75 else "Needs revision", entered_by=t1_user,
                        ))
            Mark.objects.bulk_create(mark_batch, batch_size=1000)

            # 12. Fees: Structures, Discounts, 900 StudentFees, Installments, Sandbox Payments
            tuition_jun = FeeStructure.objects.create(school=school, name="Quarterly Tuition — Primary", amount=Decimal("12000.00"), frequency="QUARTERLY")
            tuition_sen = FeeStructure.objects.create(school=school, name="Quarterly Tuition — Secondary", amount=Decimal("18500.00"), frequency="QUARTERLY")
            sibling_disc = FeeDiscount.objects.create(school=school, name="Sibling Concession (10%)", discount_type="PERCENT", value=Decimal("10.00"), reason="Second enrolled child")
            merit_disc = FeeDiscount.objects.create(school=school, name="Merit Scholarship", discount_type="FIXED", value=Decimal("2500.00"), reason="Top 5% academic rank")

            fee_batch = []
            for idx, st in enumerate(all_students):
                fs = tuition_sen if st.section.class_level.order >= 9 else tuition_jun
                disc = sibling_disc if st.id == demo_student_2.id else (merit_disc if idx % 20 == 0 else None)
                base = fs.amount
                disc_amt = (base * disc.value / 100).quantize(Decimal("0.01")) if (disc and disc.discount_type == "PERCENT") else (disc.value if disc else Decimal("0.00"))
                net = base - disc_amt
                due = date.today() + timedelta(days=15) if idx % 4 != 0 else date.today() - timedelta(days=10)
                if idx % 10 < 6:
                    paid, st_status = net, "PAID"
                elif idx % 10 < 8:
                    paid, st_status = (net / 2).quantize(Decimal("0.01")), "PARTIAL"
                else:
                    paid, st_status = Decimal("0.00"), ("OVERDUE" if due < date.today() else "PENDING")
                fee_batch.append(StudentFee(
                    school=school, student=st, fee_structure=fs,
                    title=f"Q3 Tuition Fee (2026-27)", base_amount=base, discount=disc,
                    discount_amount=disc_amt, net_amount=net, paid_amount=paid, due_date=due, status=st_status,
                ))
            StudentFee.objects.bulk_create(fee_batch, batch_size=500)

            created_fees = list(StudentFee.objects.filter(school=school).select_related("student"))
            inst_batch, pay_batch = [], []
            for i, sf in enumerate(created_fees):
                half = (sf.net_amount / 2).quantize(Decimal("0.01"))
                inst_batch.append(FeeInstallment(school=school, student_fee=sf, installment_number=1, amount=half, due_date=sf.due_date - timedelta(days=30), is_paid=(sf.paid_amount >= half)))
                inst_batch.append(FeeInstallment(school=school, student_fee=sf, installment_number=2, amount=sf.net_amount - half, due_date=sf.due_date, is_paid=(sf.paid_amount >= sf.net_amount)))
                if sf.paid_amount > 0:
                    days_back = rng.randint(5, 130)
                    pay_batch.append(Payment(
                        school=school, student_fee=sf, student=sf.student,
                        receipt_number=f"RCP-GPA-{i+1:05d}", amount=sf.paid_amount,
                        mode=rng.choice(["UPI_SANDBOX", "BANK_TRANSFER", "CARD_SANDBOX", "CASH"]),
                        gateway_mode="SANDBOX", gateway_reference=f"SBX-DEMO-{i+1:05d}",
                        status="SUCCESS", paid_at=timezone.now() - timedelta(days=days_back),
                        recorded_by=accountant_user, remarks="Fictional seeded sandbox receipt",
                    ))
            FeeInstallment.objects.bulk_create(inst_batch, batch_size=1000)
            Payment.objects.bulk_create(pay_batch, batch_size=1000)

            # 13. Notices, Events, Complaints, Polls, Community Messages
            Notice.objects.create(
                school=school, title="Winter Break & School Reopening Notice",
                content="Greenfield Public Academy will reopen for the Spring Term on Monday, January 4, 2027 at 8:15 AM sharp.",
                audience="SCHOOL", priority="HIGH", created_by=principal_user, approved_by=principal_user, is_approved=True, is_published=True,
            )
            Notice.objects.create(
                school=school, title="Grade 10-A Mathematics Revision Clinic",
                content="Extra problem-solving session this Friday at 2:30 PM in Room 1001. Bring your mid-term scripts.",
                audience="CLASS", target_section=sec_10a, priority="NORMAL", created_by=t1_user, approved_by=t1_user, is_approved=True, is_published=True,
            )
            Notice.objects.create(
                school=school, title="Annual Science Fair Registration Open",
                content="Parents and students from Grades 6–12 may register team prototypes before January 18, 2027.",
                audience="PARENTS", priority="NORMAL", created_by=admin_user, approved_by=principal_user, is_approved=True, is_published=True,
            )

            SchoolEvent.objects.create(school=school, title="Spring Term Reopening Assembly", category="Academic", description="Welcome assembly in main courtyard.", start_date=timezone.now() + timedelta(days=7), location="Main Courtyard", created_by=principal_user)
            SchoolEvent.objects.create(school=school, title="Annual Science & Robotics Expo", category="STEM", description="Student innovation showcase.", start_date=timezone.now() + timedelta(days=24), location="Auditorium Hall", created_by=admin_user)
            SchoolEvent.objects.create(school=school, title="Parent-Teacher Conference (Term 1)", category="Community", description="Individual progress meetings.", start_date=timezone.now() + timedelta(days=35), location="Classrooms Wing B", created_by=principal_user)

            c1 = Complaint.objects.create(
                school=school, title="Bus RT-01 slight morning delay near Indiranagar Metro",
                category="TRANSPORT", description="Bus arrived 12 minutes late on Tuesday and Wednesday morning.",
                priority="MEDIUM", status="ASSIGNED", submitted_by=parent1_user, assigned_to=admin_user,
            )
            ComplaintStatusHistory.objects.create(school=school, complaint=c1, old_status="", new_status="SUBMITTED", changed_by=parent1_user, note="Submitted by parent")
            ComplaintStatusHistory.objects.create(school=school, complaint=c1, old_status="SUBMITTED", new_status="ASSIGNED", changed_by=principal_user, note="Assigned to Transport Desk")
            ComplaintComment.objects.create(school=school, complaint=c1, author=admin_user, body="We have adjusted the departure buffer by 10 minutes starting Monday.")

            Complaint.objects.create(
                school=school, title="Projector bulb dim in Room 901",
                category="FACILITY", description="Hard to read slides from the back row during science class.",
                priority="LOW", status="UNDER_REVIEW", submitted_by=t1_user,
            )

            poll1 = Poll.objects.create(
                school=school, question="Preferred timing for Annual Sports Day?",
                description="School-wide parent and staff survey.", scope="SCHOOL",
                start_date=timezone.now() - timedelta(days=2), end_date=timezone.now() + timedelta(days=14), created_by=principal_user,
            )
            o1 = PollOption.objects.create(school=school, poll=poll1, text="Saturday Morning (8:00 AM)", order=0)
            PollOption.objects.create(school=school, poll=poll1, text="Friday Afternoon (1:30 PM)", order=1)
            PollOption.objects.create(school=school, poll=poll1, text="Sunday Morning (8:30 AM)", order=2)
            PollVote.objects.create(school=school, poll=poll1, option=o1, voter=t1_user)

            poll2 = Poll.objects.create(
                school=school, question="Grade 10-A: Topic focus for Friday revision?",
                scope="CLASS", target_section=sec_10a,
                start_date=timezone.now() - timedelta(days=1), end_date=timezone.now() + timedelta(days=7), created_by=t1_user,
            )
            PollOption.objects.create(school=school, poll=poll2, text="Trigonometry Proofs", order=0)
            PollOption.objects.create(school=school, poll=poll2, text="Quadratic Equations", order=1)

            ch_10a = CommunityChannel.objects.get(section=sec_10a)
            CommunityMessage.objects.create(school=school, channel=ch_10a, author=t1_user, body="Welcome to Grade 10-A! Please post homework questions here respectfully.")
            CommunityMessage.objects.create(school=school, channel=ch_10a, author=student1_user, body="Ma'am, should we complete Q1–Q10 or only even numbers on the practice sheet?")

            # 14. Field Trip & separate 3-stage Trip Attendance
            ft = SchoolTrip.objects.create(
                school=school, title="Visvesvaraya Industrial & Technological Museum Visit",
                destination="Kasturba Road, Bengaluru",
                description="Hands-on physics and engineering excursion for Grade 10-A.",
                departure_time=timezone.now() + timedelta(days=10), return_time=timezone.now() + timedelta(days=10, hours=6),
                bus=buses[0], lead_teacher=teachers[0], status="APPROVED", created_by=t1_user, approved_by=principal_user,
            )
            sec10_students = [s for s in all_students if s.section_id == sec_10a.id][:15]
            for st in sec10_students:
                TripParticipant.objects.create(school=school, trip=ft, student=st, parent_consent=True)
                TripAttendance.objects.create(school=school, trip=ft, student=st, stage="DEPARTURE", status="PRESENT", marked_by=t1_user)

            # 15. AI Knowledge Base Documents
            kb_docs = [
                ("Academic Calendar & Reopening Policy 2026-27", "CALENDAR",
                 "Greenfield Public Academy reopens after winter break on Monday, January 4, 2027. Term 2 classes conclude April 22, 2027. Final Annual Examinations run from March 10 to March 24, 2027. School hours are 8:15 AM to 2:45 PM Monday through Friday."),
                ("Fee Payment & Refund Policy", "FEES",
                 "Quarterly tuition fees are due on the 15th of the first month of each quarter. Sibling concession offers a 10% discount on tuition for the second child. Online payments in the demo environment run strictly in Sandbox Mode with zero real charges. Refunds require written Principal approval."),
                ("School Transport & GPS Safety Guidelines", "TRANSPORT",
                 "School buses operate on 8 approved routes. Drivers share GPS location strictly while an authorized trip is ACTIVE; location sharing automatically stops once the trip ends. Parents can view only their linked child's assigned bus."),
                ("Attendance & Leave Policy", "POLICY",
                 "Students are expected to maintain at least 75% attendance. Duplicate attendance records for the same student, class, and date are blocked by the system. Any corrections after submission require a teacher request approved by Principal or Admin."),
            ]
            for title, cat, content in kb_docs:
                doc = KnowledgeDocument.objects.create(school=school, title=title, category=cat, content=content, is_approved=True, uploaded_by=principal_user)
                chunk_document(doc)

            # 16. Public Website Config & Gallery
            SchoolWebsiteConfig.objects.create(
                school=school,
                hero_headline="Nurturing Curious Minds at Greenfield Public Academy",
                hero_subheadline="A fictional multi-tenant K-12 campus powered by SchoolOS — showcasing live academics, transport safety, and transparent communication.",
                about_text="Founded in 2012 (fictional demo campus), Greenfield Public Academy serves 900 students with 50 dedicated educators across Grades 1–12.",
                principal_message="Welcome to our connected campus. SchoolOS brings parents, teachers, students, and staff onto one secure, real-time platform.",
                admissions_text="Admissions inquiries for Academic Year 2026-27 are open for Grades 1–11. Submit your inquiry below and our registrar will contact you.",
                academics_highlights=[
                    {"title": "STEM & Robotics Lab", "desc": "Project-based engineering starting in Grade 6."},
                    {"title": "Balanced Sports & Arts", "desc": "Athletics, music, and visual arts every week."},
                    {"title": "Transparent Assessment", "desc": "Digital marks, report cards, and weekly targets."},
                ],
                contact_email="info@greenfield.demo",
                contact_phone="+91-80-4100-2200",
            )
            GalleryItem.objects.create(school=school, title="Innovation Science Fair 2026", category="STEM", caption="Grade 10 robotics showcase (fictional entry).", is_published=True)
            GalleryItem.objects.create(school=school, title="Annual Athletics Meet", category="Sports", caption="Track and field finals.", is_published=True)
            AdmissionInquiry.objects.create(
                school=school, student_name="Kian Verma", applying_for_class="Grade 5",
                parent_name="Neha Verma", parent_email="neha.verma@example.demo", parent_phone="+91-98455-12345",
                message="Interested in school tour and transport route availability.", status="NEW",
            )

            # Welcome notifications
            for u in [principal_user, admin_user, accountant_user, t1_user, parent1_user, student1_user]:
                Notification.objects.create(
                    school=school, recipient=u, title="Welcome to SchoolOS (Demo Mode)",
                    message="All data in Greenfield Public Academy is 100% fictional for evaluation.", category="SYSTEM",
                )

            # 17. Second Tenant School: Oakridge International (for strict isolation testing!)
            oak = School.objects.create(
                name="Oakridge International School",
                slug="oakridge",
                code="OAK",
                email="office@oakridge.demo",
                city="Pune",
                state="Maharashtra",
                currency="INR",
                subscription_plan=starter,
                is_demo=True,
            )
            User.objects.create(
                email="principal@oakridge.demo", first_name="Meera", last_name="Desai",
                role=User.Role.PRINCIPAL, school=oak, password=pw_hash,
            )
            oak_cls = ClassLevel.objects.create(school=oak, name="Grade 10", order=10)
            oak_sec = Section.objects.create(school=oak, class_level=oak_cls, name="A", room_number="201")
            Student.objects.create(school=oak, student_code="OAK-0001", full_name="Oakridge Confidential Student", section=oak_sec, roll_number=1)
            SchoolWebsiteConfig.objects.create(school=oak, hero_headline="Oakridge International School (Tenant B)")

        self.stdout.write(self.style.SUCCESS(
            f"Seeded Greenfield Public Academy: {Student.objects.filter(school=school).count()} students, "
            f"{TeacherProfile.objects.filter(school=school).count()} teachers, "
            f"{StaffProfile.objects.filter(school=school).count()} staff, "
            f"{AttendanceRecord.objects.filter(school=school).count()} attendance records, "
            f"{Payment.objects.filter(school=school).count()} payments, "
            f"{Bus.objects.filter(school=school).count()} buses, plus Oakridge tenant."
        ))
