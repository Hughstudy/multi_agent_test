"""FastAPI application for Multi-Agent Orchestrator."""

import json
import logging
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import uvicorn

from src.core.state import SessionRequest
from src.core.exceptions import StateError, RoutingError, LLMError
from src.orchestrator.orchestrator import Orchestrator
from src.output.writer import FileWriter

logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Multi-Agent Orchestrator",
    version="1.0.0",
    description="Production-ready multi-agent system for software development",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
orchestrator = Orchestrator()
file_writer = FileWriter()


# Request/Response Models
class MessageRequest(BaseModel):
    """Request model for sending messages."""

    session_id: str = Field(..., description="Session identifier")
    message: str = Field(..., description="Message content")
    sender: Optional[str] = Field(default="user", description="Message sender")


class ErrorResponse(BaseModel):
    """Error response model."""

    error: str = Field(..., description="Error message")
    error_type: Optional[str] = Field(None, description="Error type")
    details: Optional[dict] = Field(None, description="Additional error details")


# Health and Info Endpoints
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Multi-Agent Orchestrator API",
        "version": "1.0.0",
        "agents": ["pm", "manager", "engineer", "tester"],
        "endpoints": {
            "health": "/health",
            "metrics": "/api/metrics",
            "chat": "/api/chat",
            "message": "/api/message",
            "state": "/api/state/{session_id}",
            "files": "/api/files/{session_id}",
            "download": "/api/files/{session_id}/download",
            "websocket": "/ws/chat",
        },
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "orchestrator": "running",
        "metrics_enabled": orchestrator.enable_metrics,
    }


@app.get("/api/metrics")
async def get_metrics():
    """Get global metrics across all sessions."""
    metrics = orchestrator.get_global_metrics()
    if metrics is None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Metrics collection is disabled"
        )
    return metrics


@app.get("/api/metrics/{session_id}")
async def get_session_metrics(session_id: str):
    """Get metrics for a specific session.

    Args:
        session_id: Session identifier

    Returns:
        Session metrics including agent performance and workflow stats
    """
    try:
        metrics = await orchestrator.get_session_metrics(session_id)
        if metrics is None:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail="Metrics collection is disabled"
            )
        return metrics
    except Exception as e:
        logger.error(f"Error getting session metrics: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve session metrics: {str(e)}"
        )


@app.get("/api/summary/{session_id}")
async def get_session_summary(session_id: str):
    """Get comprehensive session summary including metrics.

    Args:
        session_id: Session identifier

    Returns:
        Session summary with state, artifacts, handoffs, and metrics
    """
    try:
        summary = await orchestrator.get_session_summary(session_id)
        return summary
    except StateError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error getting session summary: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve session summary: {str(e)}"
        )


# Session Management Endpoints
@app.post("/api/chat")
async def start_chat_session(request: SessionRequest):
    """
    Start a new chat session.

    Args:
        request: SessionRequest with requirement field

    Returns:
        Session ID and initial state
    """
    try:
        session_id = await orchestrator.start_session(request.requirement)
        state = await orchestrator.get_state(session_id)

        return {
            "session_id": session_id,
            "state": {
                "requirement": state.requirement,
                "active_phase": state.active_phase,
                "needs_clarification": state.needs_clarification,
                "created_at": state.created_at.isoformat(),
            },
            "first_message": {
                "agent": "pm",
                "role": "Product Manager",
                "content": f"Starting development for: {request.requirement}",
            },
        }
    except Exception as e:
        logger.error(f"Error starting session: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start session: {str(e)}"
        )


@app.get("/api/state/{session_id}")
async def get_session_state(session_id: str):
    """
    Get current state of a session.

    Args:
        session_id: Session identifier

    Returns:
        Current project state
    """
    try:
        state = await orchestrator.get_state(session_id)
        return state.model_dump()
    except StateError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@app.post("/api/message")
async def send_message(request: MessageRequest):
    """
    Send a message to continue conversation.

    Args:
        request: MessageRequest with session_id, message, and optionally sender

    Returns:
        Agent action response
    """
    try:
        action = await orchestrator.process_message(
            request.session_id,
            request.message,
            request.sender,
        )
        return action.model_dump()
    except StateError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except RoutingError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Routing error: {str(e)}"
        )
    except LLMError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"LLM service error: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error processing message: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process message: {str(e)}"
        )


