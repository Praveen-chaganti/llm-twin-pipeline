"""Tests for chat infrastructure (Phase 1)."""

import pytest
from uuid import uuid4
from datetime import datetime

from inference.chat import ConversationManager, TaskManager
from inference.chat.models import Task, TaskStatus, TaskType, Conversation, ChatMessage


class TestConversationManager:
    """Test ConversationManager CRUD operations."""

    @pytest.fixture
    def manager(self):
        """Initialize ConversationManager."""
        return ConversationManager()

    def test_create_conversation(self, manager):
        """Test creating a conversation."""
        user_id = "test_user_123"
        title = "Test Conversation"

        conv = manager.create_conversation(user_id, title)

        assert conv.user_id == user_id
        assert conv.title == title
        assert conv.id is not None
        assert conv.created_at is not None

    def test_get_conversation(self, manager):
        """Test retrieving a conversation."""
        user_id = "test_user_456"
        title = "Another Conversation"

        created_conv = manager.create_conversation(user_id, title)
        retrieved_conv = manager.get_conversation(created_conv.id)

        assert retrieved_conv is not None
        assert retrieved_conv.id == created_conv.id
        assert retrieved_conv.user_id == user_id

    def test_list_conversations(self, manager):
        """Test listing conversations."""
        user_id = "test_user_789"

        # Create multiple conversations
        for i in range(3):
            manager.create_conversation(user_id, f"Conversation {i}")

        convs = manager.list_conversations(user_id)

        assert len(convs) >= 3
        assert all(c.user_id == user_id for c in convs)

    def test_update_conversation(self, manager):
        """Test updating conversation metadata."""
        conv = manager.create_conversation("user_1", "Original Title")

        updated_conv = manager.update_conversation(
            conv.id,
            title="Updated Title",
            metadata={"key": "value"},
        )

        assert updated_conv.title == "Updated Title"
        assert updated_conv.metadata == {"key": "value"}

    def test_add_message(self, manager):
        """Test adding a message to a conversation."""
        conv = manager.create_conversation("user_1", "Test Conv")

        msg = manager.add_message(
            conversation_id=conv.id,
            role="user",
            content="Hello!",
        )

        assert msg.conversation_id == conv.id
        assert msg.role == "user"
        assert msg.content == "Hello!"
        assert msg.id is not None

    def test_get_conversation_history(self, manager):
        """Test retrieving conversation history."""
        conv = manager.create_conversation("user_1", "Test Conv")

        # Add multiple messages
        manager.add_message(conv.id, "user", "Message 1")
        manager.add_message(conv.id, "assistant", "Response 1")
        manager.add_message(conv.id, "user", "Message 2")

        history = manager.get_conversation_history(conv.id)

        assert len(history) == 3
        assert history[0].content == "Message 1"
        assert history[1].role == "assistant"
        assert history[2].content == "Message 2"

    def test_get_last_messages(self, manager):
        """Test retrieving last N messages."""
        conv = manager.create_conversation("user_1", "Test Conv")

        # Add 5 messages
        for i in range(5):
            manager.add_message(conv.id, "user", f"Message {i}")

        last_3 = manager.get_last_messages(conv.id, limit=3)

        assert len(last_3) == 3
        assert last_3[-1].content == "Message 4"  # Last message

    def test_delete_conversation(self, manager):
        """Test deleting a conversation."""
        conv = manager.create_conversation("user_1", "Test Conv")
        manager.add_message(conv.id, "user", "Test message")

        success = manager.delete_conversation(conv.id)

        assert success
        assert manager.get_conversation(conv.id) is None


class TestTaskManager:
    """Test TaskManager CRUD operations."""

    @pytest.fixture
    def manager(self):
        """Initialize TaskManager."""
        return TaskManager()

    def test_create_task(self, manager):
        """Test creating a task."""
        conv_id = uuid4()
        task = manager.create_task(
            conversation_id=conv_id,
            task_type=TaskType.COLLECT_DATA,
            parameters={"sources": ["medium", "github"]},
        )

        assert task.conversation_id == conv_id
        assert task.task_type == TaskType.COLLECT_DATA
        assert task.status == TaskStatus.PENDING
        assert task.progress == 0.0

    def test_get_task(self, manager):
        """Test retrieving a task."""
        conv_id = uuid4()
        created_task = manager.create_task(conv_id, TaskType.FINE_TUNE)

        retrieved_task = manager.get_task(created_task.id)

        assert retrieved_task is not None
        assert retrieved_task.id == created_task.id
        assert retrieved_task.task_type == TaskType.FINE_TUNE

    def test_list_tasks(self, manager):
        """Test listing tasks."""
        conv_id = uuid4()

        # Create multiple tasks
        for i in range(3):
            manager.create_task(conv_id, TaskType.COLLECT_DATA)

        tasks = manager.list_tasks(conversation_id=conv_id)

        assert len(tasks) >= 3
        assert all(t.conversation_id == conv_id for t in tasks)

    def test_update_task_status(self, manager):
        """Test updating task status."""
        task = manager.create_task(uuid4(), TaskType.FINE_TUNE)

        updated = manager.update_task_status(task.id, TaskStatus.RUNNING)

        assert updated.status == TaskStatus.RUNNING
        assert updated.started_at is not None

    def test_update_task_progress(self, manager):
        """Test updating task progress."""
        task = manager.create_task(uuid4(), TaskType.FINE_TUNE)

        updated = manager.update_task_progress(task.id, 50.0)

        assert updated.progress == 50.0

    def test_add_log(self, manager):
        """Test adding logs to a task."""
        task = manager.create_task(uuid4(), TaskType.COLLECT_DATA)

        manager.add_log(task.id, "Started collection")
        manager.add_log(task.id, "Processing documents")

        updated_task = manager.get_task(task.id)

        assert len(updated_task.logs) >= 2
        assert "Started collection" in updated_task.logs

    def test_set_task_result(self, manager):
        """Test setting task result."""
        task = manager.create_task(uuid4(), TaskType.COLLECT_DATA)

        result = {"documents_collected": 150, "sources": ["medium", "github"]}
        updated = manager.set_task_result(task.id, result)

        assert updated.status == TaskStatus.COMPLETED
        assert updated.result == result
        assert updated.completed_at is not None

    def test_set_task_error(self, manager):
        """Test marking task as failed."""
        task = manager.create_task(uuid4(), TaskType.FINE_TUNE)

        error_msg = "GPU out of memory"
        updated = manager.set_task_error(task.id, error_msg)

        assert updated.status == TaskStatus.FAILED
        assert updated.error == error_msg

    def test_get_task_stats(self, manager):
        """Test getting task statistics."""
        conv_id = uuid4()

        # Create tasks with different statuses
        t1 = manager.create_task(conv_id, TaskType.COLLECT_DATA)
        t2 = manager.create_task(conv_id, TaskType.FINE_TUNE)

        manager.update_task_status(t1.id, TaskStatus.RUNNING)
        manager.set_task_result(t2.id, {"success": True})

        stats = manager.get_task_stats(conv_id)

        assert stats["total"] >= 2
        assert stats["running"] >= 1
        assert stats["completed"] >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
