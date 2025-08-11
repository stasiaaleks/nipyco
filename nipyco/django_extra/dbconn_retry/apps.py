import structlog
from django.apps import AppConfig

logger = structlog.get_logger(__name__)


class DbconnRetryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "nipyco.django_extra.dbconn_retry"

    def ready(self) -> None:
        # Import here to avoid circular imports
        from .ioc_container import monkeypatch_django_once

        # Ensure monkeypatch is applied when Django app is ready
        monkeypatch_django_once()
        logger.debug("dbconn_retry_ready", app_name=self.name)
