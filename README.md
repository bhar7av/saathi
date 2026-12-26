# Saathi — a voice-first helper for older adults

[![CI](https://github.com/bhar7av/saathi/actions/workflows/ci.yml/badge.svg)](https://github.com/bhar7av/saathi/actions/workflows/ci.yml)

Saathi (साथी, "companion") is a simple voice companion for older adults who keep asking
*"how do I do this?"* on their phone or computer.

It is **not a new operating system**. A custom OS is a multi-year project and makes
support harder. Saathi is a large-button web app (installable as a PWA) that sits on
top of Windows, Android, or a tablet. Later, the same UI can be wrapped as a desktop
or Android launcher without rewriting the backend.

## What it does

- **Big microphone button** — tap, speak, tap stop. Audio is transcribed locally with
  `faster-whisper` (no audio sent to a cloud provider by default).
- **English + Hindi** — auto-detects Devanagari, or the user can pick a language.
- **Counter-questions** — if a request is vague ("I want to pay a bill"), Saathi asks
  one short clarifying question ("Which bill — electricity, water, phone, or gas?")
  and continues from the answer.
- **RAG pipeline** — retrieves relevant chunks from `knowledge/` (markdown how-to
  guides) and passes them to the model as reference material.
- **Vector database history** — Qdrant stores both knowledge chunks and every
  conversation turn, so Saathi can recall relevant past turns and show chat history.
- **Local-first AI** — Ollama runs `qwen2.5:3b` for chat and `bge-m3` for multilingual
  embeddings. If `OPENAI_API_KEY` is set, an OpenAI-compatible cloud model is used as
  a fallback when Ollama is unavailable.
- **Works without a model** — if Ollama is not installed, a deterministic hash
  embedding + rule-based helper still answers from the knowledge base and asks
  clarifying questions. This makes the app usable immediately.
- **Safety layer** — emergency and scam messages are handled by deterministic rules
  before any model runs. Saathi never asks for OTP, PIN, password, or CVV.
- **Senior-friendly UI** — large text, A−/A+ controls, high contrast, read-aloud with
  browser speech synthesis, keyboard-friendly, reduced-motion support, PWA install.
- **Docker Compose** — Qdrant, Ollama, a model puller, and the API in one command.

## Architecture

```text
┌──────────────────────────── Browser / tablet / phone ────────────────────────────┐
│  PWA (HTML/CSS/JS)                                                               │
│  big mic button · chat bubbles · clarification card · read aloud · A+/A−        │
└───────────────────────────────────┬──────────────────────────────────────────────┘
                                    │ HTTP (JSON + audio upload)
┌───────────────────────────────────▼──────────────────────────────────────────────┐
│  FastAPI backend (backend/app)                                                   │
│                                                                                  │
│  /api/voice ──► faster-whisper (local STT) ──┐                                   │
│  /api/chat  ─────────────────────────────────┼──► RAGService                     │
│                                              │       │                           │
│                                              │       ├─► Embeddings (bge-m3 /    │
│                                              │       │      OpenAI / hash)        │
│                                              │       ├─► Qdrant                   │
│                                              │       │     ├─ saathi_knowledge    │
│                                              │       │     └─ saathi_history      │
│                                              │       ├─► LLM: Ollama ─► cloud     │
│                                              │       └─► rule fallback + safety   │
│                                              │                                     │
│  /api/history/{session} · /api/ingest · /api/knowledge · /api/health             │
└───────────────────────────────────┬──────────────────────────────────────────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              ▼                     ▼                     ▼
        Qdrant (vectors)      Ollama (chat + embed)   faster-whisper cache
```

### Request flow

1. User speaks or types a message.
2. Language is resolved (`auto` → Devanagari check, or Whisper's detected language).
3. Emergency / scam rules run first. If matched, a fixed safe answer is returned.
4. The query is embedded and used to search:
   - the `saathi_knowledge` collection (filtered by language when possible), and
   - the `saathi_history` collection (filtered by `session_id`).
5. Recent turns + relevant past turns + knowledge snippets are put into a strict JSON
   prompt. The model returns either a clarifying question or a short answer + steps.
6. If the model is unreachable or returns invalid JSON, the rule-based fallback
   answers from the knowledge base.
7. The user turn and assistant turn are embedded and saved to Qdrant history.
8. The browser renders the answer, numbered steps, sources, and reads it aloud.

## Quick start with Docker

Requirements: Docker Desktop (or Docker Engine + Compose v2). First run downloads
models, so allow several minutes and a few GB of disk space.

```bash
cp .env.example .env
docker compose up --build
```

Open <http://localhost:8000>.

What starts:

| Service | Purpose | Port |
| --- | --- | --- |
| `api` | FastAPI + frontend + Whisper | `8000` |
| `qdrant` | Vector database | `6333` |
| `ollama` | Local chat + embedding models | `11434` |
| `ollama-pull` | One-shot job that pulls `qwen2.5:3b` and `bge-m3` | — |

Notes:

- The first `ollama-pull` downloads roughly 3 GB of models. The API waits for it to
  finish so that knowledge and history are embedded in the same vector space.
- Whisper `small` (about 500 MB) downloads on the first voice request and is cached
  in the `whisper_cache` volume.
- On a CPU-only machine, `qwen2.5:3b` works but replies take several seconds. For an
  NVIDIA GPU, uncomment the `deploy` block under `ollama` in `docker-compose.yml`.
- To use cloud fallback, set `OPENAI_API_KEY` (and optionally `OPENAI_BASE_URL` /
  `OPENAI_MODEL`) in `.env`. Any OpenAI-compatible API works.
- To run without downloading models, remove the `ollama-pull` dependency from the
  `api` service and set `LLM_PROVIDER=fallback` and `EMBEDDING_PROVIDER=hash` in `.env`.

## Local development (without Docker)

Use a native Windows/Linux/macOS Python 3.10–3.12. (The MSYS2 Python on this machine
does not have prebuilt wheels for all dependencies, so use the standard python.org
installer or `py -3.10`.)

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Open <http://localhost:8000>.

Without Ollama running, the app automatically starts in **basic mode**:

- embeddings: deterministic `hash` (lexical retrieval)
- LLM: rule-based fallback
- text chat and knowledge answers work
- voice input works if `faster-whisper` can download its model

To enable local AI, install [Ollama](https://ollama.com), then:

```bash
ollama pull qwen2.5:3b
ollama pull bge-m3
```

Restart the API. On startup Saathi detects the embedding provider change and
re-embeds the knowledge base and stored history into the new vector space.

Run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

## Adding your own how-to guides

Put markdown files in `knowledge/en/` or `knowledge/hi/`:

```markdown
---
title: Book a doctor appointment
language: en
tags: doctor, appointment, hospital
---

# Book a doctor appointment

Short introduction.

## Steps

1. First step.
2. Second step.
```

Then re-index:

```bash
curl -X POST "http://localhost:8000/api/ingest?force=true"
```

`force=true` recreates the knowledge collection and re-embeds every guide. History is
not touched. In Docker, `./knowledge` is mounted read-only, so edits on the host are
visible inside the container.

## API reference

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | App status, active embedding provider, LLM order, Qdrant counts |
| `POST` | `/api/chat` | `{session_id, text, language}` → answer / clarification |
| `POST` | `/api/voice` | multipart `audio`, `session_id`, `language` → transcript + answer |
| `GET` | `/api/history/{session_id}` | Full stored conversation for a session |
| `DELETE` | `/api/history/{session_id}` | Delete a session's history |
| `POST` | `/api/ingest?force=true` | Re-index markdown guides |
| `GET` | `/api/knowledge` | List loaded guides and chunk counts |

Example:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"demo","text":"I want to pay a bill.","language":"en"}'
```

```json
{
  "session_id": "demo",
  "reply": "Which bill do you want to pay — electricity, water, phone, or gas?",
  "needs_clarification": true,
  "question": "Which bill do you want to pay — electricity, water, phone, or gas?",
  "answer": null,
  "steps": [],
  "language": "en",
  "sources": [],
  "provider": "fallback"
}
```

## Configuration

All settings are environment variables (see `.env.example`):

| Variable | Default | Notes |
| --- | --- | --- |
| `OLLAMA_CHAT_MODEL` | `qwen2.5:3b` | Any Ollama chat model that supports JSON |
| `OLLAMA_EMBED_MODEL` | `bge-m3` | Multilingual embeddings, 1024 dims |
| `LLM_PROVIDER` | `auto` | `auto`, `ollama`, `openai`, `fallback` |
| `EMBEDDING_PROVIDER` | `auto` | `auto`, `ollama`, `openai`, `hash` |
| `OPENAI_API_KEY` | empty | Enables cloud fallback |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible endpoint |
| `OPENAI_MODEL` | `gpt-4o-mini` | Cloud chat model |
| `WHISPER_MODEL` | `small` | `tiny`, `base`, `small`, `medium`, `large-v3` |
| `WHISPER_DEVICE` | `cpu` in Docker | `cpu`, `cuda`, `auto` |
| `STT_PROVIDER` | `auto` | Set `none` to disable voice input |
| `QDRANT_URL` | empty | Empty → embedded Qdrant at `data/qdrant` |
| `QDRANT_PATH` | `data/qdrant` | Used when `QDRANT_URL` is empty |
| `KNOWLEDGE_DIR` | `knowledge` | Markdown guides directory |
| `FRONTEND_DIR` | `frontend` | Static PWA directory |

## Project layout

```text
saathi/
├── backend/
│   ├── app/
│   │   ├── main.py          FastAPI routes + static PWA
│   │   ├── rag.py           retrieval, prompt, answer, history
│   │   ├── embeddings.py    Ollama / OpenAI / hash embeddings
│   │   ├── vector_store.py  Qdrant knowledge + history collections
│   │   ├── llm.py           Ollama-first + cloud fallback + JSON parsing
│   │   ├── fallback.py      rule-based helper and clarifying questions
│   │   ├── safety.py        emergency / scam overrides
│   │   ├── knowledge.py     markdown loading, chunking, lexical search
│   │   ├── stt.py           faster-whisper wrapper
│   │   ├── prompts.py       system + user prompt
│   │   ├── config.py        env settings
│   │   └── schemas.py       Pydantic request/response models
│   ├── tests/               pytest suite (runs without Ollama/Docker)
│   ├── Dockerfile
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/                PWA (HTML/CSS/JS, no build step)
├── knowledge/en, knowledge/hi
├── .github/workflows/ci.yml CI: ruff, pytest (3.10/3.12), frontend checks
├── docker-compose.yml
├── ruff.toml
├── .env.example
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## Privacy and safety

- By default, audio, chat, embeddings, and vectors stay on your machine.
- If you configure a cloud fallback, the user's message and retrieved snippets are
  sent to that provider. The UI shows "Cloud AI" when a cloud model answered.
- Emergency and scam detection are deterministic and run before the LLM.
- Saathi does not give medical diagnoses or medicine doses. It tells users to ask a
  doctor or pharmacist.
- The app is a helper, not a replacement for family, doctors, or emergency services.

## Known limitations / next steps

- **Not an OS or a true launcher yet.** The PWA can be installed on a home screen;
  the next step would be a thin Tauri/Electron wrapper (Windows) or Android launcher
  that opens this UI and pins favourite contacts/apps.
- **Voice output uses the browser's `speechSynthesis`.** Hindi voice quality depends
  on voices installed on the device. A local Piper TTS container is a good next step.
- **History is per session id stored in browser localStorage.** Clearing browser data
  starts a new session; old sessions remain in Qdrant until deleted.
- **Single-user MVP.** There is no authentication or multi-tenant isolation yet. Do
  not expose port 8000 to the public internet without adding auth and HTTPS.
- **Knowledge is curated, not scraped.** Add trusted guides for the tasks your users
  actually ask about; do not ingest random web pages.
- **Cloud fallback needs an API key.** Without one, local Ollama is the only LLM.

## License

MIT — see [LICENSE](LICENSE).
