from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

LanguageCode = Literal["en", "hi"]
LanguageChoice = Literal["auto", "en", "hi"]


class Source(BaseModel):
    title: str
    source: str
    language: str
    score: float | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: uuid4().hex)
    text: str = Field(min_length=1, max_length=2000)
    language: LanguageChoice = "auto"


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    needs_clarification: bool = False
    question: str | None = None
    answer: str | None = None
    steps: list[str] = Field(default_factory=list)
    language: str = "en"
    sources: list[Source] = Field(default_factory=list)
    provider: str = "fallback"
    transcribed_text: str | None = None


class HistoryTurn(BaseModel):
    role: str
    text: str
    language: str = "en"
    created_at: str
    meta: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    collection: str


class KnowledgeDocInfo(BaseModel):
    title: str
    source: str
    language: str
    tags: list[str] = Field(default_factory=list)
    chunks: int = 0
