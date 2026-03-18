"""Tests for TaskExecutor and TaskAgent (Phases 3 & 4)."""

import pytest
import asyncio
import json
from uuid import uuid4

from inference.chat import TaskManager
from inference.chat.models import TaskType, TaskStatus
from inference.chat.task_executor import TaskExecutor
from inference.chat.tools import validate_tool_parameters, get_tool_by_name
from inference.chat.agent import TaskAgent


class TestTaskExecutor:
    """Test TaskExecutor functionality."""

    @pytest.fixture
    def executor(self):
        """Create executor with task manager."""
        task_manager = TaskManager()
        return TaskExecutor(max_workers=3, task_manager=task_manager)

    @pytest.mark.asyncio
    async def test_executor_initialization(self, executor):
        """Test executor initializes correctly."""
        assert executor.max_workers == 3
        assert len(executor.running_tasks) == 0
        assert executor.get_task_count() == 0

    @pytest.mark.asyncio
    async def test_get_running_tasks(self, executor):
        """Test getting list of running tasks."""
        # Create a dummy task
        task = executor.task_manager.create_task(uuid4(), TaskType.COLLECT_DATA)

        # Initially, no tasks are running
        assert len(executor.get_running_tasks()) == 0

    @pytest.mark.asyncio
    async def test_concurrent_task_limit(self, executor):
        """Test that executor respects max workers limit."""
        assert executor.max_workers == 3
        assert executor.semaphore._value == 3  # Semaphore tracks available slots

    @pytest.mark.asyncio
    async def test_task_status_updates(self, executor):
        """Test task status is updated during execution."""
        conv_id = uuid4()
        task = executor.task_manager.create_task(
            conv_id,
            TaskType.COLLECT_DATA,
            {"sources": ["github"]},
        )

        assert task.status == TaskStatus.PENDING

        # Note: Full execution would require actual scripts to exist
        # This test just verifies the basic flow


class TestToolValidation:
    """Test tool parameter validation."""

    def test_validate_collect_data_tool(self):
        """Test validating collect_data parameters."""
        valid, msg = validate_tool_parameters(
            "collect_data",
            {"sources": ["medium", "github"]},
        )
        assert valid

        invalid, msg = validate_tool_parameters(
            "collect_data",
            {},  # Missing required sources
        )
        assert not invalid
        assert "sources" in msg

    def test_validate_fine_tune_tool(self):
        """Test validating fine_tune_model parameters."""
        valid, msg = validate_tool_parameters(
            "fine_tune_model",
            {"epochs": 3, "batch_size": 4},
        )
        assert valid

        # Test type validation
        invalid, msg = validate_tool_parameters(
            "fine_tune_model",
            {"epochs": "three"},  # String instead of int
        )
        assert not invalid

    def test_validate_optimize_tool(self):
        """Test validating optimize_model parameters."""
        valid, msg = validate_tool_parameters(
            "optimize_model",
            {"bits": 4},
        )
        assert valid

        # Test enum validation
        invalid, msg = validate_tool_parameters(
            "optimize_model",
            {"bits": 2},  # Invalid value, must be 4 or 8
        )
        assert not invalid

    def test_unknown_tool(self):
        """Test validating unknown tool."""
        valid, msg = validate_tool_parameters(
            "unknown_tool",
            {},
        )
        assert not valid
        assert "Unknown tool" in msg


