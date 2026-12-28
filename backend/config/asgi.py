import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter
from django.urls import path

from apps.comms.consumers import CommunityChannelConsumer, NotificationConsumer
from apps.transport.consumers import BusTrackingConsumer
from config.ws_auth import JWTQueryAuthMiddleware

websocket_urlpatterns = [
    path("ws/notifications/", NotificationConsumer.as_asgi()),
    path("ws/transport/bus/<uuid:bus_id>/", BusTrackingConsumer.as_asgi()),
    path("ws/community/<uuid:channel_id>/", CommunityChannelConsumer.as_asgi()),
]

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": JWTQueryAuthMiddleware(URLRouter(websocket_urlpatterns)),
    }
)
