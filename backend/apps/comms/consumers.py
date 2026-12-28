from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.user_group = f"user_{user.id}_notifications"
        self.school_group = f"school_{user.school_id}_notices" if user.school_id else None
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        if self.school_group:
            await self.channel_layer.group_add(self.school_group, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "user_group"):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)
        if getattr(self, "school_group", None):
            await self.channel_layer.group_discard(self.school_group, self.channel_name)

    async def notify(self, event):
        await self.send_json(event["payload"])


@database_sync_to_async
def _can_access_channel(user, channel_id):
    from apps.academics.views import get_teacher_section_ids
    from apps.comms.models import CommunityChannel

    ch = CommunityChannel.objects.select_related("section").filter(id=channel_id, school_id=user.school_id).first()
    if not ch:
        return False
    if user.role in ("PRINCIPAL", "ADMIN", "SUPER_ADMIN"):
        return True
    if user.role == "TEACHER":
        return ch.section_id in get_teacher_section_ids(user)
    if user.role == "STUDENT":
        st = getattr(user, "student_record", None)
        return bool(st and st.section_id == ch.section_id)
    return False


class CommunityChannelConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.channel_id = str(self.scope["url_route"]["kwargs"]["channel_id"])
        allowed = await _can_access_channel(user, self.channel_id)
        if not allowed:
            await self.close(code=4403)
            return
        self.group_name = f"school_{user.school_id}_channel_{self.channel_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def community_message(self, event):
        await self.send_json(event["payload"])
