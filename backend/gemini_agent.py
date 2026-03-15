from __future__ import annotations

import asyncio
import contextlib
import json
import re
from dataclasses import dataclass
from typing import Any

import websockets


@dataclass
class GeminiLiveConfig:
    api_key: str
    model: str


class GeminiLiveTriageAgent:
    """Bi-directional bridge between FastAPI WebSocket and Gemini Live WebSocket."""

    LIVE_API_URL = (
        "wss://generativelanguage.googleapis.com/ws/"
        "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
    )

    def __init__(self, config: GeminiLiveConfig) -> None:
        self._config = config
        self._socket: websockets.WebSocketClientProtocol | None = None
        self._receiver_task: asyncio.Task[None] | None = None
        self._events: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._send_lock = asyncio.Lock()
        self._closed = False

    async def connect(self) -> None:
        """Opens Gemini Live socket and sends session setup instructions."""

        if self._socket is not None:
            return

        url = f"{self.LIVE_API_URL}?key={self._config.api_key}"
        self._socket = await websockets.connect(url, ping_interval=20, ping_timeout=20, max_size=2**24)

        await self._send_json(
            {
                "setup": {
                    "model": f"models/{self._config.model}",
                    "generation_config": {
                        "response_modalities": ["TEXT", "AUDIO"],
                        "temperature": 0.2,
                    },
                    "system_instruction": {
                        "parts": [
                            {
                                "text": (
                                    "You are Novavo, an ER triage assistant. Analyze both spoken symptoms "
                                    "and camera context to produce safe triage guidance. When asked for a "
                                    "triage decision, respond in strict JSON with keys: urgency_level, "
                                    "reasoning, suggested_immediate_actions, input_summary. "
                                    "Rules: urgency_level must be Critical, Urgent, or Standard; "
                                    "reasoning must be 2-3 sentences; suggested_immediate_actions must be "
                                    "an array of concise bullets."
                                )
                            }
                        ]
                    },
                }
            }
        )

        self._receiver_task = asyncio.create_task(self._receiver_loop())
        await self._events.put({"type": "session.ready"})

    async def close(self) -> None:
        """Closes socket and receiver task."""

        self._closed = True

        if self._receiver_task and not self._receiver_task.done():
            self._receiver_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._receiver_task

        if self._socket is not None:
            await self._socket.close()
            self._socket = None

    async def send_audio_chunk(self, audio_base64: str, mime_type: str = "audio/pcm;rate=16000") -> None:
        """Streams microphone chunk to Gemini Live."""

        await self._send_json(
            {
                "realtime_input": {
                    "media_chunks": [
                        {
                            "mime_type": mime_type,
                            "data": audio_base64,
                        }
                    ]
                }
            }
        )

    async def send_image_frame(self, image_base64: str, mime_type: str = "image/jpeg") -> None:
        """Streams camera frame to Gemini Live."""

        await self._send_json(
            {
                "realtime_input": {
                    "media_chunks": [
                        {
                            "mime_type": mime_type,
                            "data": image_base64,
                        }
                    ]
                }
            }
        )

    async def send_text_update(self, text: str, turn_complete: bool = False) -> None:
        """Sends textual context updates, such as doctor notes."""

        await self._send_json(
            {
                "client_content": {
                    "turns": [{"role": "user", "parts": [{"text": text}]}],
                    "turn_complete": turn_complete,
                }
            }
        )

    async def request_triage(self) -> None:
        """Requests a structured triage output from current live context."""

        request_prompt = (
            "Provide the latest triage assessment now in strict JSON only with keys "
            "urgency_level, reasoning, suggested_immediate_actions, input_summary."
        )
        await self.send_text_update(request_prompt, turn_complete=True)

    async def next_event(self) -> dict[str, Any]:
        """Reads one normalized event emitted from Gemini Live responses."""

        return await self._events.get()

    async def _send_json(self, payload: dict[str, Any]) -> None:
        if self._socket is None:
            raise RuntimeError("Gemini Live connection not initialized.")

        async with self._send_lock:
            await self._socket.send(json.dumps(payload))

    async def _receiver_loop(self) -> None:
        if self._socket is None:
            return

        try:
            async for message in self._socket:
                event = self._normalize_message(message)
                for chunk in event:
                    await self._events.put(chunk)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self._events.put({"type": "session.error", "message": str(exc)})
        finally:
            if not self._closed:
                await self._events.put({"type": "session.closed"})

    def _normalize_message(self, message: str) -> list[dict[str, Any]]:
        payload = json.loads(message)
        normalized: list[dict[str, Any]] = []

        if "error" in payload:
            normalized.append({"type": "session.error", "message": json.dumps(payload["error"])})
            return normalized

        server_content = payload.get("serverContent") or payload.get("server_content") or {}
        model_turn = server_content.get("modelTurn") or server_content.get("model_turn") or {}
        parts = model_turn.get("parts", [])

        for part in parts:
            text = part.get("text")
            if text:
                normalized.append({"type": "triage.partial_text", "text": text})
                triage = self._try_parse_triage_json(text)
                if triage is not None:
                    normalized.append({"type": "triage.result", "triage": triage})

            inline_data = part.get("inlineData") or part.get("inline_data")
            if inline_data and inline_data.get("data"):
                normalized.append(
                    {
                        "type": "audio.output",
                        "mime_type": inline_data.get("mime_type", "audio/wav"),
                        "audio_base64": inline_data["data"],
                    }
                )

        if server_content.get("turnComplete") or server_content.get("turn_complete"):
            normalized.append({"type": "turn.complete"})

        if not normalized:
            normalized.append({"type": "debug.raw", "payload": payload})

        return normalized

    def _try_parse_triage_json(self, text: str) -> dict[str, Any] | None:
        stripped = text.strip()

        direct = self._safe_json_loads(stripped)
        if direct:
            return self._normalize_triage(direct)

        fenced_match = re.search(r"```json\s*(\{.*?\})\s*```", stripped, re.DOTALL)
        if fenced_match:
            fenced_obj = self._safe_json_loads(fenced_match.group(1))
            if fenced_obj:
                return self._normalize_triage(fenced_obj)

        brace_match = re.search(r"(\{[\s\S]*\})", stripped)
        if brace_match:
            brace_obj = self._safe_json_loads(brace_match.group(1))
            if brace_obj:
                return self._normalize_triage(brace_obj)

        return None

    @staticmethod
    def _safe_json_loads(raw: str) -> dict[str, Any] | None:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None

    @staticmethod
    def _normalize_triage(payload: dict[str, Any]) -> dict[str, Any]:
        urgency = payload.get("urgency_level") or payload.get("urgency") or "Standard"
        reasoning = payload.get("reasoning") or "Insufficient model response."
        actions = payload.get("suggested_immediate_actions") or payload.get("suggested_actions") or []
        input_summary = payload.get("input_summary") or ""

        if not isinstance(actions, list):
            actions = [str(actions)]

        return {
            "urgency_level": str(urgency),
            "reasoning": str(reasoning),
            "suggested_immediate_actions": [str(item) for item in actions],
            "input_summary": str(input_summary),
        }
