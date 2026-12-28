import re
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import Q
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.academics.views import get_accessible_section_ids, get_teacher_section_ids
from apps.accounts.models import User
from apps.core.adapters import NotificationAdapter
from apps.core.permissions import (
    ADMIN,
    PARENT,
    PRINCIPAL,
    STUDENT,
    SUPER_ADMIN,
    TEACHER,
    TenantModelViewSet,
    record_audit,
)

from .models import (
    CommunityChannel,
    CommunityMessage,
    Complaint,
    ComplaintComment,
    ComplaintStatusHistory,
    MessageReport,
    Notice,
    Notification,
    Poll,
    PollOption,
    PollVote,
    SchoolEvent,
)
from .serializers import (
    CommunityChannelSerializer,
    CommunityMessageSerializer,
    ComplaintCommentSerializer,
    ComplaintSerializer,
    MessageReportSerializer,
    NoticeSerializer,
    NotificationSerializer,
    PollSerializer,
    SchoolEventSerializer,
)

PROFANITY_PATTERNS = [r"\b(damn|idiot|stupid|hate\s+you|shut\s+up)\b"]


def _broadcast(group_name, event_type, payload):
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(group_name, {"type": event_type, "payload": payload})
    except Exception:
        pass


class NoticeViewSet(TenantModelViewSet):
    queryset = Notice.objects.select_related("created_by", "approved_by", "target_section__class_level").all()
    serializer_class = NoticeSerializer
    filterset_fields = ["audience", "priority", "is_approved", "is_published", "target_section"]
    search_fields = ["title", "content"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        qs = qs.filter(is_published=True, is_approved=True)
        sec_ids = get_accessible_section_ids(user) or set()
        if user.role == TEACHER:
            return qs.filter(Q(audience__in=["SCHOOL", "STAFF", "EMERGENCY"]) | Q(audience="CLASS", target_section_id__in=sec_ids))
        if user.role == PARENT:
            return qs.filter(Q(audience__in=["SCHOOL", "PARENTS", "EMERGENCY"]) | Q(audience="CLASS", target_section_id__in=sec_ids))
        if user.role == STUDENT:
            return qs.filter(Q(audience__in=["SCHOOL", "STUDENTS", "EMERGENCY"]) | Q(audience="CLASS", target_section_id__in=sec_ids))
        return qs.filter(audience__in=["SCHOOL", "STAFF", "EMERGENCY"])

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Not authorized to publish notices.")
        is_approved = user.role in (SUPER_ADMIN, PRINCIPAL) or serializer.validated_data.get("audience") == "CLASS"
        notice = serializer.save(
            school=self.get_school(),
            created_by=user,
            approved_by=user if is_approved else None,
            is_approved=is_approved,
        )
        if notice.is_published and notice.is_approved:
            _broadcast(
                f"school_{notice.school_id}_notices",
                "notify",
                {"type": "NOTICE", "title": notice.title, "priority": notice.priority, "audience": notice.audience},
            )
            if notice.priority == "URGENT" or notice.audience == "EMERGENCY":
                NotificationAdapter.send_email(notice.school, f"all@{notice.school.slug}.demo", notice.title, notice.content)
        record_audit(self.request, "CREATE_NOTICE", "Notice", notice.pk, f"Published notice: {notice.title}")

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL):
            raise PermissionDenied("Only the Principal can approve notices.")
        notice = self.get_object()
        notice.is_approved = True
        notice.approved_by = request.user
        notice.save(update_fields=["is_approved", "approved_by", "updated_at"])
        _broadcast(
            f"school_{notice.school_id}_notices",
            "notify",
            {"type": "NOTICE", "title": notice.title, "priority": notice.priority},
        )
        return Response(self.get_serializer(notice).data)


class NotificationViewSet(TenantModelViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read", "category"]

    def get_queryset(self):
        return super().get_queryset().filter(recipient=self.request.user)

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request, pk=None):
        n = self.get_object()
        n.is_read = True
        n.save(update_fields=["is_read"])
        return Response(self.get_serializer(n).data)

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        cnt = self.get_queryset().filter(is_read=False).update(is_read=True)
        return Response({"marked_read": cnt})


