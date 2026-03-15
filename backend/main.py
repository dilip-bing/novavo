from __future__ import annotations

import asyncio
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.auth.exceptions import DefaultCredentialsError
from pydantic import BaseModel, Field

from firestore_client import FirestoreSessionStore
from gemini_agent import GeminiLiveConfig, GeminiLiveTriageAgent

load_dotenv()
logger = logging.getLogger("novavo")


class TriageResult(BaseModel):
    urgency_level: str = Field(default="Standard")
    reasoning: str = Field(default="Awaiting model analysis.")
    suggested_immediate_actions: list[str] = Field(default_factory=list)
    input_summary: str = Field(default="")


class SessionHistoryItem(BaseModel):
    id: str
    timestamp: str
    input_summary: str
    triage_level: str
    reasoning: str
    suggested_actions: list[str]


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _parse_cors() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(title="Novavo ER Triage Backend", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

firestore_store: FirestoreSessionStore | None = None


@app.on_event("startup")
async def startup() -> None:
    global firestore_store

    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    if not project_id:
        logger.warning("GOOGLE_CLOUD_PROJECT is not set. Firestore history is disabled.")
        firestore_store = None
        return

    collection_name = os.getenv("FIRESTORE_COLLECTION", "triage_sessions")
    try:
        firestore_store = FirestoreSessionStore(project_id=project_id, collection_name=collection_name)
    except DefaultCredentialsError:
        firestore_store = None
        logger.warning(
            "Google Application Default Credentials not found. "
            "Firestore history is disabled for this runtime."
        )


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "novavo-backend"})


@app.get("/sessions", response_model=list[SessionHistoryItem])
async def list_sessions(limit: int = 25) -> list[SessionHistoryItem]:
    if firestore_store is None:
        return []

    sessions = await firestore_store.list_recent_sessions(limit=limit)
    response: list[SessionHistoryItem] = []

    for item in sessions:
        response.append(
            SessionHistoryItem(
                id=item.get("id", ""),
                timestamp=item.get("timestamp", ""),
                input_summary=item.get("input_summary", ""),
                triage_level=item.get("triage_level", "Standard"),
                reasoning=item.get("reasoning", ""),
                suggested_actions=item.get("suggested_actions", []),
            )
        )

    return response


@app.websocket("/ws/triage")
async def triage_socket(websocket: WebSocket) -> None:
    await websocket.accept()

    session_id = str(uuid.uuid4())
    text_notes: list[str] = []
    triage_result = TriageResult()

    agent = GeminiLiveTriageAgent(
        GeminiLiveConfig(
            api_key=_required_env("GEMINI_API_KEY"),
            model=os.getenv("GEMINI_MODEL", "gemini-3-flash-preview"),
        )
    )

    await agent.connect()

    async def relay_model_events() -> None:
        nonlocal triage_result
        while True:
            event = await agent.next_event()
            if event["type"] == "triage.result":
                triage_result = TriageResult(**event["triage"])
            await websocket.send_json(event)
            if event["type"] in {"session.closed", "session.error"}:
                break

    relay_task = asyncio.create_task(relay_model_events())

    await websocket.send_json({"type": "session.started", "session_id": session_id})

    try:
        while True:
            message = await websocket.receive_json()
            message_type = message.get("type")

            if message_type == "audio.chunk":
                await agent.send_audio_chunk(
                    audio_base64=message["audio_base64"],
                    mime_type=message.get("mime_type", "audio/pcm;rate=16000"),
                )
            elif message_type == "image.frame":
                await agent.send_image_frame(
                    image_base64=message["image_base64"],
                    mime_type=message.get("mime_type", "image/jpeg"),
                )
            elif message_type == "note.text":
                note = str(message.get("text", "")).strip()
                if note:
                    text_notes.append(note)
                    await agent.send_text_update(note)
            elif message_type == "triage.request":
                await agent.request_triage()
            elif message_type == "session.end":
                break
    except WebSocketDisconnect:
        pass
    finally:
        relay_task.cancel()
        try:
            await relay_task
        except asyncio.CancelledError:
            pass

        await agent.close()

        if firestore_store is not None:
            await firestore_store.save_session(
                {
                    "session_id": session_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "input_summary": triage_result.input_summary or " | ".join(text_notes),
                    "triage_level": triage_result.urgency_level,
                    "reasoning": triage_result.reasoning,
                    "suggested_actions": triage_result.suggested_immediate_actions,
                    "notes": text_notes,
                }
            )
