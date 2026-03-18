"""Manager for task CRUD operations and status tracking."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pymongo import MongoClient
from pymongo.collection import Collection

from config.settings import settings
from utils.logger import get_logger

from .models import Task, TaskStatus, TaskType

log = get_logger(__name__)


class TaskManager:
    """Manage background tasks in MongoDB."""

    def __init__(self):
        """Initialize MongoDB connection."""
        self.client = MongoClient(settings.mongo_uri)
        self.db = self.client[settings.mongo_db_name]
        self._ensure_collections()

    def _ensure_collections(self):
        """Ensure MongoDB collections exist with proper indexes."""
        if "tasks" not in self.db.list_collection_names():
            self.db.create_collection("tasks")

        tasks = self.db["tasks"]
        tasks.create_index([("conversation_id", 1)])
        tasks.create_index([("status", 1)])
        tasks.create_index([("created_at", -1)])
        tasks.create_index([("id", 1)], unique=True)

        log.info("Tasks collection ensured")

    @property
    def tasks_col(self) -> Collection:
        """Get tasks collection."""
        return self.db["tasks"]

    # ── Task CRUD ────────────────────────────────────────────────

    def create_task(
        self,
        conversation_id: UUID | str,
        task_type: TaskType | str,
        parameters: dict = None,
    ) -> Task:
        """Create a new task."""
        task = Task(
            conversation_id=UUID(str(conversation_id)),
            task_type=TaskType(task_type),
            parameters=parameters or {},
        )

        doc = task.model_dump(by_alias=True)
        doc["_id"] = str(task.id)
        doc["id"] = str(task.id)
        doc["conversation_id"] = str(task.conversation_id)
        doc["status"] = task.status.value
        doc["task_type"] = task.task_type.value
        self.tasks_col.insert_one(doc)

        log.info(f"Created task {task.id} ({task.task_type.value})")
        return task

    def get_task(self, task_id: UUID | str) -> Optional[Task]:
        """Retrieve a task by ID."""
        task_id_str = str(task_id)
        doc = self.tasks_col.find_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]}
        )

        if not doc:
            return None

        doc["id"] = UUID(doc.get("id", doc.get("_id")))
        doc["conversation_id"] = UUID(doc["conversation_id"])
        doc["status"] = TaskStatus(doc["status"])
        doc["task_type"] = TaskType(doc["task_type"])
        doc.pop("_id", None)
        return Task(**doc)

    def list_tasks(
        self,
        conversation_id: UUID | str = None,
        status: TaskStatus | str = None,
        limit: int = 50,
        skip: int = 0,
    ) -> list[Task]:
        """List tasks with optional filters."""
        query = {}

        if conversation_id:
            query["conversation_id"] = str(conversation_id)

        if status:
            status_val = status.value if isinstance(status, TaskStatus) else status
            query["status"] = status_val

        docs = list(
            self.tasks_col.find(query)
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        tasks = []
        for doc in docs:
            doc["id"] = UUID(doc.get("id", doc.get("_id")))
            doc["conversation_id"] = UUID(doc["conversation_id"])
            doc["status"] = TaskStatus(doc["status"])
            doc["task_type"] = TaskType(doc["task_type"])
            doc.pop("_id", None)
            tasks.append(Task(**doc))

        return tasks

    def update_task_status(
        self,
        task_id: UUID | str,
        status: TaskStatus | str,
    ) -> Optional[Task]:
        """Update task status."""
        task_id_str = str(task_id)
        status_val = status.value if isinstance(status, TaskStatus) else status

        update_data = {"status": status_val}

        if status_val == TaskStatus.RUNNING.value:
            update_data["started_at"] = datetime.utcnow()
        elif status_val in [TaskStatus.COMPLETED.value, TaskStatus.FAILED.value]:
            update_data["completed_at"] = datetime.utcnow()

        self.tasks_col.update_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
            {"$set": update_data},
        )

        return self.get_task(task_id)

    def update_task_progress(
        self,
        task_id: UUID | str,
        progress: float,
        log_line: str = None,
    ) -> Optional[Task]:
        """Update task progress and optionally add a log line."""
        task_id_str = str(task_id)
        update_data = {"progress": min(100.0, max(0.0, progress))}

        if log_line:
            update_data["$push"] = {"logs": log_line}
            self.tasks_col.update_one(
                {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
                {"$set": update_data, "$push": {"logs": log_line}},
            )
        else:
            self.tasks_col.update_one(
                {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
                {"$set": update_data},
            )

        return self.get_task(task_id)

    def add_log(self, task_id: UUID | str, log_line: str) -> Optional[Task]:
        """Add a log line to task logs."""
        task_id_str = str(task_id)
        self.tasks_col.update_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
            {"$push": {"logs": log_line}},
        )
        return self.get_task(task_id)

    def set_task_result(
        self,
        task_id: UUID | str,
        result: dict,
        status: TaskStatus | str = TaskStatus.COMPLETED,
    ) -> Optional[Task]:
        """Set task result and mark as completed."""
        task_id_str = str(task_id)
        status_val = status.value if isinstance(status, TaskStatus) else status

        self.tasks_col.update_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
            {
                "$set": {
                    "result": result,
                    "status": status_val,
                    "completed_at": datetime.utcnow(),
                }
            },
        )

        return self.get_task(task_id)

    def set_task_error(
        self,
        task_id: UUID | str,
        error: str,
    ) -> Optional[Task]:
        """Mark task as failed with error message."""
        task_id_str = str(task_id)

        self.tasks_col.update_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]},
            {
                "$set": {
                    "error": error,
                    "status": TaskStatus.FAILED.value,
                    "completed_at": datetime.utcnow(),
                }
            },
        )

        return self.get_task(task_id)

    def delete_task(self, task_id: UUID | str) -> bool:
        """Delete a task."""
        task_id_str = str(task_id)
        result = self.tasks_col.delete_one(
            {"$or": [{"_id": task_id_str}, {"id": task_id_str}]}
        )
        log.info(f"Deleted task {task_id_str}")
        return result.deleted_count > 0

    def get_active_tasks(self) -> list[Task]:
        """Get all pending and running tasks."""
        return self.list_tasks(
            status=None,  # Will filter in query
        )

    # ── Statistics ───────────────────────────────────────────────

    def get_task_stats(self, conversation_id: UUID | str = None) -> dict:
        """Get task statistics."""
        query = {}
        if conversation_id:
            query["conversation_id"] = str(conversation_id)

        total = self.tasks_col.count_documents(query)
        pending = self.tasks_col.count_documents({**query, "status": TaskStatus.PENDING.value})
        running = self.tasks_col.count_documents({**query, "status": TaskStatus.RUNNING.value})
        completed = self.tasks_col.count_documents({**query, "status": TaskStatus.COMPLETED.value})
        failed = self.tasks_col.count_documents({**query, "status": TaskStatus.FAILED.value})

        return {
            "total": total,
            "pending": pending,
            "running": running,
            "completed": completed,
            "failed": failed,
        }
