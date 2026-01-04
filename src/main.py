"""FastAPI application."""

import json

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn

from src.core.state import SessionRequest
from src.orchestrator.orchestrator import Orchestrator
from src.output.writer import FileWriter


app = FastAPI(title="Multi-Agent Orchestrator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = Orchestrator()
file_writer = FileWriter()


@app.get("/")
async def root():
    """Root endpoint."""
    return {"message": "Multi-Agent Orchestrator API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/api/chat")
async def start_chat_session(request: SessionRequest):
    """
    Start a new chat session.

    Args:
        request: SessionRequest with requirement field

    Returns:
        Session ID and initial state
    """
    session_id = await orchestrator.start_session(request.requirement)

    state = await orchestrator.get_state(session_id)

    return {
        "session_id": session_id,
        "state": {
            "requirement": state.requirement,
            "active_phase": state.active_phase,
            "needs_clarification": state.needs_clarification,
        },
        "first_message": {
            "agent": "pm",
            "content": f"Starting development for: {request.requirement}",
        },
    }


@app.get("/api/state/{session_id}")
async def get_session_state(session_id: str):
    """
    Get current state of a session.

    Args:
        session_id: Session identifier

    Returns:
        Current project state
    """
    state = await orchestrator.get_state(session_id)

    return state.model_dump()


@app.post("/api/message")
async def send_message(message: dict):
    """
    Send a message to continue conversation.

    Args:
        message: Dict with 'session_id', 'message', and optionally 'sender'

    Returns:
        Agent action response
    """
    session_id = message.get("session_id")
    content = message.get("message")
    sender = message.get("sender", "user")

    action = await orchestrator.process_message(session_id, content, sender)

    return action.model_dump()


@app.get("/api/files/{session_id}")
async def get_session_files(session_id: str):
    """
    Get all generated files for a session.

    Args:
        session_id: Session identifier

    Returns:
        Array of file objects with path, content, and type
    """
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

    return {"files": files_list}


@app.get("/api/files/{session_id}/download")
async def download_files(session_id: str):
    """
    Download all files as ZIP archive.

    Args:
        session_id: Session identifier

    Returns:
        ZIP file
    """
    zip_path = await file_writer.create_zip(session_id)

    def iterfile():
        with open(zip_path, "rb") as f:
            yield from f

    return StreamingResponse(
        iterfile(),
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={session_id}.zip"},
    )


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
                            "data": {"error": "session_id and message are required"},
                        }
                    )
                    continue

                action = await orchestrator.process_message(session_id, message, sender)

                await websocket.send_json(
                    {
                        "type": "agent_action",
                        "data": action.model_dump(),
                    }
                )

                state = await orchestrator.get_state(session_id)
                await websocket.send_json(
                    {
                        "type": "state_update",
                        "data": state.model_dump(),
                    }
                )

                files = await file_writer.get_all_files(session_id)
                if files:
                    await websocket.send_json(
                        {
                            "type": "file_update",
                            "data": {
                                "session_id": session_id,
                                "files": list(files.keys()),
                            },
                        }
                    )

            except WebSocketDisconnect:
                break
            except Exception as e:
                await websocket.send_json(
                    {
                        "type": "error",
                        "data": {"error": str(e)},
                    }
                )

    except WebSocketDisconnect:
        pass


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
