"""Discord bot integration for LLM Twin pipeline (placeholder).

This is a stub for future Discord integration.
Users can receive notifications about task completion via Discord webhooks.
"""

import aiohttp
from typing import Optional
from utils.logger import get_logger

log = get_logger(__name__)


class DiscordNotifier:
    """Send notifications to Discord via webhooks."""

    def __init__(self, webhook_url: Optional[str] = None):
        """Initialize Discord notifier.

        Args:
            webhook_url: Discord webhook URL from Discord server settings
        """
        self.webhook_url = webhook_url

    async def send_notification(self, message: str, embed: Optional[dict] = None):
        """Send notification to Discord.

        Args:
            message: Simple text message
            embed: Optional Discord embed (rich message format)
        """
        if not self.webhook_url:
            log.warning("Discord webhook URL not configured. Skipping notification.")
            return

        try:
            async with aiohttp.ClientSession() as session:
                data = {"content": message}

                if embed:
                    data["embeds"] = [embed]

                async with session.post(self.webhook_url, json=data) as resp:
                    if resp.status == 204:
                        log.info("Discord notification sent")
                    else:
                        log.error(f"Failed to send Discord notification: {resp.status}")

        except Exception as e:
            log.error(f"Error sending Discord notification: {e}")

    async def notify_task_started(self, task_id: str, task_type: str):
        """Notify when task starts.

        Args:
            task_id: ID of the task
            task_type: Type of task
        """
        embed = {
            "title": f"Task Started: {task_type}",
            "description": f"Task ID: `{task_id}`",
            "color": 3447003,  # Blue
        }
        await self.send_notification(f"🚀 Task started: {task_type}", embed)

    async def notify_task_completed(self, task_id: str, task_type: str):
        """Notify when task completes.

        Args:
            task_id: ID of the task
            task_type: Type of task
        """
        embed = {
            "title": f"Task Completed: {task_type}",
            "description": f"Task ID: `{task_id}`",
            "color": 3066993,  # Green
        }
        await self.send_notification(f"✅ Task completed: {task_type}", embed)

    async def notify_task_failed(self, task_id: str, task_type: str, error: str):
        """Notify when task fails.

        Args:
            task_id: ID of the task
            task_type: Type of task
            error: Error message
        """
        embed = {
            "title": f"Task Failed: {task_type}",
            "description": f"Task ID: `{task_id}`\nError: {error}",
            "color": 15158332,  # Red
        }
        await self.send_notification(f"❌ Task failed: {task_type}", embed)


# Configuration from environment
DISCORD_WEBHOOK_URL = None  # Set via environment variable DISCORD_WEBHOOK_URL

# Global notifier instance
_notifier: Optional[DiscordNotifier] = None


def get_discord_notifier() -> DiscordNotifier:
    """Get or create Discord notifier instance."""
    global _notifier

    if _notifier is None:
        _notifier = DiscordNotifier(DISCORD_WEBHOOK_URL)

    return _notifier


# Future enhancement: Integrate with TaskExecutor
# When tasks complete, automatically send Discord notifications
