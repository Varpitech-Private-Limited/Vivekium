"""Builds a provider from settings. The one place that knows how."""
from __future__ import annotations

from app.core.config import get_settings
from app.services.mailbox.base import PROVIDER_GOOGLE, PROVIDER_MICROSOFT, MailProvider


class ProviderNotConfigured(RuntimeError):
    """The deployment has no OAuth app for this provider. The connect screen
    says so; nothing silently degrades to another provider."""


def get_provider(name: str) -> MailProvider:
    # Imported here so a deployment that never connects Microsoft never loads
    # the module, and so provider modules stay independent of each other.
    settings = get_settings()
    if name == PROVIDER_GOOGLE:
        from app.services.mailbox.providers.gmail import GmailProvider  # noqa: PLC0415

        if not (settings.google_oauth_client_id and settings.google_oauth_client_secret):
            raise ProviderNotConfigured("Google sign-in is not configured")
        return GmailProvider(
            client_id=settings.google_oauth_client_id,
            client_secret=settings.google_oauth_client_secret,
        )
    if name == PROVIDER_MICROSOFT:
        from app.services.mailbox.providers.graph import GraphProvider  # noqa: PLC0415

        if not (settings.microsoft_oauth_client_id and settings.microsoft_oauth_client_secret):
            raise ProviderNotConfigured("Microsoft sign-in is not configured")
        return GraphProvider(
            client_id=settings.microsoft_oauth_client_id,
            client_secret=settings.microsoft_oauth_client_secret,
            authority=settings.microsoft_oauth_authority,
        )
    raise ProviderNotConfigured(f"Unknown mail provider {name!r}")


def configured_providers() -> list[str]:
    settings = get_settings()
    out = []
    if settings.google_oauth_client_id and settings.google_oauth_client_secret:
        out.append(PROVIDER_GOOGLE)
    if settings.microsoft_oauth_client_id and settings.microsoft_oauth_client_secret:
        out.append(PROVIDER_MICROSOFT)
    return out
