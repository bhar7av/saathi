"""Embedding providers with a deterministic offline fallback.

The provider is chosen once at startup and pinned for the process lifetime so
that the knowledge collection and the history collection always live in the
same vector space. Restart the API after starting Ollama / pulling models.
"""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

import httpx

from .config import Settings

TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _fit_dim(vector: list[float], dim: int) -> list[float]:
    """Keep Qdrant's collection dimension stable across embedding models."""
    if len(vector) == dim:
        return vector
    if len(vector) > dim:
        return vector[:dim]
    return vector + [0.0] * (dim - len(vector))


class EmbeddingBackend(ABC):
    name: str

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError


class HashEmbeddings(EmbeddingBackend):
    """Lexical hashing embedding. No model, no network, deterministic."""

    def __init__(self, dim: int) -> None:
        self.dim = dim
        self.name = "hash"

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vector = [0.0] * self.dim
            tokens = TOKEN_RE.findall(text.lower())
            features = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False)]
            for feature in features:
                digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
                index = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] & 1 else -1.0
                vector[index] += sign
            vectors.append(_normalize(vector))
        return vectors


class OllamaEmbeddings(EmbeddingBackend):
    def __init__(self, base_url: str, model: str, dim: int, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dim = dim
        self.timeout = timeout
        self.name = f"ollama:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/api/embed",
                json={"model": self.model, "input": texts},
            )
            if response.status_code == 404:
                # Older Ollama versions only expose /api/embeddings.
                vectors = []
                for text in texts:
                    legacy = client.post(
                        f"{self.base_url}/api/embeddings",
                        json={"model": self.model, "prompt": text},
                    )
                    legacy.raise_for_status()
                    vectors.append(legacy.json()["embedding"])
            else:
                response.raise_for_status()
                vectors = response.json()["embeddings"]

        if len(vectors) != len(texts):
            raise RuntimeError(
                f"Ollama returned {len(vectors)} embeddings for {len(texts)} inputs"
            )
        return [_normalize(_fit_dim([float(v) for v in vec], self.dim)) for vec in vectors]


class OpenAIEmbeddings(EmbeddingBackend):
    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        dim: int,
        timeout: float,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self.timeout = timeout
        self.name = f"openai:{model}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload: dict = {"model": self.model, "input": texts, "dimensions": self.dim}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                f"{self.base_url}/embeddings", headers=headers, json=payload
            )
            if response.status_code in (400, 422):
                # Some OpenAI-compatible providers do not accept `dimensions`.
                payload.pop("dimensions", None)
                response = client.post(
                    f"{self.base_url}/embeddings", headers=headers, json=payload
                )
            response.raise_for_status()
            data = sorted(response.json()["data"], key=lambda item: item.get("index", 0))
        return [
            _normalize(_fit_dim([float(v) for v in item["embedding"]], self.dim))
            for item in data
        ]


class EmbeddingService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.dim = settings.embedding_dim
        self.last_error: str | None = None
        self.backend = self._choose_backend()

    def _candidates(self) -> list[EmbeddingBackend]:
        mode = self.settings.embedding_provider.lower()
        candidates: list[EmbeddingBackend] = []

        if mode in ("auto", "ollama"):
            candidates.append(
                OllamaEmbeddings(
                    base_url=self.settings.ollama_url,
                    model=self.settings.ollama_embed_model,
                    dim=self.dim,
                    timeout=self.settings.embedding_timeout,
                )
            )
        if mode in ("auto", "openai") and self.settings.openai_api_key:
            candidates.append(
                OpenAIEmbeddings(
                    base_url=self.settings.openai_base_url,
                    api_key=self.settings.openai_api_key,
                    model=self.settings.openai_embed_model,
                    dim=self.dim,
                    timeout=self.settings.embedding_timeout,
                )
            )
        if mode != "hash":
            candidates.append(HashEmbeddings(self.dim))
        return candidates

    def _choose_backend(self) -> EmbeddingBackend:
        candidates = self._candidates()
        if not candidates:
            return HashEmbeddings(self.dim)
        for candidate in candidates:
            try:
                candidate.embed(["health check"])
                return candidate
            except Exception as exc:  # noqa: BLE001 - probe every provider
                self.last_error = f"{candidate.name}: {exc}"
        return HashEmbeddings(self.dim)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            return self.backend.embed(texts)
        except Exception as exc:  # noqa: BLE001 - surface a useful error
            self.last_error = f"{self.backend.name}: {exc}"
            raise

    @property
    def name(self) -> str:
        return self.backend.name

    def status(self) -> dict:
        return {
            "active": self.backend.name,
            "dim": self.dim,
            "fallback": self.backend.name == "hash",
            "last_error": self.last_error,
        }