class SchoolEventViewSet(TenantModelViewSet):
    queryset = SchoolEvent.objects.all()
    serializer_class = SchoolEventSerializer
    filterset_fields = ["category", "is_public"]
    search_fields = ["title", "location"]

    def perform_create(self, serializer):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only staff can create events.")
        return serializer.save(school=self.get_school(), created_by=self.request.user)


class ComplaintViewSet(TenantModelViewSet):
    queryset = Complaint.objects.select_related("submitted_by", "assigned_to").prefetch_related(
        "comments__author", "status_history__changed_by"
    ).all()
    serializer_class = ComplaintSerializer
    filterset_fields = ["category", "priority", "status"]
    search_fields = ["title", "description"]

    def get_throttles(self):
        if self.action == "create":
            self.throttle_scope = "complaint"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        return qs.filter(Q(submitted_by=user) | Q(assigned_to=user))

    def perform_create(self, serializer):
        c = serializer.save(school=self.get_school(), submitted_by=self.request.user, status=Complaint.Status.SUBMITTED)
        ComplaintStatusHistory.objects.create(
            school=c.school, complaint=c, old_status="", new_status=c.status, changed_by=self.request.user, note="Complaint submitted"
        )
        record_audit(self.request, "CREATE_COMPLAINT", "Complaint", c.pk, f"Submitted complaint: {c.title}")

    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request, pk=None):
        if request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only management or assigned staff can change complaint status.")
        c = self.get_object()
        new_status = request.data.get("status")
        if new_status not in dict(Complaint.Status.choices):
            return Response({"detail": "Invalid status."}, status=400)
        old_status = c.status
        c.status = new_status
        assigned_id = request.data.get("assigned_to")
        if assigned_id:
            assignee = User.objects.filter(id=assigned_id, school=c.school).first()
            if assignee:
                c.assigned_to = assignee
        c.save()
        ComplaintStatusHistory.objects.create(
            school=c.school, complaint=c, old_status=old_status, new_status=new_status,
            changed_by=request.user, note=request.data.get("note", "")[:255],
        )
        Notification.objects.create(
            school=c.school, recipient=c.submitted_by,
            title=f"Complaint Update: {c.title}",
            message=f"Status changed from {old_status} to {new_status}.",
            category="COMPLAINT",
        )
        c = self.get_queryset().get(pk=c.pk)
        return Response(self.get_serializer(c).data)

    @action(detail=True, methods=["post"], url_path="comment")
    def add_comment(self, request, pk=None):
        c = self.get_object()
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "Comment body cannot be empty."}, status=400)
        is_internal = bool(request.data.get("is_internal", False)) and request.user.role in (PRINCIPAL, ADMIN, SUPER_ADMIN)
        comment = ComplaintComment.objects.create(
            school=c.school, complaint=c, author=request.user, body=body, is_internal=is_internal
        )
        return Response(ComplaintCommentSerializer(comment).data, status=201)


