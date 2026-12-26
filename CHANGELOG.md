# Changelog

All notable changes to Saathi are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-26

First public MVP.

### Added

- Voice-first, bilingual (English + Hindi) helper PWA with large-touch UI,
  read-aloud, text-size controls, and auto language detection.
- FastAPI backend with `/api/chat`, `/api/voice`, `/api/history/{session_id}`,
  `/api/ingest`, `/api/knowledge`, and `/api/health`.
- RAG pipeline over Qdrant (`saathi_knowledge` and `saathi_history` collections)
  with Ollama (`qwen2.5:3b`, `bge-m3`), optional OpenAI-compatible cloud
  fallback, and offline hash-embedding + rule-based fallback mode.
- Local speech-to-text via `faster-whisper` with per-request language passing.
- Deterministic emergency and scam safety overrides that run before the LLM.
- Rule-based clarification questions for vague requests, continuing from the
  user's follow-up answer.
- 12 curated knowledge guides covering six topics in English and Hindi.
- Docker Compose stack: Qdrant, Ollama, a one-shot model puller, and the API.
- 14 backend tests covering clarification flow, Hindi detection, safety
  overrides, RAG/LLM paths, and the voice endpoint.
- GitHub Actions CI: ruff lint and pytest on Python 3.10 and 3.12, plus frontend
  JavaScript syntax and PWA asset checks.
- PWA PNG icons, MIT license, and README documentation.

[0.1.0]: https://github.com/bhar7av/saathi/releases/tag/v0.1.0
