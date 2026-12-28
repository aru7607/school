import time
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import ADMIN, PRINCIPAL, SUPER_ADMIN, TenantModelViewSet, record_audit

from .models import AIApprovalRequest, AIUsageLog, KnowledgeDocument
from .rag import chunk_document, generate_grounded_answer, is_sensitive_request, retrieve_role_scoped_facts


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    chunk_count = serializers.SerializerMethodField()
    uploaded_by_name = serializers.SerializerMethodField()

    class Meta:
        model = KnowledgeDocument
        fields = "__all__"
        read_only_fields = ["id", "school", "uploaded_by", "created_at", "updated_at"]

    def get_chunk_count(self, obj):
        return obj.chunks.count()

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.get_full_name() if obj.uploaded_by else ""


class AIUsageLogSerializer(serializers.ModelSerializer):
    user_email = serializers.CharField(source="user.email", read_only=True)
    user_role = serializers.CharField(source="user.role", read_only=True)

    class Meta:
        model = AIUsageLog
        fields = "__all__"


class AIApprovalRequestSerializer(serializers.ModelSerializer):
    requested_by_name = serializers.SerializerMethodField()

    class Meta:
        model = AIApprovalRequest
        fields = "__all__"
        read_only_fields = ["id", "school", "requested_by", "status", "reviewed_by", "created_at", "updated_at"]

    def get_requested_by_name(self, obj):
        return obj.requested_by.get_full_name()


class KnowledgeDocumentViewSet(TenantModelViewSet):
    queryset = KnowledgeDocument.objects.select_related("uploaded_by").all()
    serializer_class = KnowledgeDocumentSerializer
    filterset_fields = ["category", "is_approved"]
    search_fields = ["title", "content"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        return qs.filter(is_approved=True)

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can manage AI knowledge documents.")
        doc = serializer.save(school=self.get_school(), uploaded_by=self.request.user)
        chunk_document(doc)
        record_audit(self.request, "CREATE_KB_DOC", "KnowledgeDocument", doc.pk, f"Indexed KB doc: {doc.title}")

    def perform_update(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can edit AI knowledge documents.")
        doc = serializer.save()
        chunk_document(doc)
        return doc


class AIAskView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_assistant"

    def post(self, request):
        user = request.user
        if not user.school:
            return Response({"detail": "AI assistant requires a school tenant context."}, status=400)
        query = (request.data.get("query") or "").strip()
        if not query or len(query) > 1000:
            return Response({"detail": "Please provide a question (1–1000 characters)."}, status=400)

        # Daily per-user quota check
        since = timezone.now() - timedelta(days=1)
        today_count = AIUsageLog.objects.filter(school=user.school, user=user, created_at__gte=since).count()
        if today_count >= settings.AI_DAILY_LIMIT_PER_USER:
            return Response({"detail": f"Daily AI quota ({settings.AI_DAILY_LIMIT_PER_USER}) reached."}, status=429)

        # Sensitive operations require human approval — never auto-executed by AI
        if is_sensitive_request(query):
            approval = AIApprovalRequest.objects.create(
                school=user.school,
                requested_by=user,
                action_summary=query[:200],
                raw_query=query,
            )
            return Response({
                "answer": (
                    "This request involves a sensitive school operation (such as modifying fees, marks, attendance, or student records). "
                    "I cannot perform it automatically. It has been queued for Principal/Admin human approval."
                ),
                "sources": [],
                "requires_approval": True,
                "approval_request_id": str(approval.id),
                "provider": settings.AI_PROVIDER,
                "is_fallback": settings.AI_PROVIDER == "extractive",
            })

        t0 = time.monotonic()
        snippets, sources = retrieve_role_scoped_facts(user, query)
        answer, provider, is_fallback, answered_from_data = generate_grounded_answer(user, query, snippets)
        elapsed_ms = int((time.monotonic() - t0) * 1000)

        log = AIUsageLog.objects.create(
            school=user.school,
            user=user,
            query=query,
            answer=answer,
            sources=sources,
            provider=provider,
            is_fallback=is_fallback,
            answered_from_data=answered_from_data,
            latency_ms=elapsed_ms,
        )
        return Response({
            "id": str(log.id),
            "query": query,
            "answer": answer,
            "sources": sources,
            "provider": provider,
            "is_fallback": is_fallback,
            "answered_from_data": answered_from_data,
            "requires_approval": False,
            "quota_used": today_count + 1,
            "quota_limit": settings.AI_DAILY_LIMIT_PER_USER,
        })


class AIUsageLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AIUsageLog.objects.select_related("user").all()
    serializer_class = AIUsageLogSerializer

    def get_queryset(self):
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return self.queryset.filter(school_id=user.school_id) if user.school_id else self.queryset
        return self.queryset.filter(user=user)


class AIApprovalRequestViewSet(TenantModelViewSet):
    queryset = AIApprovalRequest.objects.select_related("requested_by", "reviewed_by").all()
    serializer_class = AIApprovalRequestSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        return qs.filter(requested_by=self.request.user)

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("Only Principal or Admin can review AI approval requests.")
        req = self.get_object()
        decision = request.data.get("status")
        if decision not in ("APPROVED", "REJECTED"):
            return Response({"detail": "Invalid decision."}, status=400)
        req.status = decision
        req.reviewed_by = request.user
        req.review_note = str(request.data.get("review_note", ""))[:255]
        req.save()
        return Response(self.get_serializer(req).data)
