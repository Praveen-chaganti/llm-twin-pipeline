"""Data models for chat, conversations, and tasks."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskType(str, Enum):
    """Types of tasks that can be executed."""
    COLLECT_DATA = "collect_data"
    FINE_TUNE = "fine_tune"
    EVALUATE = "evaluate"
    OPTIMIZE = "optimize"
    INFERENCE = "inference"
    CDC = "cdc"
    STREAMING = "streaming"
    MONITORING = "monitoring"


class ChatMessage(BaseModel):
    """A single message in a conversation."""
    id: UUID = Field(default_factory=uuid4)
    conversation_id: UUID
    role: str = Field(description="'user' or 'assistant'")
    content: str = Field(description="Message content")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict, description="Additional context")

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
        }


class Conversation(BaseModel):
    """A conversation thread."""
    id: UUID = Field(default_factory=uuid4)
    user_id: str = Field(description="User identifier")
    title: str = Field(description="Conversation title/topic")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict)

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
        }


class Task(BaseModel):
    """A background task that executes pipeline operations."""
    id: UUID = Field(default_factory=uuid4)
    conversation_id: UUID = Field(description="Associated conversation")
    task_type: TaskType
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    progress: float = Field(default=0.0, ge=0.0, le=100.0)
    parameters: dict = Field(default_factory=dict, description="Task parameters")
    result: Optional[dict] = Field(default=None, description="Task result/output")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    logs: list[str] = Field(default_factory=list, description="Execution logs")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
            TaskStatus: lambda v: v.value,
            TaskType: lambda v: v.value,
        }


# API Request/Response Models

class ConversationCreateRequest(BaseModel):
    """Request to create a conversation."""
    user_id: str
    title: str
    metadata: dict = Field(default_factory=dict)


class ChatRequest(BaseModel):
    """Request to send a message."""
    conversation_id: UUID | str
    message: str
    metadata: dict = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Response from chat endpoint."""
    message_id: UUID
    conversation_id: UUID
    response: str
    task_id: Optional[UUID] = None
    task_type: Optional[str] = None
    status: str = "completed"
    created_at: datetime

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
        }


class TaskStatusResponse(BaseModel):
    """Response with task status."""
    task_id: UUID
    status: str
    progress: float
    logs: list[str]
    result: Optional[dict] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        json_encoders = {
            UUID: str,
            datetime: lambda v: v.isoformat(),
        }
