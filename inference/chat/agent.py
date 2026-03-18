"""LLM Agent for interpreting user requests and executing tools."""

import json
from typing import Optional
from uuid import UUID

from inference.serving.model_server import ModelServer
from utils.logger import get_logger

from .conversation_manager import ConversationManager
from .task_manager import TaskManager
from .task_executor import TaskExecutor, get_executor
from .tools import TOOLS_SCHEMA, validate_tool_parameters, get_tool_by_name
from .models import TaskType

log = get_logger(__name__)


class TaskAgent:
    """Agent that interprets user requests and executes tasks."""

    def __init__(
        self,
        model_server: Optional[ModelServer] = None,
        conversation_manager: Optional[ConversationManager] = None,
        task_manager: Optional[TaskManager] = None,
        executor: Optional[TaskExecutor] = None,
    ):
        """Initialize agent.

        Args:
            model_server: Model server for LLM inference
            conversation_manager: Conversation manager
            task_manager: Task manager
            executor: Task executor
        """
        self.model_server = model_server
        self.conversation_manager = conversation_manager or ConversationManager()
        self.task_manager = task_manager or TaskManager()
        self.executor = executor or get_executor(self.task_manager)

    async def process_message(
        self,
        conversation_id: UUID | str,
        user_message: str,
    ) -> dict:
        """Process a user message and determine action.

        Args:
            conversation_id: Conversation ID
            user_message: User's message

        Returns:
            Response dict with message, task_id, and status
        """
        conversation_id = UUID(str(conversation_id))

        try:
            # Get conversation context
            history = self.conversation_manager.get_last_messages(conversation_id, limit=10)
            context = self._build_context(history)

            # Build prompt for LLM
            prompt = self._build_agent_prompt(user_message, context)

            # Call LLM for tool selection
            if self.model_server:
                response = self.model_server.generate(
                    prompt=prompt,
                    max_tokens=512,
                    temperature=0.3,  # Lower temp for more deterministic tool calls
                )
            else:
                # Fallback: use deterministic routing
                response = self._fallback_routing(user_message)

            # Parse tool call from response
            tool_call = self._parse_tool_call(response)

            if not tool_call:
                # No valid tool call, return conversational response
                return await self._handle_conversational_response(conversation_id, response)

            tool_name = tool_call.get("name")
            parameters = tool_call.get("parameters", {})

            # Validate parameters
            is_valid, error = validate_tool_parameters(tool_name, parameters)
            if not is_valid:
                error_response = f"Invalid parameters for {tool_name}: {error}"
                log.warning(error_response)
                return await self._handle_conversational_response(
                    conversation_id,
                    error_response,
                )

            # Create and execute task
            task_type = self._map_tool_to_task_type(tool_name)
            task = self.task_manager.create_task(
                conversation_id=conversation_id,
                task_type=task_type,
                parameters=parameters,
            )

            log.info(f"Created task {task.id} for tool {tool_name}")

            # Spawn task execution in background
            asyncio.create_task(self.executor.execute(task.id))

            # Generate response
            tool_def = get_tool_by_name(tool_name)
            tool_description = tool_def.get("description", tool_name) if tool_def else tool_name

            response = f"I'll {tool_description.lower()}. Task ID: {task.id}"

            # Store assistant message
            self.conversation_manager.add_message(
                conversation_id,
                "assistant",
                response,
                metadata={"task_id": str(task.id), "tool": tool_name},
            )

            return {
                "message": response,
                "task_id": str(task.id),
                "tool": tool_name,
                "status": "task_created",
            }

        except Exception as e:
            error = f"Error processing message: {str(e)}"
            log.error(error)
            return {"message": error, "status": "error"}

    def _build_context(self, history: list) -> str:
        """Build context string from conversation history."""
        if not history:
            return ""

        lines = ["Recent conversation:"]
        for msg in history[-5:]:  # Last 5 messages
            lines.append(f"{msg.role.upper()}: {msg.content[:100]}")

        return "\n".join(lines)

    def _build_agent_prompt(self, user_message: str, context: str) -> str:
        """Build prompt for LLM agent.

        Args:
            user_message: User's message
            context: Conversation context

        Returns:
            Full prompt for LLM
        """
        tools_desc = "\n".join([f"- {t['name']}: {t['description']}" for t in TOOLS_SCHEMA])

        prompt = f"""You are an AI assistant that helps users manage an LLM fine-tuning pipeline.

Available tools:
{tools_desc}

When the user requests a task, respond with a JSON tool call in this format:
{{"name": "tool_name", "parameters": {{"param1": value1, "param2": value2}}}}

If the user is asking a question about status or requesting help, respond conversationally without a tool call.

{context}

USER: {user_message}

ASSISTANT:"""

        return prompt

    def _parse_tool_call(self, response: str) -> Optional[dict]:
        """Parse tool call from LLM response.

        Args:
            response: LLM response text

        Returns:
            Tool call dict or None
        """
        # Try to extract JSON from response
        import re

        json_pattern = r"\{[^{}]*\}"
        matches = re.findall(json_pattern, response)

        for match in matches:
            try:
                parsed = json.loads(match)
                if "name" in parsed and "parameters" in parsed:
                    return parsed
            except json.JSONDecodeError:
                continue

        return None

    def _fallback_routing(self, user_message: str) -> str:
        """Fallback deterministic routing when LLM is not available.

        Args:
            user_message: User message

        Returns:
            Tool call JSON string
        """
        message_lower = user_message.lower()

        # Pattern matching for common requests
        if any(word in message_lower for word in ["collect", "gather", "fetch", "crawl", "download"]):
            sources = []
            if "medium" in message_lower:
                sources.append("medium")
            if "github" in message_lower:
                sources.append("github")
            if "substack" in message_lower:
                sources.append("substack")
            if "linkedin" in message_lower:
                sources.append("linkedin")

            if not sources:
                sources = ["medium", "github"]  # Default

            return json.dumps({
                "name": "collect_data",
                "parameters": {"sources": sources}
            })

        elif any(word in message_lower for word in ["fine-tune", "finetune", "train", "adapt"]):
            return json.dumps({
                "name": "fine_tune_model",
                "parameters": {"epochs": 3, "batch_size": 4, "dataset_size": 5000}
            })

        elif any(word in message_lower for word in ["evaluate", "test", "benchmark", "check"]):
            return json.dumps({
                "name": "evaluate_model",
                "parameters": {}
            })

        elif any(word in message_lower for word in ["optimize", "quantize", "compress", "speedup"]):
            return json.dumps({
                "name": "optimize_model",
                "parameters": {"bits": 4}
            })

        elif any(word in message_lower for word in ["start", "run", "server", "inference", "api"]):
            return json.dumps({
                "name": "start_inference_server",
                "parameters": {}
            })

        elif any(word in message_lower for word in ["status", "progress", "running"]):
            return json.dumps({
                "name": "list_tasks",
                "parameters": {}
            })

        # No tool matched
        return user_message

    def _map_tool_to_task_type(self, tool_name: str) -> TaskType:
        """Map tool name to task type.

        Args:
            tool_name: Tool name

        Returns:
            TaskType enum
        """
        mapping = {
            "collect_data": TaskType.COLLECT_DATA,
            "fine_tune_model": TaskType.FINE_TUNE,
            "evaluate_model": TaskType.EVALUATE,
            "optimize_model": TaskType.OPTIMIZE,
            "start_inference_server": TaskType.INFERENCE,
            "get_task_status": TaskType.MONITORING,
            "list_tasks": TaskType.MONITORING,
        }
        return mapping.get(tool_name, TaskType.COLLECT_DATA)

    async def _handle_conversational_response(
        self,
        conversation_id: UUID | str,
        response: str,
    ) -> dict:
        """Handle non-tool conversational response.

        Args:
            conversation_id: Conversation ID
            response: Assistant response

        Returns:
            Response dict
        """
        # Store message
        self.conversation_manager.add_message(
            conversation_id,
            "assistant",
            response,
        )

        return {
            "message": response,
            "status": "conversational",
        }

    def get_conversation_summary(self, conversation_id: UUID | str) -> str:
        """Get summary of conversation for context.

        Args:
            conversation_id: Conversation ID

        Returns:
            Summary string
        """
        conv = self.conversation_manager.get_conversation(conversation_id)
        tasks = self.task_manager.list_tasks(conversation_id=conversation_id, limit=5)

        summary = f"Conversation: {conv.title}\n"
        summary += f"Tasks: {len(tasks)} total\n"

        for task in tasks:
            summary += f"  - {task.task_type.value}: {task.status.value} ({task.progress}%)\n"

        return summary


# Import asyncio at module level for async operations
import asyncio
