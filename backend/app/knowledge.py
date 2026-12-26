"""Loads markdown knowledge files, chunks them, and offers lexical search."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)
HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
STEP_RE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.+?)\s*$")

STOPWORDS = {
    # English
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on",
    "or", "please", "that", "the", "this", "to", "want", "what", "with",
    "you", "your", "help", "need", "should", "would", "could", "tell",
    # Hindi (common function words)
    "कैसे", "करना", "करें", "करूं", "करूँ", "है", "हैं", "मुझे", "मैं", "को",
    "से", "का", "की", "के", "में", "पर", "एक", "और", "क्या", "लिए", "हूं",
    "हूँ", "यह", "वह", "कोई", "कुछ", "बताओ", "बताएं", "चाहिए", "चाहता",
    "चाहती", "मदद", "कर", "दो", "हो", "तो", "भी", "ना", "नहीं",
}


def tokenize(text: str) -> list[str]:
    return [token for token in TOKEN_RE.findall(text.lower()) if token not in STOPWORDS]


@dataclass
class KnowledgeDoc:
    title: str
    source: str
    language: str
    tags: list[str]
    body: str


@dataclass
class KnowledgeChunk:
    id: str
    title: str
    source: str
    language: str
    tags: list[str]
    text: str
    chunk_index: int
    extra: dict = field(default_factory=dict)


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw
    meta: dict[str, str] = {}
    for line in parts[1].strip().splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip().lower()] = value.strip().strip('"').strip("'")
    return meta, parts[2].lstrip("\n")


def _title_from_body(body: str, fallback: str) -> str:
    for line in body.splitlines():
        if line.strip().startswith("# "):
            return line.strip()[2:].strip()
    return fallback


def chunk_text(text: str, max_chars: int = 650, overlap: int = 80) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            flush()
            pieces = re.split(r"(?<=[.!?।])\s+|\n+", paragraph)
            for piece in pieces:
                piece = piece.strip()
                if not piece:
                    continue
                if current and len(current) + len(piece) + 1 > max_chars:
                    flush()
                current = f"{current}\n{piece}".strip() if current else piece
            continue

        if current and len(current) + len(paragraph) + 2 > max_chars:
            previous = current
            flush()
            tail = previous[-overlap:].strip() if overlap else ""
            current = f"{tail}\n\n{paragraph}".strip() if tail else paragraph
        else:
            current = f"{current}\n\n{paragraph}".strip() if current else paragraph

    flush()
    return chunks


class KnowledgeBase:
    def __init__(self, knowledge_dir: Path) -> None:
        self.knowledge_dir = knowledge_dir
        self.docs: list[KnowledgeDoc] = []
        self.chunks: list[KnowledgeChunk] = []

    def load(self) -> list[KnowledgeDoc]:
        self.docs = []
        self.chunks = []
        if not self.knowledge_dir.exists():
            return []

        for path in sorted(self.knowledge_dir.rglob("*.md")):
            raw = path.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            relative = path.relative_to(self.knowledge_dir).as_posix()
            language = meta.get("language") or (
                path.parent.name if path.parent.name in ("en", "hi") else "en"
            )
            title = meta.get("title") or _title_from_body(body, path.stem.replace("-", " ").title())
            tags = [tag.strip() for tag in meta.get("tags", "").split(",") if tag.strip()]
            doc = KnowledgeDoc(
                title=title,
                source=relative,
                language=language,
                tags=tags,
                body=body.strip(),
            )
            self.docs.append(doc)
            for index, chunk in enumerate(chunk_text(doc.body)):
                self.chunks.append(
                    KnowledgeChunk(
                        id=f"{relative}#{index}",
                        title=title,
                        source=relative,
                        language=language,
                        tags=tags,
                        text=chunk,
                        chunk_index=index,
                    )
                )
        return self.docs

    def lexical_search(
        self, query: str, language: str | None = None, limit: int = 4
    ) -> list[tuple[float, KnowledgeChunk]]:
        query_tokens = set(tokenize(query))
        if not query_tokens:
            return []

        scored: list[tuple[float, KnowledgeChunk]] = []
        for chunk in self.chunks:
            chunk_tokens = set(tokenize(f"{chunk.title} {chunk.text} {' '.join(chunk.tags)}"))
            overlap = len(query_tokens & chunk_tokens)
            if overlap == 0:
                continue
            score = overlap / math.sqrt(len(query_tokens))
            if language and chunk.language == language:
                score += 0.15
            scored.append((score, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[:limit]

    def doc_infos(self) -> list[dict]:
        counts: dict[str, int] = {}
        for chunk in self.chunks:
            counts[chunk.source] = counts.get(chunk.source, 0) + 1
        return [
            {
                "title": doc.title,
                "source": doc.source,
                "language": doc.language,
                "tags": doc.tags,
                "chunks": counts.get(doc.source, 0),
            }
            for doc in self.docs
        ]


def extract_steps(text: str) -> list[str]:
    steps: list[str] = []
    for line in text.splitlines():
        match = STEP_RE.match(line)
        if match:
            steps.append(match.group(1).strip())
    return steps


def extract_summary(text: str) -> str:
    """Return the first non-heading, non-step prose lines from a chunk."""
    prose: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or HEADING_RE.match(stripped) or STEP_RE.match(stripped):
            continue
        prose.append(stripped)
        if len(" ".join(prose)) >= 180:
            break
    return " ".join(prose).strip()