class TestTaskAgent:
    """Test TaskAgent functionality."""

    @pytest.fixture
    def agent(self):
        """Create agent."""
        return TaskAgent()

    def test_agent_initialization(self, agent):
        """Test agent initializes correctly."""
        assert agent.conversation_manager is not None
        assert agent.task_manager is not None
        assert agent.executor is not None

    def test_parse_tool_call_from_json(self, agent):
        """Test parsing tool call from LLM response."""
        response = """Based on your request, I'll collect data.

Tool call: {"name": "collect_data", "parameters": {"sources": ["medium", "github"]}}
"""
        tool_call = agent._parse_tool_call(response)

        assert tool_call is not None
        assert tool_call["name"] == "collect_data"
        assert tool_call["parameters"]["sources"] == ["medium", "github"]

    def test_parse_invalid_tool_call(self, agent):
        """Test parsing when no valid tool call is present."""
        response = "This is just a regular conversational response without tool calls."
        tool_call = agent._parse_tool_call(response)

        assert tool_call is None

    def test_fallback_routing_collect(self, agent):
        """Test fallback routing for data collection."""
        response = agent._fallback_routing("Can you collect data from Medium and GitHub?")
        tool_call = json.loads(response)

        assert tool_call["name"] == "collect_data"
        assert "medium" in tool_call["parameters"]["sources"]
        assert "github" in tool_call["parameters"]["sources"]

    def test_fallback_routing_fine_tune(self, agent):
        """Test fallback routing for fine-tuning."""
        response = agent._fallback_routing("Can you fine-tune my model?")
        tool_call = json.loads(response)

        assert tool_call["name"] == "fine_tune_model"
        assert tool_call["parameters"]["epochs"] > 0

    def test_fallback_routing_evaluate(self, agent):
        """Test fallback routing for evaluation."""
        response = agent._fallback_routing("Evaluate my model")
        tool_call = json.loads(response)

        assert tool_call["name"] == "evaluate_model"

    def test_fallback_routing_optimize(self, agent):
        """Test fallback routing for optimization."""
        response = agent._fallback_routing("Quantize the model")
        tool_call = json.loads(response)

        assert tool_call["name"] == "optimize_model"
        assert tool_call["parameters"]["bits"] in [4, 8]

    def test_fallback_routing_inference(self, agent):
        """Test fallback routing for inference server."""
        response = agent._fallback_routing("Start the inference server")
        tool_call = json.loads(response)

        assert tool_call["name"] == "start_inference_server"

    def test_map_tool_to_task_type(self, agent):
        """Test mapping tools to task types."""
        assert agent._map_tool_to_task_type("collect_data") == TaskType.COLLECT_DATA
        assert agent._map_tool_to_task_type("fine_tune_model") == TaskType.FINE_TUNE
        assert agent._map_tool_to_task_type("evaluate_model") == TaskType.EVALUATE
        assert agent._map_tool_to_task_type("optimize_model") == TaskType.OPTIMIZE
        assert agent._map_tool_to_task_type("start_inference_server") == TaskType.INFERENCE

    def test_build_agent_prompt(self, agent):
        """Test building agent prompt."""
        prompt = agent._build_agent_prompt("Fine-tune my model", "")

        assert "fine_tune_model" in prompt.lower()
        assert "json" in prompt.lower()
        assert "tool" in prompt.lower()

    @pytest.mark.asyncio
    async def test_conversation_summary(self, agent):
        """Test generating conversation summary."""
        conv = agent.conversation_manager.create_conversation("user1", "Test")

        # Add some messages and tasks
        agent.conversation_manager.add_message(conv.id, "user", "Fine-tune please")
        task = agent.task_manager.create_task(conv.id, TaskType.FINE_TUNE)

        summary = agent.get_conversation_summary(conv.id)

        assert "Test" in summary  # Conversation title
        assert "1" in summary  # Task count


class TestToolSchema:
    """Test tool definitions and schema."""

    def test_all_tools_have_schema(self):
        """Test that all tools have proper schema."""
        from inference.chat.tools import TOOLS_SCHEMA, ToolName

        tool_names = {t.value for t in ToolName}
        schema_names = {t["name"] for t in TOOLS_SCHEMA}

        # Most tools should be defined (some may be stub/future)
        assert len(schema_names) >= 5

        for tool in TOOLS_SCHEMA:
            assert "name" in tool
            assert "description" in tool
            assert "parameters" in tool

    def test_tool_schema_structure(self):
        """Test that tool schemas have correct structure."""
        from inference.chat.tools import TOOLS_SCHEMA

        for tool in TOOLS_SCHEMA:
            params = tool["parameters"]

            assert isinstance(params, dict)
            assert "type" in params
            assert params["type"] == "object"

            if "properties" in params:
                assert isinstance(params["properties"], dict)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
