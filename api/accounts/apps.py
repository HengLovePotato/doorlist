from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self) -> None:
        # Runs before URLs (and therefore serializers) are imported.
        import config.generics  # noqa: F401
