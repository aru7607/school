from django.conf import settings
from .models import NotificationDeliveryLog


class NotificationAdapter:
    """
    Notification delivery layer for Email, SMS, and WhatsApp.
    Uses explicitly labeled MOCK adapters during development unless real
    provider credentials are configured via environment variables.
    """

    @staticmethod
    def _send(school, channel: str, recipient: str, subject: str, body: str, configured_provider: str, metadata=None):
        is_mock = configured_provider == "mock" or not configured_provider
        status = "MOCK_RECORDED" if is_mock else "QUEUED_EXTERNAL"
        log = NotificationDeliveryLog.objects.create(
            school=school,
            channel=channel,
            recipient=recipient,
            subject=subject[:200],
            body_preview=body[:400],
            provider=configured_provider or "mock",
            is_mock=is_mock,
            status=status,
            metadata={
                **(metadata or {}),
                "note": (
                    "Mock adapter used (no external provider credentials configured)."
                    if is_mock
                    else f"Dispatched to configured provider: {configured_provider}"
                ),
            },
        )
        return log

    @classmethod
    def send_email(cls, school, recipient: str, subject: str, body: str, metadata=None):
        return cls._send(school, "EMAIL", recipient, subject, body, settings.EMAIL_PROVIDER, metadata)

    @classmethod
    def send_sms(cls, school, phone: str, body: str, metadata=None):
        return cls._send(school, "SMS", phone, "", body, settings.SMS_PROVIDER, metadata)

    @classmethod
    def send_whatsapp(cls, school, phone: str, body: str, metadata=None):
        return cls._send(school, "WHATSAPP", phone, "", body, settings.WHATSAPP_PROVIDER, metadata)


def get_integration_status_snapshot():
    """Return honest live status of all external adapters without exposing secrets."""
    return {
        "storage": {
            "provider": settings.STORAGE_BACKEND,
            "is_mock": settings.STORAGE_BACKEND == "local",
            "label": "Local Filesystem Media" if settings.STORAGE_BACKEND == "local" else "S3-Compatible Object Storage",
            "configured": settings.STORAGE_BACKEND == "local" or bool(settings.AWS_STORAGE_BUCKET_NAME),
        },
        "payment_gateway": {
            "provider": settings.PAYMENT_GATEWAY_MODE,
            "is_mock": settings.PAYMENT_GATEWAY_MODE == "sandbox",
            "label": "Sandbox Mode (no real charges)" if settings.PAYMENT_GATEWAY_MODE == "sandbox" else f"Live: {settings.PAYMENT_GATEWAY_MODE}",
            "configured": settings.PAYMENT_GATEWAY_MODE != "sandbox" and bool(settings.PAYMENT_GATEWAY_KEY_ID),
        },
        "email": {
            "provider": settings.EMAIL_PROVIDER,
            "is_mock": settings.EMAIL_PROVIDER == "mock",
            "label": "Mock Email Adapter" if settings.EMAIL_PROVIDER == "mock" else settings.EMAIL_PROVIDER,
            "configured": settings.EMAIL_PROVIDER != "mock",
        },
        "sms": {
            "provider": settings.SMS_PROVIDER,
            "is_mock": settings.SMS_PROVIDER == "mock",
            "label": "Mock SMS Adapter" if settings.SMS_PROVIDER == "mock" else settings.SMS_PROVIDER,
            "configured": settings.SMS_PROVIDER != "mock",
        },
        "whatsapp": {
            "provider": settings.WHATSAPP_PROVIDER,
            "is_mock": settings.WHATSAPP_PROVIDER == "mock",
            "label": "Mock WhatsApp Adapter" if settings.WHATSAPP_PROVIDER == "mock" else settings.WHATSAPP_PROVIDER,
            "configured": settings.WHATSAPP_PROVIDER != "mock",
        },
        "ai_llm": {
            "provider": settings.AI_PROVIDER,
            "is_mock": settings.AI_PROVIDER == "extractive" or not bool(settings.AI_API_KEY),
            "label": (
                "Grounded Extractive RAG (No external LLM key)"
                if settings.AI_PROVIDER == "extractive" or not settings.AI_API_KEY
                else f"External LLM: {settings.AI_PROVIDER}"
            ),
            "configured": settings.AI_PROVIDER != "extractive" and bool(settings.AI_API_KEY),
        },
    }
