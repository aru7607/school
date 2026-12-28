# SchoolOS — Multi-Tenant School Management SaaS Platform

SchoolOS is a functional, full-stack, multi-tenant MVP connecting **Super Admin, Principal, Administrator, Accountant, Teachers, Students, Parents, and Transport Drivers** on one centralized backend with strict `school_id` tenant isolation and backend RBAC enforcement.

> **Fictional Demo Notice:** All seeded school records (`Greenfield Public Academy` — 900 students, 50 teachers, 20 staff, 8 buses/routes; and `Oakridge International School` — second isolated tenant) are **100% fictional**. External providers (Email, SMS, WhatsApp, Payment Gateway, S3 Object Storage, External LLM) run behind explicit adapter interfaces and clearly display **Mock / Sandbox** status until real credentials are provided via `.env`.

## Stack
- **Frontend:** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, Recharts, Leaflet + OpenStreetMap
- **Backend:** Python 3.12, Django 5.1, Django REST Framework, SimpleJWT (rotation + blacklist), Django Channels (WebSockets via Daphne), `drf-spectacular` (OpenAPI 3 / Swagger)
- **Database & Broker:** PostgreSQL 16, Redis 7
- **Containerization:** Docker Compose (`docker-compose.yml`)

## Quick Start (Local Development)

1. **Copy environment template:**
   ```bash
   cp .env.example .env
   ```
2. **Start PostgreSQL 16 & Redis 7:**
   ```bash
   docker compose up -d db redis
   ```
3. **Setup & run Django ASGI backend:**
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   python manage.py migrate
   python manage.py seed_demo
   daphne -b 0.0.0.0 -p 8000 config.asgi:application
   ```
   - Swagger UI: `http://localhost:8000/api/docs/`
   - ReDoc: `http://localhost:8000/api/redoc/`
   - Health check: `http://localhost:8000/api/v1/core/health/`
4. **Setup & run Next.js frontend:**
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   - App: `http://localhost:3000`
   - Public School Website: `http://localhost:3000/site/greenfield`

## Full Docker Compose Deployment
```bash
cp .env.example .env
# Edit DJANGO_SECRET_KEY, POSTGRES_PASSWORD, DJANGO_DEBUG=False, and external keys
docker compose up --build -d
docker compose exec backend python manage.py seed_demo
```

## Fictional Demo Accounts (`Password@123`)
| Role | Email | School |
| --- | --- | --- |
| Super Admin | `superadmin@schoolos.demo` | All Schools |
| Principal | `principal@greenfield.demo` | Greenfield Public Academy |
| Administrator | `admin@greenfield.demo` | Greenfield Public Academy |
| Accountant | `accountant@greenfield.demo` | Greenfield Public Academy |
| Teacher (10-A / 9-A) | `teacher1@greenfield.demo` | Greenfield Public Academy |
| Parent (2 linked kids) | `parent1@greenfield.demo` | Greenfield Public Academy |
| Student (10-A) | `student1@greenfield.demo` | Greenfield Public Academy |
| Transport Driver (BUS-01) | `driver1@greenfield.demo` | Greenfield Public Academy |
| Tenant B Principal (Isolation Test) | `principal@oakridge.demo` | Oakridge International |

## Automated Testing
```bash
cd backend
source .venv/bin/activate
pytest -v
```
Tests verify JWT login, strict cross-school isolation, RBAC denials, student transfers, CSV/Excel import preview/duplicate-detection/error reports, attendance duplicate rejection, offline sync conflict detection, parent child-only visibility, fee sandbox payments, marks/report cards, notices, poll duplicate-vote blocking, complaints lifecycle, community safety filtering & moderation, AI RAG citations/zero-hallucination refusal/approval queue, duty-gated GPS tracking, separate 3-stage trip attendance, and public school site + admissions inquiry.

## External Integrations Requiring Production Keys
See `.env.example` and the in-app **Settings → Integrations** screen:
- **Email / SMS / WhatsApp:** Currently use labeled mock adapters recording to `NotificationDeliveryLog`. Set `EMAIL_PROVIDER`, `SMS_PROVIDER`, `WHATSAPP_PROVIDER` and corresponding credentials for live delivery.
- **Payment Gateway:** Currently runs in `sandbox` mode (no real money charged, zero card data stored). Configure `PAYMENT_GATEWAY_MODE` and keys for Razorpay/Stripe live integration.
- **AI LLM:** Currently runs in grounded extractive RAG mode (zero-hallucination, source-cited). Set `AI_PROVIDER=openai` and `AI_API_KEY` to enable LLM synthesis.
- **Object Storage:** Defaults to local filesystem media (`backend/media/`). Set `STORAGE_BACKEND=s3` + `AWS_*` env vars for S3/MinIO.
- **Maps:** OpenStreetMap via Leaflet works out-of-the-box with zero API key. Optional `NEXT_PUBLIC_MAP_PROVIDER=mapbox|google`.

## Known Incomplete / Future Enhancements (Honest Disclosure)
- Real third-party payment webhook signature verification & live checkout SDK buttons are scaffolded behind env flags, not live without merchant credentials.
- Automated email/SMS/WhatsApp delivery dispatches are recorded in `NotificationDeliveryLog` mock mode until SMTP/Twilio/Meta tokens are configured.
- Multi-page CMS sub-routes (separate `/about`, `/gallery` pages) currently render as anchored sections inside `/site/[slug]`.
- Offline attendance drafts persist in `localStorage`; full Service Worker background sync can be added for installed PWAs.
- Semantic vector embeddings (`pgvector`) can replace lexical keyword chunk ranking inside `apps/ai_assistant/rag.py` for larger document corpora.
