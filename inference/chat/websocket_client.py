"""Example WebSocket client for real-time task monitoring."""

import asyncio
import json
from typing import Callable, Optional
from uuid import UUID

try:
    import websockets
except ImportError:
    websockets = None

from utils.logger import get_logger

log = get_logger(__name__)


class WebSocketTaskClient:
    """Client for monitoring task progress via WebSocket."""

    def __init__(self, server_url: str = "ws://localhost:8000"):
        """Initialize WebSocket task client.

        Args:
            server_url: Base server URL (e.g., "ws://localhost:8000")
        """
        self.server_url = server_url.rstrip("/")

    async def connect_task(
        self,
        task_id: UUID | str,
        on_progress: Optional[Callable[[float], None]] = None,
        on_status: Optional[Callable[[str], None]] = None,
        on_log: Optional[Callable[[str], None]] = None,
        on_error: Optional[Callable[[str], None]] = None,
    ):
        """Connect to task WebSocket and monitor progress.

        Args:
            task_id: Task ID to monitor
            on_progress: Callback for progress updates
            on_status: Callback for status changes
            on_log: Callback for log lines
            on_error: Callback for errors
        """
        if not websockets:
            log.error("websockets library not installed. Install with: pip install websockets")
            return

        task_id_str = str(task_id)
        ws_url = f"{self.server_url}/ws/tasks/{task_id_str}"

        log.info(f"Connecting to task monitor: {ws_url}")

        try:
            async with websockets.connect(ws_url) as websocket:
                log.info(f"Connected to task {task_id_str}")

                # Send initial status request
                await websocket.send("status")

                # Listen for updates
                while True:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=30)
                        data = json.loads(message)

                        msg_type = data.get("type")

                        if msg_type == "progress" and on_progress:
                            on_progress(data["data"]["progress"])

                        elif msg_type == "status" and on_status:
                            on_status(data["data"]["status"])

                        elif msg_type == "log" and on_log:
                            on_log(data["data"]["log"])

                        elif msg_type == "error" and on_error:
                            on_error(data["data"]["error"])

                    except asyncio.TimeoutError:
                        # Send ping to keep connection alive
                        await websocket.send("ping")
                        response = await websocket.recv()
                        if response != "pong":
                            log.warning(f"Unexpected response: {response}")

        except Exception as e:
            log.error(f"WebSocket error: {e}")
            if on_error:
                on_error(f"Connection error: {str(e)}")

    async def monitor_until_completion(
        self,
        task_id: UUID | str,
    ) -> dict:
        """Monitor task until completion, returning final result.

        Args:
            task_id: Task ID to monitor

        Returns:
            Final task status data
        """
        progress_history = []
        final_status = {"status": "unknown", "progress": 0}

        def on_progress(p: float):
            final_status["progress"] = p
            progress_history.append(p)

        def on_status(s: str):
            final_status["status"] = s

        await self.connect_task(
            task_id,
            on_progress=on_progress,
            on_status=on_status,
        )

        return {
            "final_status": final_status,
            "progress_history": progress_history,
        }


class WebSocketConversationClient:
    """Client for monitoring conversation via WebSocket."""

    def __init__(self, server_url: str = "ws://localhost:8000"):
        """Initialize WebSocket conversation client.

        Args:
            server_url: Base server URL (e.g., "ws://localhost:8000")
        """
        self.server_url = server_url.rstrip("/")

    async def connect_conversation(
        self,
        conversation_id: UUID | str,
        on_message: Optional[Callable[[dict], None]] = None,
        on_task_update: Optional[Callable[[dict], None]] = None,
    ):
        """Connect to conversation WebSocket.

        Args:
            conversation_id: Conversation ID to monitor
            on_message: Callback for new messages
            on_task_update: Callback for task updates
        """
        if not websockets:
            log.error("websockets library not installed. Install with: pip install websockets")
            return

        conv_id_str = str(conversation_id)
        ws_url = f"{self.server_url}/ws/conversations/{conv_id_str}"

        log.info(f"Connecting to conversation: {ws_url}")

        try:
            async with websockets.connect(ws_url) as websocket:
                log.info(f"Connected to conversation {conv_id_str}")

                # Request history
                await websocket.send("history")

                # Listen for updates
                while True:
                    try:
                        message = await asyncio.wait_for(websocket.recv(), timeout=30)
                        data = json.loads(message)

                        msg_type = data.get("type")

                        if msg_type == "message" and on_message:
                            on_message(data["data"])

                        elif msg_type == "task_update" and on_task_update:
                            on_task_update(data["data"])

                        elif msg_type == "history" and on_message:
                            # Emit each historical message
                            for msg in data.get("messages", []):
                                on_message(msg)

                    except asyncio.TimeoutError:
                        # Send ping to keep connection alive
                        await websocket.send("ping")
                        response = await websocket.recv()
                        if response != "pong":
                            log.warning(f"Unexpected response: {response}")

        except Exception as e:
            log.error(f"WebSocket error: {e}")


# Example usage functions

async def example_task_monitoring(task_id: str):
    """Example: Monitor a task with real-time progress."""
    client = WebSocketTaskClient()

    def log_progress(p: float):
        print(f"Progress: {p}%")

    def log_status(s: str):
        print(f"Status: {s}")

    def log_line(line: str):
        print(f"Log: {line}")

    await client.connect_task(
        task_id,
        on_progress=log_progress,
        on_status=log_status,
        on_log=log_line,
    )


async def example_conversation_monitoring(conversation_id: str):
    """Example: Monitor a conversation for new messages."""
    client = WebSocketConversationClient()

    def on_new_message(msg: dict):
        print(f"{msg.get('role', 'unknown').upper()}: {msg.get('content', '')}")

    await client.connect_conversation(
        conversation_id,
        on_message=on_new_message,
    )


if __name__ == "__main__":
    # Example usage:
    # asyncio.run(example_task_monitoring("550e8400-e29b-41d4-a716-446655440000"))
    pass
