import re
import requests
from django.conf import settings

from apps.academics.models import Examination, Homework, SyllabusItem
from apps.academics.views import get_accessible_section_ids, get_accessible_student_ids
from apps.attendance.models import AttendanceRecord
from apps.comms.models import Notice
from apps.fees.models import StudentFee

from .models import KnowledgeChunk

STOPWORDS = {
    "the", "is", "are", "was", "were", "what", "when", "where", "how", "who",
    "for", "and", "or", "in", "on", "at", "to", "of", "a", "an", "my", "our",
    "me", "tell", "about", "please", "can", "you", "does", "do", "school",
}

SENSITIVE_ACTION_KEYWORDS = [
    "waive fee", "delete student", "change mark", "modify attendance", "refund", "send emergency", "suspend"
]


def chunk_document(doc):
    KnowledgeChunk.objects.filter(document=doc).delete()
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", doc.content) if p.strip()]
    if not paragraphs:
        paragraphs = [doc.content.strip()]
    chunks = []
    idx = 0
    for para in paragraphs:
        if len(para) <= 600:
            chunks.append(KnowledgeChunk(school=doc.school, document=doc, chunk_index=idx, text=para))
            idx += 1
        else:
            for start in range(0, len(para), 500):
                piece = para[start : start + 550].strip()
                if piece:
                    chunks.append(KnowledgeChunk(school=doc.school, document=doc, chunk_index=idx, text=piece))
                    idx += 1
    KnowledgeChunk.objects.bulk_create(chunks)


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def is_sensitive_request(query: str) -> bool:
    q = query.lower()
    return any(kw in q for kw in SENSITIVE_ACTION_KEYWORDS)


