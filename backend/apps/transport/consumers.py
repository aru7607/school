from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer


@database_sync_to_async
def _can_track_bus(user, bus_id):
    from apps.academics.views import get_parent_student_ids
    from apps.transport.models import Bus, StudentTransportAssignment

    bus = Bus.objects.filter(id=bus_id, school_id=user.school_id).first()
    if not bus:
        return False
    if user.role in ("SUPER_ADMIN", "PRINCIPAL", "ADMIN"):
        return True
    if user.role == "DRIVER":
        dp = getattr(user, "driver_profile", None)
        return bool(dp and bus.driver_id == dp.id)
    if user.role == "PARENT":
        sids = get_parent_student_ids(user)
        return StudentTransportAssignment.objects.filter(bus=bus, student_id__in=sids, is_active=True).exists()
    if user.role == "STUDENT":
        st = getattr(user, "student_record", None)
        return bool(st and StudentTransportAssignment.objects.filter(bus=bus, student=st, is_active=True).exists())
    return False


class BusTrackingConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.bus_id = str(self.scope["url_route"]["kwargs"]["bus_id"])
        allowed = await _can_track_bus(user, self.bus_id)
        if not allowed:
            await self.close(code=4403)
            return
        self.group_name = f"school_{user.school_id}_bus_{self.bus_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def gps_update(self, event):
        await self.send_json(event["payload"])
