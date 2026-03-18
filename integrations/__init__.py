"""Integrations with external services (Discord, webhooks, etc.)."""

from .discord_bot import DiscordNotifier, get_discord_notifier

__all__ = [
    "DiscordNotifier",
    "get_discord_notifier",
]