@app.post("/api/continue/{session_id}")
async def continue_conversation(session_id: str):
    """
    Auto-continue conversation by determining next agent and sending message.

    Args:
        session_id: Session identifier

    Returns:
        Agent action response or None if complete
    """
    try:
        action = await orchestrator.continue_conversation(session_id)
        if action is None:
            return {
                "message": "Conversation is complete or cannot continue",
                "action": None
            }
        return action.model_dump()
    except StateError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error continuing conversation: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to continue conversation: {str(e)}"
        )


# File Management Endpoints
@app.get("/api/files/{session_id}")
async def get_session_files(session_id: str):
    """
    Get all generated files for a session.

    Args:
        session_id: Session identifier

    Returns:
        Array of file objects with path, content, and type
    """
    try:
        files = await file_writer.get_all_files(session_id)

        files_list = []
        for path, content in files.items():
            file_type = "document"
            if path.endswith(".py"):
                file_type = "code"
            elif path.endswith(".md"):
                file_type = "document"
            elif path.startswith("tests/"):
                file_type = "test"

            files_list.append({"path": path, "content": content, "type": file_type})

        return {"files": files_list, "count": len(files_list)}
    except Exception as e:
        logger.error(f"Error getting files: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve files: {str(e)}"
        )


@app.get("/api/files/{session_id}/download")
async def download_files(session_id: str):
    """
    Download all files as ZIP archive.

    Args:
        session_id: Session identifier

    Returns:
        ZIP file
    """
    try:
        zip_path = await file_writer.create_zip(session_id)

        def iterfile():
            with open(zip_path, "rb") as f:
                yield from f

        return StreamingResponse(
            iterfile(),
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={session_id}.zip"
            },
        )
    except Exception as e:
        logger.error(f"Error creating zip: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create zip file: {str(e)}"
        )


# WebSocket Endpoint
@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """
    WebSocket endpoint for real-time updates.

    Handles:
    - Connection establishment
    - Incoming messages
    - Agent actions
    - State updates
    - File updates
    """
    await websocket.accept()
    session_id = None

    try:
        while True:
            data = await websocket.receive_text()

            try:
                message_data = json.loads(data)

                session_id = message_data.get("session_id")
                message = message_data.get("message")
                sender = message_data.get("sender", "user")

                if not session_id or not message:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "data": {
                                "error": "session_id and message are required",
                                "error_type": "ValidationError"
                            },
                        }
                    )
                    continue

                # Process message and get action
                action = await orchestrator.process_message(session_id, message, sender)

                await websocket.send_json(
                    {
                        "type": "agent_action",
                        "data": action.model_dump(),
                    }
                )

                # Send state update
                state = await orchestrator.get_state(session_id)
                await websocket.send_json(
                    {
                        "type": "state_update",
                        "data": state.model_dump(),
                    }
                )

                # Send file updates
                files = await file_writer.get_all_files(session_id)
                if files:
                    await websocket.send_json(
                        {
                            "type": "file_update",
                            "data": {
                                "session_id": session_id,
                                "files": list(files.keys()),
                                "count": len(files),
                            },
                        }
                    )

            except WebSocketDisconnect:
                break
            except StateError as e:
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {
                            "error": str(e),
                            "error_type": "StateError"
                        },
                    }
                )
            except RoutingError as e:
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {
                            "error": f"Routing error: {str(e)}",
                            "error_type": "RoutingError"
                        },
                    }
                )
            except LLMError as e:
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {
                            "error": f"LLM service error: {str(e)}",
                            "error_type": "LLMError"
                        },
                    }
                )
            except Exception as e:
                logger.error(f"WebSocket error: {e}")
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {
                            "error": str(e),
                            "error_type": "InternalServerError"
                        },
                    }
                )

    except WebSocketDisconnect:
        if session_id:
            logger.debug(f"WebSocket disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket connection error: {e}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
