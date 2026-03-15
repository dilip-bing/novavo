from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from google.cloud import firestore


class FirestoreSessionStore:
    """Persists and retrieves triage sessions from Firestore."""

    def __init__(self, project_id: str, collection_name: str = "triage_sessions") -> None:
        self._client = firestore.Client(project=project_id)
        self._collection = self._client.collection(collection_name)

    async def save_session(self, payload: dict[str, Any]) -> str:
        """Writes a triage session document and returns the document ID."""

        prepared_payload = {
            **payload,
            "timestamp": payload.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        }

        def _write() -> str:
            doc_ref = self._collection.document()
            doc_ref.set(prepared_payload)
            return doc_ref.id

        return await asyncio.to_thread(_write)

    async def list_recent_sessions(self, limit: int = 25) -> list[dict[str, Any]]:
        """Returns recently saved sessions, newest first."""

        def _read() -> list[dict[str, Any]]:
            docs = (
                self._collection.order_by("timestamp", direction=firestore.Query.DESCENDING)
                .limit(limit)
                .stream()
            )
            result: list[dict[str, Any]] = []
            for doc in docs:
                session = doc.to_dict() or {}
                session["id"] = doc.id
                result.append(session)
            return result

        return await asyncio.to_thread(_read)
