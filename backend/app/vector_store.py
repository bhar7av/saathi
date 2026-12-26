"""Thin wrapper around Qdrant for knowledge chunks and conversation history."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)

from .config import Settings


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VectorStore:
    def __init__(self, settings: Settings, dim: int) -> None:
        self.settings = settings
        self.dim = dim
        self.knowledge_collection = settings.knowledge_collection
        self.history_collection = settings.history_collection

        if settings.qdrant_url:
            self.client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key or None,
                timeout=30,
            )
        else:
            settings.qdrant_path.parent.mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=str(settings.qdrant_path))

    # ------------------------------------------------------------------ setup
    def _exists(self, collection: str) -> bool:
        try:
            return bool(self.client.collection_exists(collection))
        except Exception:  # noqa: BLE001 - older qdrant-client
            names = {item.name for item in self.client.get_collections().collections}
            return collection in names

    def _create(self, collection: str) -> None:
        self.client.create_collection(
            collection_name=collection,
            vectors_config=VectorParams(size=self.dim, distance=Distance.COSINE),
        )

    def ensure_collections(self) -> None:
        for collection in (self.knowledge_collection, self.history_collection):
            if not self._exists(collection):
                self._create(collection)

    def recreate_collection(self, collection: str) -> None:
        if self._exists(collection):
            self.client.delete_collection(collection_name=collection)
        self._create(collection)

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ writes
    def upsert(self, collection: str, points: list[dict[str, Any]]) -> None:
        if not points:
            return
        structs = [
            PointStruct(id=point["id"], vector=point["vector"], payload=point["payload"])
            for point in points
        ]
        self.client.upsert(collection_name=collection, points=structs, wait=True)

    def add_history_turn(
        self,
        *,
        session_id: str,
        role: str,
        text: str,
        language: str,
        vector: list[float],
        meta: dict[str, Any] | None = None,
        created_at: str | None = None,
    ) -> None:
        import uuid

        point_id = str(uuid.uuid4())
        payload = {
            "session_id": session_id,
            "role": role,
            "text": text,
            "language": language,
            "created_at": created_at or utc_now(),
            "meta": meta or {},
        }
        self.upsert(
            self.history_collection,
            [{"id": point_id, "vector": vector, "payload": payload}],
        )

    def delete_session_history(self, session_id: str) -> None:
        self.client.delete(
            collection_name=self.history_collection,
            points_selector=FilterSelector(filter=self._session_filter(session_id)),
            wait=True,
        )

    # ------------------------------------------------------------------ reads
    def count(self, collection: str) -> int:
        try:
            return int(self.client.count(collection_name=collection, exact=True).count)
        except Exception:  # noqa: BLE001
            return 0

    def _session_filter(self, session_id: str) -> Filter:
        return Filter(
            must=[
                FieldCondition(key="session_id", match=MatchValue(value=session_id))
            ]
        )

    def search(
        self,
        collection: str,
        vector: list[float],
        limit: int,
        query_filter: Filter | None = None,
    ) -> list[Any]:
        response = self.client.query_points(
            collection_name=collection,
            query=vector,
            query_filter=query_filter,
            limit=limit,
            with_payload=True,
        )
        return list(response.points)

    def search_knowledge(
        self, vector: list[float], limit: int, language: str | None = None
    ) -> list[Any]:
        if language in ("en", "hi"):
            language_filter = Filter(
                must=[
                    FieldCondition(key="language", match=MatchValue(value=language))
                ]
            )
            hits = self.search(
                self.knowledge_collection, vector, limit, query_filter=language_filter
            )
            if hits:
                return hits
        return self.search(self.knowledge_collection, vector, limit)

    def search_history(
        self, session_id: str, vector: list[float], limit: int
    ) -> list[Any]:
        return self.search(
            self.history_collection,
            vector,
            limit,
            query_filter=self._session_filter(session_id),
        )

    def get_recent_history(self, session_id: str, limit: int = 20) -> list[dict[str, Any]]:
        points, _ = self.client.scroll(
            collection_name=self.history_collection,
            scroll_filter=self._session_filter(session_id),
            limit=max(limit * 4, 100),
            with_payload=True,
            with_vectors=False,
        )
        payloads = [point.payload for point in points if point.payload]
        payloads.sort(key=lambda item: item.get("created_at", ""))
        return payloads[-limit:]

    def export_history(self) -> list[dict[str, Any]]:
        """Return every history payload so it can be re-embedded after a provider change."""
        payloads: list[dict[str, Any]] = []
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.history_collection,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            payloads.extend(point.payload for point in points if point.payload)
            if offset is None:
                break
        return payloads

    def health(self) -> dict[str, Any]:
        try:
            return {
                "ok": True,
                "knowledge_points": self.count(self.knowledge_collection),
                "history_points": self.count(self.history_collection),
            }
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}
