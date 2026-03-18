"""WebSocket connection manager for real-time task monitoring."""

import asyncio
import json
from typing import Set, Optional, Dict, Any
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect
from utils.logger import get_logger

log = get_logger(__name__)


class WebSocketManager:
    """Manage WebSocket connections for real-time updates."""

    def __init__(self):
        """Initialize WebSocket manager."""
        # Map task_id -> set of connected WebSocket clients
        self.active_connections: Dict[UUID, Set[WebSocket]] = {}
        # Map conversation_id -> set of connected WebSocket clients
        self.conversation_connections: Dict[UUID, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, resource_id: UUID, resource_type: str = "task"):
        """Connect a WebSocket client.

        Args:
            websocket: WebSocket connection
            resource_id: Task ID or conversation ID
            resource_type: "task" or "conversation"
        """
        await websocket.accept()

        if resource_type == "task":
            if resource_id not in self.active_connections:
                self.active_connections[resource_id] = set()
            self.active_connections[resource_id].add(websocket)
            log.info(f"WebSocket connected for task {resource_id}")

        elif resource_type == "conversation":
            if resource_id not in self.conversation_connections:
                self.conversation_connections[resource_id] = set()
            self.conversation_connections[resource_id].add(websocket)
            log.info(f"WebSocket connected for conversation {resource_id}")

    def disconnect(self, websocket: WebSocket, resource_id: UUID, resource_type: str = "task"):
        """Disconnect a WebSocket client.

        Args:
            websocket: WebSocket connection
            resource_id: Task ID or conversation ID
            resource_type: "task" or "conversation"
        """
        if resource_type == "task":
            if resource_id in self.active_connections:
                self.active_connections[resource_id].discard(websocket)
                if not self.active_connections[resource_id]:
                    del self.active_connections[resource_id]
                log.info(f"WebSocket disconnected from task {resource_id}")

        elif resource_type == "conversation":
            if resource_id in self.conversation_connections:
                self.conversation_connections[resource_id].discard(websocket)
                if not self.conversation_connections[resource_id]:
                    del self.conversation_connections[resource_id]
                log.info(f"WebSocket disconnected from conversation {resource_id}")

    async def broadcast_task_update(
        self,
        task_id: UUID,
        update: Dict[str, Any],
    ):
        """Broadcast update to all clients watching a task.

        Args:
            task_id: Task ID
            update: Update data (progress, status, log, etc.)
        """
        if task_id not in self.active_connections:
            return

        disconnected = set()

        for websocket in self.active_connections[task_id]:
            try:
                await websocket.send_json({
                    "type": "task_update",
                    "task_id": str(task_id),
                    "timestamp": update.get("timestamp"),
                    "data": update,
                })
            except Exception as e:
                log.error(f"Error broadcasting to task {task_id}: {e}")
                disconnected.add(websocket)

        # Clean up disconnected clients
        for ws in disconnected:
            self.disconnect(ws, task_id, "task")

    async def broadcast_conversation_message(
        self,
        conversation_id: UUID,
        message: Dict[str, Any],
    ):
        """Broadcast message to all clients in a conversation.

        Args:
            conversation_id: Conversation ID
            message: Message data (role, content, etc.)
        """
        if conversation_id not in self.conversation_connections:
            return

        disconnected = set()

        for websocket in self.conversation_connections[conversation_id]:
            try:
                await websocket.send_json({
                    "type": "message",
                    "conversation_id": str(conversation_id),
                    "data": message,
                })
            except Exception as e:
                log.error(f"Error broadcasting to conversation {conversation_id}: {e}")
                disconnected.add(websocket)

        # Clean up disconnected clients
        for ws in disconnected:
            self.disconnect(ws, conversation_id, "conversation")

    async def send_log(
        self,
        task_id: UUID,
        log_line: str,
        timestamp: Optional[str] = None,
    ):
        """Send log line to all clients watching a task.

        Args:
            task_id: Task ID
            log_line: Log message
            timestamp: Timestamp of log
        """
        await self.broadcast_task_update(task_id, {
            "type": "log",
            "log": log_line,
            "timestamp": timestamp,
        })

    async def send_progress(
        self,
        task_id: UUID,
        progress: float,
        timestamp: Optional[str] = None,
    ):
        """Send progress update to all clients watching a task.

        Args:
            task_id: Task ID
            progress: Progress percentage (0-100)
            timestamp: Timestamp of update
        """
        await self.broadcast_task_update(task_id, {
            "type": "progress",
            "progress": progress,
            "timestamp": timestamp,
        })

    async def send_status(
        self,
        task_id: UUID,
        status: str,
        timestamp: Optional[str] = None,
    ):
        """Send status update to all clients watching a task.

        Args:
            task_id: Task ID
            status: Task status (pending, running, completed, failed)
            timestamp: Timestamp of update
        """
        await self.broadcast_task_update(task_id, {
            "type": "status",
            "status": status,
            "timestamp": timestamp,
        })

    async def send_error(
        self,
        task_id: UUID,
        error: str,
        timestamp: Optional[str] = None,
    ):
        """Send error to all clients watching a task.

        Args:
            task_id: Task ID
            error: Error message
            timestamp: Timestamp of error
        """
        await self.broadcast_task_update(task_id, {
            "type": "error",
            "error": error,
            "timestamp": timestamp,
        })

    def get_connection_count(self, resource_id: UUID = None, resource_type: str = "task") -> int:
        """Get number of connected clients.

        Args:
            resource_id: Specific resource ID (if None, return total)
            resource_type: "task" or "conversation"

        Returns:
            Number of connected clients
        """
        if resource_id:
            if resource_type == "task":
                return len(self.active_connections.get(resource_id, set()))
            else:
                return len(self.conversation_connections.get(resource_id, set()))
        else:
            total = sum(len(v) for v in self.active_connections.values())
            total += sum(len(v) for v in self.conversation_connections.values())
            return total

    def get_active_resources(self, resource_type: str = "task") -> list[UUID]:
        """Get list of resources with active connections.

        Args:
            resource_type: "task" or "conversation"

        Returns:
            List of resource IDs
        """
        if resource_type == "task":
            return list(self.active_connections.keys())
        else:
            return list(self.conversation_connections.keys())


# Global WebSocket manager instance
_ws_manager: Optional[WebSocketManager] = None


def get_websocket_manager() -> WebSocketManager:
    """Get or create global WebSocket manager."""
    global _ws_manager

    if _ws_manager is None:
        _ws_manager = WebSocketManager()
        log.info("Initialized WebSocketManager")

    return _ws_manager
