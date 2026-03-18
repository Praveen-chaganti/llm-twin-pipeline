"""Tests for WebSocket streaming (Phase 5)."""

import pytest
import asyncio
import json
from uuid import uuid4

from inference.chat.websocket_manager import WebSocketManager, get_websocket_manager
from inference.chat.models import TaskStatus


class MockWebSocket:
    """Mock WebSocket for testing."""

    def __init__(self):
        """Initialize mock WebSocket."""
        self.messages = []

    async def send_json(self, data: dict):
        """Record sent message."""
        self.messages.append(data)

    async def send_text(self, text: str):
        """Record sent text."""
        self.messages.append({"text": text})


class TestWebSocketManager:
    """Test WebSocket manager functionality."""

    @pytest.fixture
    def manager(self):
        """Create WebSocket manager."""
        return WebSocketManager()

    @pytest.fixture
    def mock_ws(self):
        """Create mock WebSocket."""
        return MockWebSocket()

    @pytest.mark.asyncio
    async def test_connect_task(self, manager, mock_ws):
        """Test connecting WebSocket for task monitoring."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        assert task_id in manager.active_connections
        assert mock_ws in manager.active_connections[task_id]

    @pytest.mark.asyncio
    async def test_disconnect_task(self, manager, mock_ws):
        """Test disconnecting WebSocket."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")
        manager.disconnect(mock_ws, task_id, resource_type="task")

        assert task_id not in manager.active_connections

    @pytest.mark.asyncio
    async def test_broadcast_task_update(self, manager, mock_ws):
        """Test broadcasting task update."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        await manager.broadcast_task_update(task_id, {
            "progress": 50.0,
            "status": "running",
        })

        assert len(mock_ws.messages) > 0
        assert mock_ws.messages[0]["type"] == "task_update"

    @pytest.mark.asyncio
    async def test_send_progress(self, manager, mock_ws):
        """Test sending progress update."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        await manager.send_progress(task_id, 75.0)

        assert len(mock_ws.messages) > 0
        data = mock_ws.messages[0]
        assert data["data"]["type"] == "progress"
        assert data["data"]["progress"] == 75.0

    @pytest.mark.asyncio
    async def test_send_status(self, manager, mock_ws):
        """Test sending status update."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        await manager.send_status(task_id, TaskStatus.RUNNING.value)

        assert len(mock_ws.messages) > 0
        data = mock_ws.messages[0]
        assert data["data"]["type"] == "status"
        assert data["data"]["status"] == "running"

    @pytest.mark.asyncio
    async def test_send_log(self, manager, mock_ws):
        """Test sending log line."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        await manager.send_log(task_id, "Training epoch 1...")

        assert len(mock_ws.messages) > 0
        data = mock_ws.messages[0]
        assert data["data"]["type"] == "log"
        assert "Training epoch 1" in data["data"]["log"]

    @pytest.mark.asyncio
    async def test_send_error(self, manager, mock_ws):
        """Test sending error message."""
        task_id = uuid4()

        await manager.connect(mock_ws, task_id, resource_type="task")

        await manager.send_error(task_id, "GPU out of memory")

        assert len(mock_ws.messages) > 0
        data = mock_ws.messages[0]
        assert data["data"]["type"] == "error"
        assert "GPU" in data["data"]["error"]

    def test_get_connection_count(self, manager, mock_ws):
        """Test getting connection count."""
        task_id = uuid4()

        assert manager.get_connection_count(task_id) == 0

        asyncio.run(manager.connect(mock_ws, task_id, resource_type="task"))

        assert manager.get_connection_count(task_id) == 1
        assert manager.get_connection_count() >= 1

    def test_get_active_resources(self, manager, mock_ws):
        """Test getting active resources."""
        task_id1 = uuid4()
        task_id2 = uuid4()

        asyncio.run(manager.connect(mock_ws, task_id1, resource_type="task"))

        resources = manager.get_active_resources("task")

        assert task_id1 in resources
        assert task_id2 not in resources

    @pytest.mark.asyncio
    async def test_multiple_clients_same_task(self, manager):
        """Test multiple clients watching same task."""
        task_id = uuid4()
        ws1 = MockWebSocket()
        ws2 = MockWebSocket()

        await manager.connect(ws1, task_id, resource_type="task")
        await manager.connect(ws2, task_id, resource_type="task")

        assert manager.get_connection_count(task_id) == 2

        await manager.send_progress(task_id, 50.0)

        # Both clients should receive update
        assert len(ws1.messages) > 0
        assert len(ws2.messages) > 0

    @pytest.mark.asyncio
    async def test_conversation_connection(self, manager, mock_ws):
        """Test conversation WebSocket connection."""
        conv_id = uuid4()

        await manager.connect(mock_ws, conv_id, resource_type="conversation")

        assert conv_id in manager.conversation_connections
        assert mock_ws in manager.conversation_connections[conv_id]

    @pytest.mark.asyncio
    async def test_broadcast_conversation_message(self, manager, mock_ws):
        """Test broadcasting message to conversation."""
        conv_id = uuid4()

        await manager.connect(mock_ws, conv_id, resource_type="conversation")

        await manager.broadcast_conversation_message(conv_id, {
            "role": "assistant",
            "content": "Hello!",
        })

        assert len(mock_ws.messages) > 0
        assert mock_ws.messages[0]["type"] == "message"

    def test_singleton_manager(self):
        """Test that get_websocket_manager returns singleton."""
        manager1 = get_websocket_manager()
        manager2 = get_websocket_manager()

        assert manager1 is manager2


class TestWebSocketIntegration:
    """Integration tests for WebSocket with task executor."""

    @pytest.mark.asyncio
    async def test_task_executor_sends_websocket_updates(self):
        """Test that task executor sends WebSocket updates."""
        # This would require a full integration test with executor
        # Simplified test here
        manager = WebSocketManager()
        mock_ws = MockWebSocket()

        task_id = uuid4()
        await manager.connect(mock_ws, task_id, resource_type="task")

        # Simulate task execution sequence
        await manager.send_status(task_id, "running")
        await manager.send_progress(task_id, 0.0)
        await manager.send_log(task_id, "Starting...")
        await manager.send_progress(task_id, 50.0)
        await manager.send_log(task_id, "Processing...")
        await manager.send_progress(task_id, 100.0)
        await manager.send_status(task_id, "completed")

        # Should have 7 messages (status, progress, log, progress, log, progress, status)
        assert len(mock_ws.messages) >= 7

        # Check message types
        types = [m.get("data", {}).get("type") for m in mock_ws.messages]
        assert "status" in types
        assert "progress" in types
        assert "log" in types


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
