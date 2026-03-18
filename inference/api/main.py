"""FastAPI inference server with RAG pipeline."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from config.settings import settings
from inference.serving.model_server import ModelServer
from retrieval.clients.qdrant_retrieval import InferenceRetrievalClient
from retrieval.prompt_layer.data_to_prompt import DataToPromptLayer
from monitoring.metrics import REQUEST_COUNT, REQUEST_LATENCY, track_request
from utils.logger import get_logger
from inference.chat import ConversationManager, TaskManager
from inference.chat.models import (
    ConversationCreateRequest,
    ChatRequest,
    ChatResponse,
    TaskStatusResponse,
)
from inference.chat.agent import TaskAgent
from inference.chat.websocket_manager import get_websocket_manager

log = get_logger(__name__)

# ── Globals ──────────────────────────────────────────────────
model_server: Optional[ModelServer] = None
retrieval_client: Optional[InferenceRetrievalClient] = None
prompt_layer: Optional[DataToPromptLayer] = None
conversation_manager: Optional[ConversationManager] = None
task_manager: Optional[TaskManager] = None
task_agent: Optional[TaskAgent] = None
websocket_manager = None  # Lazy-loaded


@asynccontextmanager
async def lifespan(app: FastAPI):
    global model_server, retrieval_client, prompt_layer, conversation_manager, task_manager, task_agent
    log.info("Starting inference server...")
    model_server = ModelServer()
    retrieval_client = InferenceRetrievalClient()
    prompt_layer = DataToPromptLayer()
    conversation_manager = ConversationManager()
    task_manager = TaskManager()
    task_agent = TaskAgent(
        model_server=model_server,
        conversation_manager=conversation_manager,
        task_manager=task_manager,
    )
    log.info("Server ready")
    yield
    log.info("Server shutting down")


app = FastAPI(
    title="LLM Twin Inference API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response Models ────────────────────────────────

class GenerateRequest(BaseModel):
    topic: str
    content_type: str = "article"  # article, post, code
    max_tokens: int = 1024
    temperature: float = 0.7
    use_rag: bool = True
    rag_limit: int = 5


class GenerateResponse(BaseModel):
    generated_text: str
    content_type: str
    rag_sources: list[dict] = []
    latency_ms: float = 0.0


# ── Endpoints ────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "healthy", "model_loaded": model_server is not None}


@app.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest, request: Request):
    start = time.time()

    if not model_server:
        raise HTTPException(503, "Model not loaded")

    # Step 1: Retrieve context (RAG)
    rag_sources = []
    context = ""
    if req.use_rag:
        rag_sources = retrieval_client.get_rag_context(
            query=req.topic, limit=req.rag_limit
        )
        context = "\n\n".join(
            f"[{s['source']}] {s['title']}\n{s['content']}"
            for s in rag_sources
        )

    # Step 2: Build prompt
    prompt = prompt_layer.build_inference_prompt(
        context=context,
        topic=req.topic,
        content_type=req.content_type,
    )

    # Step 3: Generate
    generated = model_server.generate(
        prompt=prompt,
        max_tokens=req.max_tokens,
        temperature=req.temperature,
    )

    latency = (time.time() - start) * 1000
    track_request(req.content_type, latency)

    return GenerateResponse(
        generated_text=generated,
        content_type=req.content_type,
        rag_sources=rag_sources,
        latency_ms=round(latency, 2),
    )


@app.get("/metrics")
async def metrics():
    from prometheus_client import generate_latest
    return generate_latest()


# ── Chat Endpoints ───────────────────────────────────────────

@app.post("/conversations", response_model=dict)
async def create_conversation(req: ConversationCreateRequest):
    """Create a new conversation."""
    if not conversation_manager:
        raise HTTPException(503, "Conversation manager not initialized")

    conv = conversation_manager.create_conversation(
        user_id=req.user_id,
        title=req.title,
        metadata=req.metadata,
    )

    return {
        "id": str(conv.id),
        "user_id": conv.user_id,
        "title": conv.title,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
    }


@app.get("/conversations/{user_id}")
async def list_conversations(user_id: str, limit: int = 50, skip: int = 0):
    """List conversations for a user."""
    if not conversation_manager:
        raise HTTPException(503, "Conversation manager not initialized")

    convs = conversation_manager.list_conversations(user_id, limit, skip)
    return {
        "conversations": [
            {
                "id": str(c.id),
                "user_id": c.user_id,
                "title": c.title,
                "created_at": c.created_at.isoformat(),
                "updated_at": c.updated_at.isoformat(),
            }
            for c in convs
        ]
    }


@app.get("/conversations/{conversation_id}/history")
async def get_conversation_history(conversation_id: str, limit: int = 20):
    """Get message history for a conversation."""
    if not conversation_manager:
        raise HTTPException(503, "Conversation manager not initialized")

    messages = conversation_manager.get_conversation_history(conversation_id, limit)
    return {
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ]
    }


@app.post("/chat", response_model=dict)
async def chat(req: ChatRequest):
    """Send a message and get a response with optional task execution."""
    if not conversation_manager or not task_manager or not task_agent:
        raise HTTPException(503, "Chat components not initialized")

    # Add user message
    user_msg = conversation_manager.add_message(
        conversation_id=req.conversation_id,
        role="user",
        content=req.message,
        metadata=req.metadata,
    )

    # Process with agent (interprets intent and executes tasks)
    result = await task_agent.process_message(
        conversation_id=req.conversation_id,
        user_message=req.message,
    )

    return {
        "message_id": str(user_msg.id),
        "conversation_id": str(user_msg.conversation_id),
        "response": result.get("message", "Unable to process message"),
        "task_id": result.get("task_id"),
        "task_type": result.get("tool"),
        "status": result.get("status", "completed"),
        "created_at": user_msg.created_at.isoformat(),
    }


@app.get("/tasks/{task_id}", response_model=dict)
async def get_task_status(task_id: str):
    """Get status of a task."""
    if not task_manager:
        raise HTTPException(503, "Task manager not initialized")

    task = task_manager.get_task(task_id)
    if not task:
        raise HTTPException(404, "Task not found")

    return {
        "task_id": str(task.id),
        "status": task.status.value,
        "progress": task.progress,
        "logs": task.logs[-50:],  # Last 50 logs
        "result": task.result,
        "error": task.error,
        "created_at": task.created_at.isoformat(),
        "started_at": task.started_at.isoformat() if task.started_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


@app.get("/tasks/{conversation_id}/list")
async def list_conversation_tasks(conversation_id: str, status: str = None, limit: int = 50):
    """List tasks for a conversation."""
    if not task_manager:
        raise HTTPException(503, "Task manager not initialized")

    tasks = task_manager.list_tasks(
        conversation_id=conversation_id,
        status=status,
        limit=limit,
    )

    return {
        "tasks": [
            {
                "id": str(t.id),
                "type": t.task_type.value,
                "status": t.status.value,
                "progress": t.progress,
                "created_at": t.created_at.isoformat(),
            }
            for t in tasks
        ]
    }


# ── WebSocket Endpoints ───────────────────────────────────────

@app.websocket("/ws/tasks/{task_id}")
async def websocket_task_endpoint(websocket: WebSocket, task_id: str):
    """WebSocket endpoint for real-time task monitoring.

    Clients connect to this endpoint to receive live updates:
    - Progress percentage
    - Status changes
    - Log lines
    - Errors
    """
    from uuid import UUID

    ws_manager = get_websocket_manager()

    try:
        task_id_uuid = UUID(task_id)
    except ValueError:
        await websocket.close(code=1008, reason="Invalid task ID format")
        return

    # Connect the WebSocket
    await ws_manager.connect(websocket, task_id_uuid, resource_type="task")

    try:
        # Keep connection open and listen for client messages
        while True:
            # Receive messages from client (for ping/keep-alive)
            data = await websocket.receive_text()

            if data == "ping":
                await websocket.send_text("pong")
            elif data == "status":
                # Send current task status
                if task_manager:
                    task = task_manager.get_task(task_id_uuid)
                    if task:
                        await websocket.send_json({
                            "type": "status_request",
                            "status": task.status.value,
                            "progress": task.progress,
                        })

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, task_id_uuid, resource_type="task")
        log.info(f"Client disconnected from task {task_id}")
    except Exception as e:
        log.error(f"WebSocket error for task {task_id}: {e}")
        ws_manager.disconnect(websocket, task_id_uuid, resource_type="task")


@app.websocket("/ws/conversations/{conversation_id}")
async def websocket_conversation_endpoint(websocket: WebSocket, conversation_id: str):
    """WebSocket endpoint for real-time conversation monitoring.

    Clients connect to this endpoint to receive:
    - New messages
    - Task status updates
    - Typing indicators
    """
    from uuid import UUID

    ws_manager = get_websocket_manager()

    try:
        conv_id_uuid = UUID(conversation_id)
    except ValueError:
        await websocket.close(code=1008, reason="Invalid conversation ID format")
        return

    # Connect the WebSocket
    await ws_manager.connect(websocket, conv_id_uuid, resource_type="conversation")

    try:
        # Keep connection open
        while True:
            data = await websocket.receive_text()

            if data == "ping":
                await websocket.send_text("pong")
            elif data == "history":
                # Send conversation history
                if conversation_manager:
                    messages = conversation_manager.get_conversation_history(
                        conv_id_uuid,
                        limit=20
                    )
                    await websocket.send_json({
                        "type": "history",
                        "messages": [
                            {
                                "id": str(m.id),
                                "role": m.role,
                                "content": m.content,
                                "created_at": m.created_at.isoformat(),
                            }
                            for m in messages
                        ]
                    })

    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, conv_id_uuid, resource_type="conversation")
        log.info(f"Client disconnected from conversation {conversation_id}")
    except Exception as e:
        log.error(f"WebSocket error for conversation {conversation_id}: {e}")
        ws_manager.disconnect(websocket, conv_id_uuid, resource_type="conversation")


@app.get("/ws/status")
async def websocket_status():
    """Get WebSocket connection statistics."""
    ws_manager = get_websocket_manager()

    return {
        "total_connections": ws_manager.get_connection_count(),
        "active_tasks": len(ws_manager.get_active_resources("task")),
        "active_conversations": len(ws_manager.get_active_resources("conversation")),
        "task_ids": [str(t) for t in ws_manager.get_active_resources("task")],
        "conversation_ids": [str(c) for c in ws_manager.get_active_resources("conversation")],
    }
