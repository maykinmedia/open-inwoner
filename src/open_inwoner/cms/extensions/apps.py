from django.apps import AppConfig


class ExtensionsConfig(AppConfig):
    name = "open_inwoner.cms.extensions"

    def ready(self):
        from . import signals  # noqa: F401
