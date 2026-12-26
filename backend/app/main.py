from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .config import get_settings
from .rag import RAGService
from .schemas import (
    ChatRequest,
    ChatResponse,
    HistoryTurn,
    IngestResponse,
    KnowledgeDocInfo,
)
from .stt import STTUnavailable

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("saathi")

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    rag = RAGService(settings)
    rag.startup()
    app.state.rag = rag
    app.state.settings = settings
    logger.info(
        "Saathi ready | embeddings=%s | llm=%s | knowledge_chunks=%s",
        rag.embeddings.name,
        rag.llm.mode,
        len(rag.knowledge.chunks),
    )
    try:
        yield
    finally:
        rag.shutdown()


app = FastAPI(
    title="Saathi",
    description="A voice-first, multilingual helper for older adults.",
    version="0.1.0",
    lifespan=lifespan,
)

_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=_origins != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _rag(request: Request) -> RAGService:
    return request.app.state.rag


@app.get("/api/health")
def health(request: Request) -> dict:
    rag = _rag(request)
    return {"status": "ok", "app": settings.app_name, "version": app.version, **rag.status()}


@app.get("/api/status")
def status(request: Request) -> dict:
    return _rag(request).status()


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    if not payload.text.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    try:
        return _rag(request).answer(payload.session_id, payload.text, payload.language)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Chat failed")
        raise HTTPException(status_code=500, detail=f"Could not answer: {exc}") from exc


@app.post("/api/voice", response_model=ChatResponse)
async def voice(
    request: Request,
    audio: UploadFile = File(...),
    session_id: str = Form(...),
    language: str = Form("auto"),
) -> ChatResponse:
    if language not in ("auto", "en", "hi"):
        raise HTTPException(status_code=400, detail="language must be auto, en, or hi")

    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="No audio was received.")
    if len(data) > settings.max_audio_bytes:
        raise HTTPException(
            status_code=413,
            detail="Audio clip is too long. Please keep it under 30 seconds.",
        )

    rag = _rag(request)
    try:
        text, detected = await run_in_threadpool(
            rag.stt.transcribe,
            data,
            audio.filename or "audio.webm",
            language if language in ("en", "hi") else None,
        )
    except STTUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("Transcription failed")
        raise HTTPException(status_code=500, detail=f"Could not understand the audio: {exc}") from exc

    if not text:
        raise HTTPException(
            status_code=422,
            detail="I could not hear any speech. Please try again, or type your question.",
        )

    chosen_language = language if language in ("en", "hi") else detected
    try:
        response = await run_in_threadpool(
            rag.answer, session_id, text, chosen_language
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Voice chat failed")
        raise HTTPException(status_code=500, detail=f"Could not answer: {exc}") from exc

    response.transcribed_text = text
    return response


@app.get("/api/history/{session_id}", response_model=list[HistoryTurn])
def get_history(session_id: str, request: Request) -> list[HistoryTurn]:
    try:
        return _rag(request).history(session_id)
    except Exception as exc:  # noqa: BLE001
        logger.exception("History read failed")
        raise HTTPException(status_code=500, detail=f"Could not load history: {exc}") from exc


@app.delete("/api/history/{session_id}")
def clear_history(session_id: str, request: Request) -> dict:
    try:
        _rag(request).clear_history(session_id)
        return {"cleared": True, "session_id": session_id}
    except Exception as exc:  # noqa: BLE001
        logger.exception("History delete failed")
        raise HTTPException(status_code=500, detail=f"Could not clear history: {exc}") from exc


@app.post("/api/ingest", response_model=IngestResponse)
def ingest(request: Request, force: bool = Query(False)) -> IngestResponse:
    try:
        return _rag(request).ingest_knowledge(force=force)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=503, detail=f"Could not ingest knowledge: {exc}") from exc


@app.get("/api/knowledge", response_model=list[KnowledgeDocInfo])
def knowledge(request: Request) -> list[KnowledgeDocInfo]:
    rag = _rag(request)
    return [KnowledgeDocInfo(**item) for item in rag.knowledge.doc_infos()]


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/manifest.webmanifest", include_in_schema=False)
def manifest() -> FileResponse:
    return FileResponse(
        settings.frontend_dir / "manifest.webmanifest",
        media_type="application/manifest+json",
    )


# Serve the PWA at the root. API routes above take precedence.
if settings.frontend_dir.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(settings.frontend_dir), html=True),
        name="frontend",
    )
