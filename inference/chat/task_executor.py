"""Parallel task executor for running pipeline operations."""

import asyncio
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional
from uuid import UUID

from config.settings import settings
from utils.logger import get_logger

from .models import TaskType, TaskStatus
from .task_manager import TaskManager
from .websocket_manager import get_websocket_manager

log = get_logger(__name__)


class TaskExecutor:
    """Execute tasks in parallel with configurable concurrency."""

    def __init__(self, max_workers: int = 5, task_manager: Optional[TaskManager] = None):
        """Initialize task executor.

        Args:
            max_workers: Maximum concurrent tasks (default 5)
            task_manager: TaskManager instance for status updates
        """
        self.max_workers = max_workers
        self.task_manager = task_manager or TaskManager()
        self.running_tasks: dict[UUID, asyncio.Task] = {}
        self.semaphore = asyncio.Semaphore(max_workers)
        self.ws_manager = get_websocket_manager()

        # Task handlers mapping
        self.handlers = {
            TaskType.COLLECT_DATA: self._execute_collection,
            TaskType.FINE_TUNE: self._execute_fine_tuning,
            TaskType.EVALUATE: self._execute_evaluation,
            TaskType.OPTIMIZE: self._execute_optimization,
            TaskType.INFERENCE: self._execute_inference,
            TaskType.CDC: self._execute_cdc,
            TaskType.STREAMING: self._execute_streaming,
            TaskType.MONITORING: self._execute_monitoring,
        }

    async def execute(self, task_id: UUID | str) -> dict:
        """Execute a task asynchronously.

        Args:
            task_id: Task ID to execute

        Returns:
            Task result dictionary
        """
        task_id = UUID(str(task_id))

        async with self.semaphore:
            try:
                self.running_tasks[task_id] = asyncio.current_task()

                # Get task details
                task = self.task_manager.get_task(task_id)
                if not task:
                    log.error(f"Task {task_id} not found")
                    return {"error": "Task not found"}

                # Update status to running
                self.task_manager.update_task_status(task_id, TaskStatus.RUNNING)
                await self.ws_manager.send_status(task_id, TaskStatus.RUNNING.value)
                log.info(f"Executing task {task_id} ({task.task_type.value})")

                # Get handler for task type
                handler = self.handlers.get(task.task_type)
                if not handler:
                    error = f"Unknown task type: {task.task_type.value}"
                    log.error(error)
                    self.task_manager.set_task_error(task_id, error)
                    return {"error": error}

                # Execute handler
                result = await handler(task_id, task.parameters)

                # Mark as completed
                self.task_manager.set_task_result(task_id, result, TaskStatus.COMPLETED)
                await self.ws_manager.send_status(task_id, TaskStatus.COMPLETED.value)
                await self.ws_manager.send_progress(task_id, 100.0)
                log.info(f"Task {task_id} completed successfully")

                return result

            except Exception as e:
                error = f"{type(e).__name__}: {str(e)}"
                log.error(f"Task {task_id} failed: {error}")
                self.task_manager.set_task_error(task_id, error)
                await self.ws_manager.send_error(task_id, error)
                await self.ws_manager.send_status(task_id, TaskStatus.FAILED.value)
                return {"error": error}

            finally:
                self.running_tasks.pop(task_id, None)

    async def _run_script(
        self,
        script_path: str,
        task_id: UUID,
        args: list[str] = None,
    ) -> dict:
        """Run a Python script via subprocess.

        Args:
            script_path: Python script path (e.g., "scripts.run_fine_tuning")
            task_id: Task ID for progress tracking
            args: Additional command-line arguments

        Returns:
            Result dictionary with output and return code
        """
        try:
            # Build command
            cmd = [
                "python",
                "-m",
                script_path,
            ]
            if args:
                cmd.extend(args)

            self.task_manager.add_log(task_id, f"Starting: {' '.join(cmd)}")

            # Run subprocess with output streaming
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(settings.output_dir.parent.parent),  # Project root
            )

            # Stream stdout and stderr
            stdout_lines = []
            stderr_lines = []

            # Create tasks for reading streams
            async def read_stream(stream, callback):
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                    line_str = line.decode().strip()
                    if line_str:
                        callback(line_str)
                        self.task_manager.add_log(task_id, line_str)

            async def read_stream_with_ws(stream, callback):
                while True:
                    line = await stream.readline()
                    if not line:
                        break
                    line_str = line.decode().strip()
                    if line_str:
                        callback(line_str)
                        self.task_manager.add_log(task_id, line_str)
                        await self.ws_manager.send_log(task_id, line_str)

            if process.stdout:
                asyncio.create_task(read_stream_with_ws(process.stdout, stdout_lines.append))
            if process.stderr:
                asyncio.create_task(read_stream_with_ws(process.stderr, stderr_lines.append))

            # Wait for completion
            return_code = await process.wait()

            self.task_manager.add_log(task_id, f"Script exited with code: {return_code}")

            return {
                "return_code": return_code,
                "success": return_code == 0,
                "stdout_lines": len(stdout_lines),
                "stderr_lines": len(stderr_lines),
            }

        except Exception as e:
            error = f"Script execution error: {str(e)}"
            self.task_manager.add_log(task_id, error)
            raise

    # ── Task-Specific Handlers ───────────────────────────────────

    async def _execute_collection(self, task_id: UUID, params: dict) -> dict:
        """Execute data collection phase."""
        self.task_manager.add_log(task_id, "Phase 1: Starting data collection...")

        # Build command-line arguments from parameters
        args = []
        if "sources" in params:
            sources = params["sources"]
            if isinstance(sources, list):
                args.extend([f"--sources={s}" for s in sources])

        result = await self._run_script("scripts.run_collection", task_id, args)

        self.task_manager.update_task_progress(task_id, 100.0)
        return result

    async def _execute_fine_tuning(self, task_id: UUID, params: dict) -> dict:
        """Execute fine-tuning phase."""
        self.task_manager.add_log(task_id, "Phase 6: Starting fine-tuning...")
        self.task_manager.update_task_progress(task_id, 10.0, "Loading dataset...")

        args = []
        if "epochs" in params:
            args.append(f"--epochs={params['epochs']}")
        if "batch_size" in params:
            args.append(f"--batch-size={params['batch_size']}")
        if "dataset_size" in params:
            args.append(f"--dataset-size={params['dataset_size']}")

        result = await self._run_script("scripts.run_fine_tuning", task_id, args)

        self.task_manager.update_task_progress(task_id, 100.0, "Fine-tuning completed!")
        return result

    async def _execute_evaluation(self, task_id: UUID, params: dict) -> dict:
        """Execute model evaluation phase."""
        self.task_manager.add_log(task_id, "Phase 7: Starting evaluation...")
        self.task_manager.update_task_progress(task_id, 10.0, "Generating test samples...")

        result = await self._run_script("scripts.run_evaluation", task_id)

        self.task_manager.update_task_progress(task_id, 100.0, "Evaluation completed!")
        return result

    async def _execute_optimization(self, task_id: UUID, params: dict) -> dict:
        """Execute model optimization phase."""
        self.task_manager.add_log(task_id, "Phase 8: Starting optimization...")

        args = []
        if "bits" in params:
            args.append(f"--bits={params['bits']}")

        result = await self._run_script("scripts.run_optimization", task_id, args)

        self.task_manager.update_task_progress(task_id, 100.0, "Optimization completed!")
        return result

    async def _execute_inference(self, task_id: UUID, params: dict) -> dict:
        """Execute inference server startup."""
        self.task_manager.add_log(task_id, "Phase 9: Starting inference server...")
        self.task_manager.update_task_progress(task_id, 50.0, "Loading model...")

        # Note: This runs continuously, so we don't wait for completion
        # In production, you'd want to spawn this in a separate process
        args = []
        if "host" in params:
            args.append(f"--host={params['host']}")
        if "port" in params:
            args.append(f"--port={params['port']}")

        result = await self._run_script("scripts.run_inference_server", task_id, args)

        self.task_manager.update_task_progress(task_id, 100.0, "Inference server ready!")
        return result

    async def _execute_cdc(self, task_id: UUID, params: dict) -> dict:
        """Execute Change Data Capture."""
        self.task_manager.add_log(task_id, "Phase 3: Starting CDC watcher...")

        result = await self._run_script("scripts.run_cdc", task_id)

        return result

    async def _execute_streaming(self, task_id: UUID, params: dict) -> dict:
        """Execute Bytewax streaming ingestion."""
        self.task_manager.add_log(task_id, "Phase 2: Starting streaming ingestion...")
        self.task_manager.update_task_progress(task_id, 50.0, "Initializing Bytewax flow...")

        result = await self._run_script("scripts.run_streaming", task_id)

        return result

    async def _execute_monitoring(self, task_id: UUID, params: dict) -> dict:
        """Execute monitoring dashboard."""
        self.task_manager.add_log(task_id, "Phase 10: Starting monitoring...")

        result = await self._run_script("scripts.run_monitoring", task_id)

        return result

    # ── Utilities ────────────────────────────────────────────────

    def get_running_tasks(self) -> list[UUID]:
        """Get list of currently running task IDs."""
        return list(self.running_tasks.keys())

    def get_task_count(self) -> int:
        """Get count of running tasks."""
        return len(self.running_tasks)

    async def cancel_task(self, task_id: UUID | str) -> bool:
        """Cancel a running task.

        Args:
            task_id: Task ID to cancel

        Returns:
            True if task was cancelled, False if not running
        """
        task_id = UUID(str(task_id))

        if task_id not in self.running_tasks:
            log.warning(f"Task {task_id} not running")
            return False

        task = self.running_tasks[task_id]
        task.cancel()

        error = "Task cancelled by user"
        self.task_manager.set_task_error(task_id, error)
        self.task_manager.add_log(task_id, error)

        log.info(f"Cancelled task {task_id}")
        return True

    async def wait_for_task(self, task_id: UUID | str, timeout: int = None) -> dict:
        """Wait for a task to complete.

        Args:
            task_id: Task ID to wait for
            timeout: Timeout in seconds

        Returns:
            Task result or error dict
        """
        task_id = UUID(str(task_id))

        try:
            if task_id in self.running_tasks:
                task = self.running_tasks[task_id]
                result = await asyncio.wait_for(task, timeout=timeout)
                return result
            else:
                # Task not currently running, check DB
                task = self.task_manager.get_task(task_id)
                if task:
                    return {"task_id": str(task_id), "status": task.status.value}
                return {"error": "Task not found"}

        except asyncio.TimeoutError:
            return {"error": f"Task timeout after {timeout} seconds"}
        except asyncio.CancelledError:
            return {"error": "Task was cancelled"}


# ── Global executor instance ────────────────────────────────────

_executor: Optional[TaskExecutor] = None


def get_executor(task_manager: Optional[TaskManager] = None) -> TaskExecutor:
    """Get or create global task executor."""
    global _executor

    if _executor is None:
        _executor = TaskExecutor(max_workers=5, task_manager=task_manager)
        log.info("Initialized TaskExecutor with 5 workers")

    return _executor
