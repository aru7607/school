# SchoolOS API & Architecture Reference

Interactive OpenAPI 3 documentation is served live by `drf-spectacular`:
- Swagger UI: `http://localhost:8000/api/docs/`
- ReDoc: `http://localhost:8000/api/redoc/`
- OpenAPI Schema JSON: `http://localhost:8000/api/schema/`

## REST Endpoint Groups (`/api/v1/`)
| Prefix | Description |
| --- | --- |
| `/core/` | Health check, schools (multi-tenant), plans, integrations status, audit logs, privacy requests, delivery logs, JSON backup export |
| `/auth/` | JWT login, refresh, logout (blacklist), me, change-password, forgot/reset password, demo-credentials, teachers, staff, parents |
| `/academics/` | Academic years, classes, sections, subjects, class-subjects, students (+ transfer, history, export), timetable, homework, submissions, examinations, exam-subjects, marks (+ bulk-upload, report-card), syllabus, targets, import-jobs (+ preview, commit, error-report) |
| `/attendance/` | Attendance records (+ mark-bulk, sync-offline, summary, export), correction requests (+ review) |
| `/fees/` | Fee structures, discounts, student fees (+ record-payment, report, export), payments (+ receipt) |
| `/comms/` | Notices (+ approve), notifications (+ mark-read, mark-all-read), events, complaints (+ update-status, comment), polls (+ vote), community-channels, community-messages (+ moderate-delete, report), message-reports |
| `/ai/` | RAG query (`/ask/`), knowledge documents, usage logs, approval requests (+ review) |
| `/transport/` | Drivers, buses (+ history), routes, stops, assignments, bus-trips (+ start-trip, end-trip, update-status, ping-gps, emergency), emergencies, school-trips (+ approve, add-participants, mark-stage-attendance) |
| `/website/` | Public school site (`/public/<slug>/`), public inquiry (`/public/<slug>/inquire/`), CMS config (`/cms/`), gallery, inquiries |
| `/analytics/` | Role-specific PostgreSQL-aggregated dashboard (`/dashboard/`) |

## WebSocket Streams (`/ws/`)
All connections authenticate via `?token=<JWT_ACCESS_TOKEN>` and enforce tenant & role checks before joining channel groups:
- `/ws/notifications/` — live school notices & emergency notifications
- `/ws/transport/bus/<bus_id>/` — live duty-only GPS location updates & emergency alerts (restricted to management, assigned driver, linked parents/students)
- `/ws/community/<channel_id>/` — live moderated class discussion updates (restricted to assigned teachers, enrolled students, management)
