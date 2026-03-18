"""Manager for conversation CRUD operations and history."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pymongo import MongoClient
from pymongo.collection import Collection

from config.settings import settings
from utils.logger import get_logger

from .models import Conversation, ChatMessage

log = get_logger(__name__)


class ConversationManager:
    """Manage conversations and chat messages in MongoDB."""

    def __init__(self):
        """Initialize MongoDB connection."""
        self.client = MongoClient(settings.mongo_uri)
        self.db = self.client[settings.mongo_db_name]
        self._ensure_collections()

    def _ensure_collections(self):
        """Ensure MongoDB collections exist with proper indexes."""
        # Conversations collection
        if "conversations" not in self.db.list_collection_names():
            self.db.create_collection("conversations")

        conversations = self.db["conversations"]
        conversations.create_index([("user_id", 1)])
        conversations.create_index([("created_at", -1)])
        conversations.create_index([("id", 1)], unique=True)

        # Chat messages collection
        if "chat_messages" not in self.db.list_collection_names():
            self.db.create_collection("chat_messages")

        messages = self.db["chat_messages"]
        messages.create_index([("conversation_id", 1)])
        messages.create_index([("created_at", -1)])
        messages.create_index([("id", 1)], unique=True)

        log.info("MongoDB collections ensured")

    @property
    def conversations_col(self) -> Collection:
        """Get conversations collection."""
        return self.db["conversations"]

    @property
    def messages_col(self) -> Collection:
        """Get chat messages collection."""
        return self.db["chat_messages"]

    # ── Conversation CRUD ────────────────────────────────────────

    def create_conversation(
        self,
        user_id: str,
        title: str,
        metadata: dict = None,
    ) -> Conversation:
        """Create a new conversation."""
        conv = Conversation(
            user_id=user_id,
            title=title,
            metadata=metadata or {},
        )

        doc = conv.model_dump(by_alias=True)
        doc["_id"] = str(conv.id)
        doc["id"] = str(conv.id)  # Store as both _id and id for compatibility
        self.conversations_col.insert_one(doc)

        log.info(f"Created conversation {conv.id} for user {user_id}")
        return conv

    def get_conversation(self, conversation_id: UUID | str) -> Optional[Conversation]:
        """Retrieve a conversation by ID."""
        conv_id = str(conversation_id)
        doc = self.conversations_col.find_one(
            {"$or": [{"_id": conv_id}, {"id": conv_id}]}
        )

        if not doc:
            return None

        doc["id"] = UUID(doc.get("id", doc.get("_id")))
        doc.pop("_id", None)
        return Conversation(**doc)

    def list_conversations(
        self,
        user_id: str,
        limit: int = 50,
        skip: int = 0,
    ) -> list[Conversation]:
        """List conversations for a user."""
        docs = list(
            self.conversations_col.find({"user_id": user_id})
            .sort("updated_at", -1)
            .skip(skip)
            .limit(limit)
        )

        conversations = []
        for doc in docs:
            doc["id"] = UUID(doc.get("id", doc.get("_id")))
            doc.pop("_id", None)
            conversations.append(Conversation(**doc))

        return conversations

    def update_conversation(
        self,
        conversation_id: UUID | str,
        title: str = None,
        metadata: dict = None,
    ) -> Optional[Conversation]:
        """Update conversation metadata."""
        conv_id = str(conversation_id)
        update_data = {"updated_at": datetime.utcnow()}

        if title:
            update_data["title"] = title
        if metadata:
            update_data["metadata"] = metadata

        self.conversations_col.update_one(
            {"$or": [{"_id": conv_id}, {"id": conv_id}]},
            {"$set": update_data},
        )

        return self.get_conversation(conversation_id)

    def delete_conversation(self, conversation_id: UUID | str) -> bool:
        """Delete a conversation and all its messages."""
        conv_id = str(conversation_id)

        # Delete all messages
        self.messages_col.delete_many({"conversation_id": conv_id})

        # Delete conversation
        result = self.conversations_col.delete_one(
            {"$or": [{"_id": conv_id}, {"id": conv_id}]}
        )

        log.info(f"Deleted conversation {conv_id}")
        return result.deleted_count > 0

    # ── Chat Messages ────────────────────────────────────────────

    def add_message(
        self,
        conversation_id: UUID | str,
        role: str,
        content: str,
        metadata: dict = None,
    ) -> ChatMessage:
        """Add a message to a conversation."""
        message = ChatMessage(
            conversation_id=UUID(str(conversation_id)),
            role=role,
            content=content,
            metadata=metadata or {},
        )

        doc = message.model_dump(by_alias=True)
        doc["_id"] = str(message.id)
        doc["id"] = str(message.id)
        doc["conversation_id"] = str(message.conversation_id)
        self.messages_col.insert_one(doc)

        # Update conversation's updated_at
        self.update_conversation(conversation_id)

        return message

    def get_conversation_history(
        self,
        conversation_id: UUID | str,
        limit: int = 20,
        skip: int = 0,
    ) -> list[ChatMessage]:
        """Get message history for a conversation."""
        conv_id = str(conversation_id)
        docs = list(
            self.messages_col.find({"conversation_id": conv_id})
            .sort("created_at", 1)
            .skip(skip)
            .limit(limit)
        )

        messages = []
        for doc in docs:
            doc["id"] = UUID(doc.get("id", doc.get("_id")))
            doc["conversation_id"] = UUID(doc["conversation_id"])
            doc.pop("_id", None)
            messages.append(ChatMessage(**doc))

        return messages

    def get_last_messages(
        self,
        conversation_id: UUID | str,
        limit: int = 10,
    ) -> list[ChatMessage]:
        """Get last N messages for context."""
        conv_id = str(conversation_id)
        docs = list(
            self.messages_col.find({"conversation_id": conv_id})
            .sort("created_at", -1)
            .limit(limit)
        )

        messages = []
        for doc in reversed(docs):  # Reverse to maintain chronological order
            doc["id"] = UUID(doc.get("id", doc.get("_id")))
            doc["conversation_id"] = UUID(doc["conversation_id"])
            doc.pop("_id", None)
            messages.append(ChatMessage(**doc))

        return messages

    def delete_messages(self, conversation_id: UUID | str) -> int:
        """Delete all messages in a conversation."""
        conv_id = str(conversation_id)
        result = self.messages_col.delete_many({"conversation_id": conv_id})
        return result.deleted_count
