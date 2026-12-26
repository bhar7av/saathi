"""RAG pipeline: retrieve knowledge + history, ask the LLM, save the turn."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from .config import Settings
from .embeddings import EmbeddingService, HashEmbeddings
from .fallback import FallbackEngine
from .knowledge import KnowledgeBase
from .llm import LLMService, parse_json_object
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .safety import (
    detect_emergency,
    detect_scam,
    emergency_response,
    scam_response,
)
from .schemas import ChatResponse, HistoryTurn, IngestResponse, Source
from .stt import SpeechToText
from .vector_store import VectorStore, utc_now

logger = logging.getLogger("saathi.rag")


class RAGService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.embeddings = EmbeddingService(settings)
        self.store = VectorStore(settings, self.embeddings.dim)
        self.llm = LLMService(settings)
        self.knowledge = KnowledgeBase(settings.knowledge_dir)
        self.fallback = FallbackEngine(self.knowledge)
        self.stt = SpeechToText(settings)
        self._hash = HashEmbeddings(self.embeddings.dim)

    # ------------------------------------------------------------------ setup
    def startup(self) -> None:
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.knowledge.load()
        self.store.ensure_collections()
        try:
            self._migrate_embeddings_if_needed()
        except Exception as exc:  # noqa: BLE001 - keep the app usable
            logger.warning("Embedding migration skipped: %s", exc)
        if self.store.count(self.settings.knowledge_collection) == 0:
            try:
                self.ingest_knowledge(force=False)
            except Exception as exc:  # noqa: BLE001 - lexical fallback still works
                logger.warning("Knowledge ingestion skipped: %s", exc)

    def _migrate_embeddings_if_needed(self) -> None:
        """Re-embed knowledge + history when the active embedding provider changes."""
        marker = self.settings.data_dir / "embedding_signature.txt"
        current = self.embeddings.name
        previous = marker.read_text(encoding="utf-8").strip() if marker.exists() else None
        if previous is None:
            marker.write_text(current, encoding="utf-8")
            return
        if previous == current:
            return

        logger.info("Embedding provider changed (%s -> %s); re-embedding stored data", previous, current)
        history_payloads = self.store.export_history()
        self.store.recreate_collection(self.settings.knowledge_collection)
        self.store.recreate_collection(self.settings.history_collection)
        self.ingest_knowledge(force=False)

        if history_payloads:
            vectors = self.embeddings.embed([payload.get("text", "") for payload in history_payloads])
            points = [
                {"id": str(uuid.uuid4()), "vector": vector, "payload": payload}
                for payload, vector in zip(history_payloads, vectors, strict=False)
            ]
            self.store.upsert(self.settings.history_collection, points)
        marker.write_text(current, encoding="utf-8")

    def shutdown(self) -> None:
        self.store.close()

    def ingest_knowledge(self, force: bool = False) -> IngestResponse:
        self.knowledge.load()
        chunks = self.knowledge.chunks
        collection = self.settings.knowledge_collection
        if not chunks:
            return IngestResponse(documents=0, chunks=0, collection=collection)

        if force:
            self.store.recreate_collection(collection)
        else:
            self.store.ensure_collections()

        vectors = self.embeddings.embed(
            [f"{chunk.title}\n{chunk.text}" for chunk in chunks]
        )
        points = []
        for chunk, vector in zip(chunks, vectors, strict=False):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"saathi:{chunk.id}"))
            points.append(
                {
                    "id": point_id,
                    "vector": vector,
                    "payload": {
                        "title": chunk.title,
                        "source": chunk.source,
                        "language": chunk.language,
                        "tags": chunk.tags,
                        "text": chunk.text,
                        "chunk_index": chunk.chunk_index,
                    },
                }
            )
        self.store.upsert(collection, points)
        return IngestResponse(
            documents=len(self.knowledge.docs),
            chunks=len(chunks),
            collection=collection,
        )

    # ------------------------------------------------------------- language
    @staticmethod
    def detect_language(text: str, requested: str = "auto") -> str:
        if requested in ("en", "hi"):
            return requested
        devanagari = sum(1 for char in text if "\u0900" <= char <= "\u097F")
        letters = sum(1 for char in text if char.isalpha())
        if devanagari > 0 and devanagari >= max(1, letters * 0.2):
            return "hi"
        return "en"

    # ------------------------------------------------------------ retrieval
    def _retrieve(
        self, query: str, session_id: str, language: str
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[float] | None]:
        knowledge_items: list[dict[str, Any]] = []
        history_items: list[dict[str, Any]] = []
        query_vector: list[float] | None = None

        try:
            query_vector = self.embeddings.embed([query])[0]
        except Exception as exc:  # noqa: BLE001 - lexical fallback below
            logger.warning("Embedding failed, using lexical retrieval: %s", exc)

        if query_vector is not None:
            try:
                hits = self.store.search_knowledge(
                    query_vector, self.settings.top_k_knowledge, language
                )
                for hit in hits:
                    payload = hit.payload or {}
                    knowledge_items.append(
                        {
                            "title": payload.get("title", "Knowledge"),
                            "source": payload.get("source", ""),
                            "language": payload.get("language", language),
                            "text": payload.get("text", ""),
                            "score": round(float(hit.score), 3),
                        }
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Knowledge vector search failed: %s", exc)

            try:
                hits = self.store.search_history(
                    session_id, query_vector, self.settings.top_k_history
                )
                for hit in hits:
                    payload = hit.payload or {}
                    history_items.append(payload)
            except Exception as exc:  # noqa: BLE001
                logger.warning("History vector search failed: %s", exc)

        if not knowledge_items:
            lexical = self.knowledge.lexical_search(
                query, language=language, limit=self.settings.top_k_knowledge
            )
            if not lexical:
                lexical = self.knowledge.lexical_search(
                    query, language=None, limit=self.settings.top_k_knowledge
                )
            for score, chunk in lexical:
                knowledge_items.append(
                    {
                        "title": chunk.title,
                        "source": chunk.source,
                        "language": chunk.language,
                        "text": chunk.text,
                        "score": round(score, 3),
                    }
                )

        return knowledge_items, history_items, query_vector

    @staticmethod
    def _format_turn(payload: dict[str, Any]) -> str:
        speaker = "User" if payload.get("role") == "user" else "Saathi"
        return f"{speaker}: {payload.get('text', '')}"

    # --------------------------------------------------------------- answer
    def _validate_llm_result(self, parsed: dict[str, Any] | None, language: str) -> dict | None:
        if not isinstance(parsed, dict):
            return None
        needs = bool(parsed.get("needs_clarification", False))
        question = str(parsed.get("question") or "").strip()
        answer = str(parsed.get("answer") or "").strip()
        raw_steps = parsed.get("steps") or []
        if isinstance(raw_steps, str):
            steps = [raw_steps.strip()] if raw_steps.strip() else []
        elif isinstance(raw_steps, list):
            steps = [str(step).strip() for step in raw_steps if str(step).strip()]
        else:
            steps = []

        if needs:
            if not question:
                return None
            return {
                "needs_clarification": True,
                "question": question,
                "answer": "",
                "steps": [],
                "language": language,
            }
        if not answer and not steps:
            return None
        if not answer:
            answer = "Here is how to do it:" if language == "en" else "इसे ऐसे करें:"
        return {
            "needs_clarification": False,
            "question": "",
            "answer": answer,
            "steps": steps[:6],
            "language": language,
        }

    def _safe_history_vector(self, text: str) -> list[float]:
        try:
            return self.embeddings.embed([text])[0]
        except Exception:  # noqa: BLE001 - never lose the transcript
            return self._hash.embed([text])[0]

    def _finalize(
        self,
        *,
        session_id: str,
        user_text: str,
        language: str,
        result: dict[str, Any],
        provider: str,
        sources: list[Any],
        query_vector: list[float] | None,
    ) -> ChatResponse:
        needs = bool(result.get("needs_clarification"))
        question = (result.get("question") or "").strip() or None
        answer = (result.get("answer") or "").strip() or None
        steps = [str(step).strip() for step in (result.get("steps") or []) if str(step).strip()]

        if needs:
            reply = question or ""
        else:
            reply = " ".join(part for part in [answer or "", *steps] if part).strip()
        if not reply:
            reply = (
                "मुझे इसके बारे में पूरी जानकारी नहीं है। कृपया थोड़ा और बताएं।"
                if language == "hi"
                else "I am not sure about that yet. Please tell me a little more."
            )
            answer = reply

        source_models: list[Source] = []
        for source in sources:
            if isinstance(source, Source):
                source_models.append(source)
            elif isinstance(source, dict):
                try:
                    source_models.append(Source(**source))
                except Exception:  # noqa: BLE001
                    continue

        user_vector = query_vector or self._safe_history_vector(user_text)
        assistant_vector = self._safe_history_vector(reply)
        try:
            self.store.add_history_turn(
                session_id=session_id,
                role="user",
                text=user_text,
                language=language,
                vector=user_vector,
                created_at=utc_now(),
            )
            self.store.add_history_turn(
                session_id=session_id,
                role="assistant",
                text=reply,
                language=language,
                vector=assistant_vector,
                created_at=utc_now(),
                meta={
                    "needs_clarification": needs,
                    "question": question,
                    "answer": answer,
                    "steps": steps,
                    "sources": [source.model_dump() for source in source_models],
                    "provider": provider,
                },
            )
        except Exception as exc:  # noqa: BLE001 - answering matters more than logging
            logger.warning("Could not save conversation turn: %s", exc)

        return ChatResponse(
            session_id=session_id,
            reply=reply,
            needs_clarification=needs,
            question=question,
            answer=answer,
            steps=steps,
            language=language,
            sources=source_models,
            provider=provider,
        )

    def answer(
        self, session_id: str, text: str, language: str = "auto"
    ) -> ChatResponse:
        text = text.strip()
        lang = self.detect_language(text, language)

        try:
            recent = self.store.get_recent_history(
                session_id, limit=self.settings.max_history_turns * 2
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not load recent history: %s", exc)
            recent = []

        # Deterministic safety overrides run before any model.
        if detect_emergency(text):
            return self._finalize(
                session_id=session_id,
                user_text=text,
                language=lang,
                result=emergency_response(lang),
                provider="safety",
                sources=[],
                query_vector=None,
            )
        if detect_scam(text):
            return self._finalize(
                session_id=session_id,
                user_text=text,
                language=lang,
                result=scam_response(lang),
                provider="safety",
                sources=[],
                query_vector=None,
            )

        knowledge_items, history_items, query_vector = self._retrieve(
            text, session_id, lang
        )

        knowledge_snippets = [
            f"[{index + 1}] ({item['title']} — {item['source']})\n{item['text']}"
            for index, item in enumerate(knowledge_items)
        ]
        recent_lines = [self._format_turn(turn) for turn in recent]
        relevant_lines = [self._format_turn(turn) for turn in history_items]
        sources = [
            Source(
                title=item["title"],
                source=item["source"],
                language=item["language"],
                score=item.get("score"),
            )
            for item in knowledge_items
        ]

        user_prompt = build_user_prompt(
            user_message=text,
            language=lang,
            knowledge_snippets=knowledge_snippets,
            recent_history=recent_lines,
            relevant_history=relevant_lines,
        )
        content, provider = self.llm.complete_json(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ]
        )
        result = self._validate_llm_result(parse_json_object(content), lang)

        if result is None:
            result = self.fallback.answer(text, lang, history=recent)
            provider = "fallback"
            sources = [
                Source(**source)
                for source in (result.get("sources") or [])
                if isinstance(source, dict)
            ]

        return self._finalize(
            session_id=session_id,
            user_text=text,
            language=lang,
            result=result,
            provider=provider or "fallback",
            sources=sources,
            query_vector=query_vector,
        )

    # -------------------------------------------------------------- history
    def history(self, session_id: str) -> list[HistoryTurn]:
        payloads = self.store.get_recent_history(session_id, limit=200)
        return [
            HistoryTurn(
                role=payload.get("role", "assistant"),
                text=payload.get("text", ""),
                language=payload.get("language", "en"),
                created_at=payload.get("created_at", utc_now()),
                meta=payload.get("meta") or {},
            )
            for payload in payloads
        ]

    def clear_history(self, session_id: str) -> None:
        self.store.delete_session_history(session_id)

    # --------------------------------------------------------------- status
    def status(self) -> dict[str, Any]:
        return {
            "embeddings": self.embeddings.status(),
            "llm": self.llm.status(),
            "vector_store": self.store.health(),
            "knowledge": {
                "documents": len(self.knowledge.docs),
                "chunks": len(self.knowledge.chunks),
            },
            "stt": self.stt.status(),
        }