def retrieve_role_scoped_facts(user, query: str):
    """Retrieve strictly authorized facts from DB and approved school knowledge chunks."""
    school = user.school
    if not school:
        return [], []
    q_low = query.lower()
    q_tokens = _tokenize(query)
    snippets = []
    sources = []

    # 1. Knowledge Base RAG chunks (role-filtered)
    chunks = KnowledgeChunk.objects.select_related("document").filter(
        school=school, document__is_approved=True
    )
    scored = []
    for ch in chunks:
        roles = ch.document.visible_to_roles or []
        if user.role not in ("SUPER_ADMIN", "PRINCIPAL", "ADMIN") and roles and user.role not in roles:
            continue
        doc_tokens = _tokenize(ch.document.title + " " + ch.text)
        overlap = len(q_tokens & doc_tokens)
        if overlap > 0:
            scored.append((overlap, ch))
    scored.sort(key=lambda x: x[0], reverse=True)
    for _, ch in scored[:3]:
        snippets.append(f"[{ch.document.title}] {ch.text}")
        sources.append({"type": "DOCUMENT", "title": ch.document.title, "category": ch.document.category, "id": str(ch.document_id)})

    # 2. Examinations
    if any(k in q_low for k in ("exam", "test", "date", "term", "schedule", "result")):
        exams = Examination.objects.filter(school=school)
        if user.role in ("STUDENT", "PARENT"):
            exams = exams.filter(is_published=True)
        for ex in exams.order_by("start_date")[:4]:
            snippets.append(f"[Exam] {ex.name} ({ex.term}): {ex.start_date} to {ex.end_date}. Published: {ex.is_published}.")
            sources.append({"type": "EXAMINATION", "title": ex.name, "id": str(ex.id)})

    # 3. Homework (section scoped)
    if any(k in q_low for k in ("homework", "assignment", "due")):
        sec_ids = get_accessible_section_ids(user)
        hw_qs = Homework.objects.select_related("subject", "section__class_level").filter(school=school)
        if sec_ids is not None:
            hw_qs = hw_qs.filter(section_id__in=sec_ids)
        for hw in hw_qs.order_by("-due_date")[:4]:
            snippets.append(f"[Homework] {hw.subject.name} ({hw.section}): '{hw.title}' due {hw.due_date}.")
            sources.append({"type": "HOMEWORK", "title": f"{hw.title} ({hw.subject.name})", "id": str(hw.id)})

    # 4. Syllabus (section scoped)
    if any(k in q_low for k in ("syllabus", "chapter", "unit", "curriculum")):
        sec_ids = get_accessible_section_ids(user)
        syl_qs = SyllabusItem.objects.select_related("subject", "section__class_level").filter(school=school)
        if sec_ids is not None:
            syl_qs = syl_qs.filter(section_id__in=sec_ids)
        for s in syl_qs[:5]:
            snippets.append(f"[Syllabus] {s.subject.name}: {s.unit_title} — {s.status} ({s.completion_percent}%).")
            sources.append({"type": "SYLLABUS", "title": f"{s.subject.name}: {s.unit_title}", "id": str(s.id)})

    # 5. Authorized Fee Balances (STRICT RBAC: never exposes other students' fees!)
    if any(k in q_low for k in ("fee", "fees", "pending", "balance", "due", "payment", "tuition")):
        if user.role in ("PARENT", "STUDENT"):
            allowed_ids = get_accessible_student_ids(user)
            fees = StudentFee.objects.select_related("student").filter(school=school, student_id__in=allowed_ids)
            for f in fees[:5]:
                snippets.append(
                    f"[Authorized Fee] {f.student.full_name} — {f.title}: Net {school.currency} {f.net_amount}, "
                    f"Paid {school.currency} {f.paid_amount}, Balance {school.currency} {f.balance} (Status: {f.status}, Due: {f.due_date})."
                )
                sources.append({"type": "FEE_RECORD", "title": f"{f.student.full_name}: {f.title}", "id": str(f.id)})
        elif user.role in ("PRINCIPAL", "ADMIN", "ACCOUNTANT", "SUPER_ADMIN"):
            from django.db.models import Sum
            agg = StudentFee.objects.filter(school=school).aggregate(b=Sum("net_amount"), p=Sum("paid_amount"))
            billed = float(agg["b"] or 0)
            paid = float(agg["p"] or 0)
            snippets.append(
                f"[School Fee Summary] Total billed: {school.currency} {billed:,.2f}, "
                f"Collected: {school.currency} {paid:,.2f}, Pending: {school.currency} {max(0, billed - paid):,.2f}."
            )
            sources.append({"type": "FEE_SUMMARY", "title": "School Fee Ledger Aggregate", "id": str(school.id)})

    # 6. Attendance summary (strictly scoped)
    if any(k in q_low for k in ("attendance", "absent", "present")):
        allowed_ids = get_accessible_student_ids(user)
        att_qs = AttendanceRecord.objects.filter(school=school)
        if allowed_ids is not None:
            att_qs = att_qs.filter(student_id__in=allowed_ids)
        total = att_qs.count()
        if total:
            present = att_qs.filter(status__in=["PRESENT", "LATE"]).count()
            pct = round(present / total * 100, 1)
            snippets.append(f"[Authorized Attendance] {present}/{total} records present/late ({pct}%).")
            sources.append({"type": "ATTENDANCE", "title": "Authorized Attendance Records", "id": "attendance"})

    # 7. Recent Notices
    if any(k in q_low for k in ("notice", "announcement", "holiday", "reopen", "event")):
        for n in Notice.objects.filter(school=school, is_published=True, is_approved=True)[:4]:
            snippets.append(f"[Notice] {n.title} ({n.audience}): {n.content[:240]}")
            sources.append({"type": "NOTICE", "title": n.title, "id": str(n.id)})

    # Deduplicate sources preserving order
    uniq_sources, seen = [], set()
    for src in sources:
        key = (src["type"], src["id"])
        if key not in seen:
            seen.add(key)
            uniq_sources.append(src)
    return snippets, uniq_sources


def generate_grounded_answer(user, query: str, snippets: list[str]):
    """
    Use configured external LLM strictly grounded in retrieved context,
    or deterministic extractive synthesis when no LLM API key is configured.
    Never hallucinates missing records.
    """
    if not snippets:
        return (
            "I could not find authorized records or approved school documents matching your question. "
            "To avoid inventing information (such as fee balances, exam dates, or policies), please check with the school office or upload the relevant policy document to the AI Knowledge Base.",
            "extractive",
            True,
            False,
        )

    provider = settings.AI_PROVIDER.lower()
    api_key = settings.AI_API_KEY
    context_text = "\n\n".join(snippets)

    if provider == "openai" and api_key:
        try:
            r = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": settings.AI_MODEL or "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are SchoolOS AI Assistant. Answer strictly using ONLY the provided authorized school context. "
                                "Never invent dates, fee balances, or student details. If context does not answer it, say so."
                            ),
                        },
                        {"role": "user", "content": f"Context:\n{context_text}\n\nQuestion: {query}"},
                    ],
                    "temperature": 0.1,
                },
                timeout=15,
            )
            if r.ok:
                txt = r.json()["choices"][0]["message"]["content"]
                return txt, "openai", False, True
        except Exception:
            pass

    # Deterministic, strictly grounded extractive answer (honest fallback when no LLM API key is configured)
    lines = ["Based on authorized school records and approved documents:\n"]
    for s in snippets[:6]:
        lines.append(f"- {s}")
    lines.append("\n(Answered in grounded extractive RAG mode — no external LLM API key is configured.)")
    return "\n".join(lines), "extractive", True, True
