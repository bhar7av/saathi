from pathlib import Path

from app.knowledge import KnowledgeBase, chunk_text, extract_steps
from app.llm import parse_json_object
from app.rag import RAGService
from app.safety import detect_emergency, detect_scam

ROOT = Path(__file__).resolve().parents[2]


def test_chunk_text_splits_long_markdown():
    text = "# Title\n\n" + "\n\n".join(f"Paragraph {i} " + ("word " * 60) for i in range(6))
    chunks = chunk_text(text, max_chars=300, overlap=40)
    assert len(chunks) > 1
    assert all(len(chunk) <= 420 for chunk in chunks)


def test_extract_steps():
    text = "Intro\n\n1. First step\n2. Second step\n- Third step\n"
    assert extract_steps(text) == ["First step", "Second step", "Third step"]


def test_parse_json_object_handles_fences_and_noise():
    assert parse_json_object('```json\n{"answer": "ok"}\n```') == {"answer": "ok"}
    assert parse_json_object('Here: {"answer": "ok"} done') == {"answer": "ok"}
    assert parse_json_object("not json") is None


def test_language_detection():
    assert RAGService.detect_language("How do I pay a bill?", "auto") == "en"
    assert RAGService.detect_language("मुझे बिल भरना है", "auto") == "hi"
    assert RAGService.detect_language("How do I pay a bill?", "hi") == "hi"


def test_safety_detection():
    assert detect_emergency("I have chest pain and cannot breathe")
    assert not detect_emergency("How do I save an emergency contact?")
    assert detect_scam("Someone asked for my OTP")
    assert not detect_scam("How do I make a WhatsApp video call?")


def test_knowledge_base_loads_both_languages():
    kb = KnowledgeBase(ROOT / "knowledge")
    docs = kb.load()
    assert len(docs) == 12
    assert {doc.language for doc in docs} == {"en", "hi"}
    results = kb.lexical_search("WhatsApp video call", language="en", limit=3)
    assert results
    assert "whatsapp" in results[0][1].source
    results_hi = kb.lexical_search("वीडियो कॉल", language="hi", limit=3)
    assert results_hi
    assert results_hi[0][1].language == "hi"