class PollViewSet(TenantModelViewSet):
    queryset = Poll.objects.select_related("created_by", "target_section__class_level").prefetch_related(
        "options__votes", "votes"
    ).all()
    serializer_class = PollSerializer
    filterset_fields = ["scope", "is_active", "target_section"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        sec_ids = get_accessible_section_ids(user) or set()
        return qs.filter(Q(scope="SCHOOL") | Q(scope="CLASS", target_section_id__in=sec_ids))

    def perform_create(self, serializer):
        user = self.request.user
        scope = serializer.validated_data.get("scope", "SCHOOL")
        if user.role == PRINCIPAL:
            pass
        elif user.role == TEACHER:
            if scope != "CLASS":
                raise PermissionDenied("Teachers can only create class-specific polls.")
            target = serializer.validated_data.get("target_section")
            if not target or target.id not in get_teacher_section_ids(user):
                raise PermissionDenied("Teachers can only create polls for assigned classes.")
        elif user.role not in (SUPER_ADMIN,):
            raise PermissionDenied("Only Principal or assigned Teacher can create polls.")
        return serializer.save(school=self.get_school(), created_by=user)

    @action(detail=True, methods=["post"], url_path="vote")
    def vote(self, request, pk=None):
        poll = self.get_object()
        if not poll.is_active:
            return Response({"detail": "This poll is closed."}, status=400)
        now = timezone.now()
        if now < poll.start_date or now > poll.end_date:
            return Response({"detail": "This poll is not currently open for voting."}, status=400)
        if poll.votes.filter(voter=request.user).exists():
            return Response({"detail": "You have already voted in this poll."}, status=409)
        option_id = request.data.get("option")
        option = PollOption.objects.filter(id=option_id, poll=poll).first()
        if not option:
            return Response({"detail": "Invalid poll option."}, status=400)
        PollVote.objects.create(school=poll.school, poll=poll, option=option, voter=request.user)
        return Response(self.get_serializer(poll, context={"request": request}).data)


class CommunityChannelViewSet(TenantModelViewSet):
    queryset = CommunityChannel.objects.select_related("section__class_level").all()
    serializer_class = CommunityChannelSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        if user.role == TEACHER:
            return qs.filter(section_id__in=get_teacher_section_ids(user))
        if user.role == STUDENT:
            st = getattr(user, "student_record", None)
            return qs.filter(section_id=st.section_id) if st else qs.none()
        return qs.none()


class CommunityMessageViewSet(TenantModelViewSet):
    queryset = CommunityMessage.objects.select_related("channel__section__class_level", "author").prefetch_related("reports").all()
    serializer_class = CommunityMessageSerializer
    filterset_fields = ["channel", "is_deleted"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            return qs
        if user.role == TEACHER:
            return qs.filter(channel__section_id__in=get_teacher_section_ids(user), is_deleted=False)
        if user.role == STUDENT:
            st = getattr(user, "student_record", None)
            return qs.filter(channel__section_id=st.section_id, is_deleted=False) if st else qs.none()
        return qs.none()

    def perform_create(self, serializer):
        channel = serializer.validated_data["channel"]
        user = self.request.user
        if channel.is_locked and user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN):
            raise PermissionDenied("This channel is temporarily locked by moderators.")
        body = serializer.validated_data["body"]
        for pat in PROFANITY_PATTERNS:
            if re.search(pat, body, re.IGNORECASE):
                from rest_framework.exceptions import ValidationError
                raise ValidationError("Message blocked by community safety filter. Please keep communication respectful.")
        msg = serializer.save(school=self.get_school(), author=user)
        _broadcast(
            f"school_{msg.school_id}_channel_{msg.channel_id}",
            "community_message",
            CommunityMessageSerializer(msg).data,
        )

    @action(detail=True, methods=["post"], url_path="moderate-delete")
    def moderate_delete(self, request, pk=None):
        user = request.user
        if user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            raise PermissionDenied("Only authorized moderators can delete messages.")
        msg = self.get_object()
        if user.role == TEACHER and msg.channel.section_id not in get_teacher_section_ids(user):
            raise PermissionDenied("Teachers can only moderate their assigned class channels.")
        msg.is_deleted = True
        msg.deleted_by = user
        msg.deletion_reason = str(request.data.get("reason", "Removed by moderator"))[:160]
        msg.save()
        record_audit(request, "MODERATE_DELETE", "CommunityMessage", msg.pk, f"Deleted message: {msg.deletion_reason}")
        return Response({"status": "deleted"})

    @action(detail=True, methods=["post"], url_path="report")
    def report(self, request, pk=None):
        msg = self.get_object()
        reason = (request.data.get("reason") or "Inappropriate content").strip()[:255]
        rep = MessageReport.objects.create(
            school=msg.school, message=msg, reported_by=request.user, reason=reason
        )
        return Response(MessageReportSerializer(rep).data, status=201)


class MessageReportViewSet(TenantModelViewSet):
    queryset = MessageReport.objects.select_related("message", "reported_by").all()
    serializer_class = MessageReportSerializer

    def get_queryset(self):
        if self.request.user.role not in (SUPER_ADMIN, PRINCIPAL, ADMIN, TEACHER):
            return MessageReport.objects.none()
        return super().get_queryset()
