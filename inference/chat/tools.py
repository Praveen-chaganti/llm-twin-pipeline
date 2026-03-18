"""Tool definitions for the LLM agent."""

from typing import Any
from enum import Enum


class ToolName(str, Enum):
    """Available tool names."""
    COLLECT_DATA = "collect_data"
    FINE_TUNE = "fine_tune_model"
    EVALUATE = "evaluate_model"
    OPTIMIZE = "optimize_model"
    START_INFERENCE = "start_inference_server"
    GET_STATUS = "get_task_status"
    LIST_TASKS = "list_tasks"


# Tool definitions in JSON schema format
TOOLS_SCHEMA = [
    {
        "name": "collect_data",
        "description": "Collect data from various sources (Medium, Substack, GitHub, LinkedIn)",
        "parameters": {
            "type": "object",
            "properties": {
                "sources": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of sources to collect from: 'medium', 'substack', 'github', 'linkedin'",
                    "example": ["medium", "github"],
                },
            },
            "required": ["sources"],
        },
    },
    {
        "name": "fine_tune_model",
        "description": "Fine-tune the LLM on collected data using LoRA",
        "parameters": {
            "type": "object",
            "properties": {
                "epochs": {
                    "type": "integer",
                    "description": "Number of training epochs",
                    "minimum": 1,
                    "maximum": 10,
                    "default": 3,
                },
                "batch_size": {
                    "type": "integer",
                    "description": "Batch size for training",
                    "minimum": 1,
                    "maximum": 32,
                    "default": 4,
                },
                "dataset_size": {
                    "type": "integer",
                    "description": "Maximum number of documents to use for training",
                    "minimum": 100,
                    "maximum": 10000,
                    "default": 5000,
                },
            },
        },
    },
    {
        "name": "evaluate_model",
        "description": "Evaluate the fine-tuned model on test prompts",
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "optimize_model",
        "description": "Quantize the model to reduce size for faster inference",
        "parameters": {
            "type": "object",
            "properties": {
                "bits": {
                    "type": "integer",
                    "description": "Quantization bits (4 or 8)",
                    "enum": [4, 8],
                    "default": 4,
                },
            },
        },
    },
    {
        "name": "start_inference_server",
        "description": "Start the inference API server for real-time predictions",
        "parameters": {
            "type": "object",
            "properties": {
                "host": {
                    "type": "string",
                    "description": "Server host address",
                    "default": "0.0.0.0",
                },
                "port": {
                    "type": "integer",
                    "description": "Server port",
                    "minimum": 1000,
                    "maximum": 65535,
                    "default": 8000,
                },
            },
        },
    },
    {
        "name": "get_task_status",
        "description": "Get the status of a running task",
        "parameters": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "UUID of the task to check",
                },
            },
            "required": ["task_id"],
        },
    },
    {
        "name": "list_tasks",
        "description": "List all tasks for the current conversation",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "description": "Filter by status: pending, running, completed, failed",
                    "enum": ["pending", "running", "completed", "failed"],
                },
            },
        },
    },
]


def get_tool_by_name(tool_name: str) -> dict | None:
    """Get tool definition by name."""
    for tool in TOOLS_SCHEMA:
        if tool["name"] == tool_name:
            return tool
    return None


def validate_tool_parameters(tool_name: str, parameters: dict) -> tuple[bool, str]:
    """Validate tool parameters against schema.

    Args:
        tool_name: Name of the tool
        parameters: Parameters to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    tool = get_tool_by_name(tool_name)
    if not tool:
        return False, f"Unknown tool: {tool_name}"

    schema = tool.get("parameters", {})
    required = schema.get("required", [])

    # Check required parameters
    for param in required:
        if param not in parameters:
            return False, f"Missing required parameter: {param}"

    # Basic type validation
    properties = schema.get("properties", {})
    for param_name, param_value in parameters.items():
        if param_name not in properties:
            continue

        prop = properties[param_name]
        param_type = prop.get("type")

        # Type checking
        if param_type == "string" and not isinstance(param_value, str):
            return False, f"Parameter '{param_name}' must be a string, got {type(param_value).__name__}"

        if param_type == "integer" and not isinstance(param_value, int):
            return False, f"Parameter '{param_name}' must be an integer, got {type(param_value).__name__}"

        if param_type == "array" and not isinstance(param_value, list):
            return False, f"Parameter '{param_name}' must be an array, got {type(param_value).__name__}"

        # Range validation
        if param_type == "integer":
            if "minimum" in prop and param_value < prop["minimum"]:
                return False, f"Parameter '{param_name}' must be >= {prop['minimum']}"
            if "maximum" in prop and param_value > prop["maximum"]:
                return False, f"Parameter '{param_name}' must be <= {prop['maximum']}"

        # Enum validation
        if "enum" in prop and param_value not in prop["enum"]:
            return False, f"Parameter '{param_name}' must be one of {prop['enum']}"

    return True, ""


# Tool calling response format
TOOL_CALL_TEMPLATE = """Based on your request, I will execute the following tool:

Tool: {tool_name}
Parameters: {parameters}
Description: {description}

Executing now..."""


def format_tool_call(tool_name: str, parameters: dict) -> str:
    """Format a tool call for display."""
    tool = get_tool_by_name(tool_name)
    desc = tool.get("description", "Unknown tool") if tool else "Unknown tool"

    return TOOL_CALL_TEMPLATE.format(
        tool_name=tool_name,
        parameters=parameters,
        description=desc,
    )
