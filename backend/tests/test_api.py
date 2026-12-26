from fastapi.testclient import TestClient

from app.main import app


def test_health_frontend_and_knowledge():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        body = health.json()
        assert body["status"] == "ok"
        assert body["embeddings"]["active"] == "hash"
        assert body["llm"]["mode"] == "fallback"
        assert body["knowledge"]["documents"] == 12
        assert body["knowledge"]["chunks"] > 0

        page = client.get("/")
        assert page.status_code == 200
        assert "Saathi" in page.text
        assert "micBtn" in page.text

        docs = client.get("/api/knowledge")
        assert docs.status_code == 200
        assert len(docs.json()) == 12


def test_clarifying_question_then_followup():
    session_id = "test-bill-session"
    with TestClient(app) as client:
        first = client.post(
            "/api/chat",
            json={"session_id": session_id, "text": "I want to pay a bill.", "language": "en"},
        )
        assert first.status_code == 200
        first_body = first.json()
        assert first_body["needs_clarification"] is True
        assert "Which bill" in first_body["question"]
        assert first_body["answer"] is None
        assert first_body["provider"] == "fallback"

        second = client.post(
            "/api/chat",
            json={"session_id": session_id, "text": "electricity bill", "language": "en"},
        )
        assert second.status_code == 200
        second_body = second.json()
        assert second_body["needs_clarification"] is False
        assert second_body["answer"]
        assert len(second_body["steps"]) >= 3
        assert any("pay-bill" in source["source"] for source in second_body["sources"])

        history = client.get(f"/api/history/{session_id}")
        assert history.status_code == 200
        turns = history.json()
        assert len(turns) == 4
        assert [turn["role"] for turn in turns] == ["user", "assistant", "user", "assistant"]
        assert turns[1]["meta"]["needs_clarification"] is True
        assert turns[3]["meta"]["answer"]

        cleared = client.delete(f"/api/history/{session_id}")
        assert cleared.status_code == 200
        assert cleared.json()["cleared"] is True
        assert client.get(f"/api/history/{session_id}").json() == []


def test_hindi_auto_detection_and_followup():
    session_id = "test-hindi-session"
    with TestClient(app) as client:
        first = client.post(
            "/api/chat",
            json={"session_id": session_id, "text": "मुझे बिल भरना है।", "language": "auto"},
        )
        assert first.status_code == 200
        first_body = first.json()
        assert first_body["language"] == "hi"
        assert first_body["needs_clarification"] is True
        assert "कौन-सा बिल" in first_body["question"]

        second = client.post(
            "/api/chat",
            json={"session_id": session_id, "text": "बिजली", "language": "auto"},
        )
        assert second.status_code == 200
        second_body = second.json()
        assert second_body["language"] == "hi"
        assert second_body["needs_clarification"] is False
        assert second_body["steps"]
        assert any("pay-bill" in source["source"] for source in second_body["sources"])


def test_safety_overrides():
    with TestClient(app) as client:
        emergency = client.post(
            "/api/chat",
            json={
                "session_id": "test-safety-1",
                "text": "I have chest pain and cannot breathe",
                "language": "en",
            },
        )
        assert emergency.status_code == 200
        emergency_body = emergency.json()
        assert emergency_body["provider"] == "safety"
        assert emergency_body["needs_clarification"] is False
        assert "112" in emergency_body["answer"]

        scam = client.post(
            "/api/chat",
            json={"session_id": "test-safety-2", "text": "Someone asked for my OTP", "language": "en"},
        )
        assert scam.status_code == 200
        scam_body = scam.json()
        assert scam_body["provider"] == "safety"
        assert "OTP" in scam_body["answer"]

        howto = client.post(
            "/api/chat",
            json={
                "session_id": "test-safety-3",
                "text": "How do I save an emergency contact?",
                "language": "en",
            },
        )
        assert howto.status_code == 200
        howto_body = howto.json()
        assert howto_body["provider"] == "fallback"
        assert howto_body["needs_clarification"] is False
        assert howto_body["steps"]


def test_llm_path_uses_retrieval_and_parses_json(monkeypatch):
    with TestClient(app) as client:
        rag = app.state.rag
        captured = {}

        def fake_complete(messages, temperature=0.2):
            captured["messages"] = messages
            return (
                '{"needs_clarification": false, "question": "", '
                '"answer": "Here is how to make the call.", '
                '"steps": ["Open WhatsApp.", "Tap the video camera icon."], '
                '"language": "en"}',
                "local",
            )

        monkeypatch.setattr(rag.llm, "complete_json", fake_complete)
        response = client.post(
            "/api/chat",
            json={
                "session_id": "test-llm-path",
                "text": "How do I make a WhatsApp video call?",
                "language": "en",
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["provider"] == "local"
        assert body["needs_clarification"] is False
        assert body["answer"] == "Here is how to make the call."
        assert body["steps"] == ["Open WhatsApp.", "Tap the video camera icon."]
        assert any("WhatsApp" in source["title"] for source in body["sources"])

        prompt = captured["messages"][1]["content"]
        assert "KNOWLEDGE SNIPPETS" in prompt
        assert "WhatsApp" in prompt
        assert "USER MESSAGE: How do I make a WhatsApp video call?" in prompt


def test_llm_clarification_and_invalid_json_fallback(monkeypatch):
    with TestClient(app) as client:
        rag = app.state.rag

        monkeypatch.setattr(
            rag.llm,
            "complete_json",
            lambda messages, temperature=0.2: (
                '{"needs_clarification": true, "question": "Which bill do you mean?", '
                '"answer": "", "steps": [], "language": "en"}',
                "local",
            ),
        )
        first = client.post(
            "/api/chat",
            json={"session_id": "test-llm-clarify", "text": "I want to pay a bill.", "language": "en"},
        ).json()
        assert first["provider"] == "local"
        assert first["needs_clarification"] is True
        assert first["question"] == "Which bill do you mean?"

        monkeypatch.setattr(
            rag.llm,
            "complete_json",
            lambda messages, temperature=0.2: ("this is not json", "local"),
        )
        second = client.post(
            "/api/chat",
            json={
                "session_id": "test-llm-bad-json",
                "text": "How do I set a medicine reminder?",
                "language": "en",
            },
        ).json()
        assert second["provider"] == "fallback"
        assert second["needs_clarification"] is False
        assert second["steps"]


def test_voice_endpoint_reports_disabled_stt():
    with TestClient(app) as client:
        response = client.post(
            "/api/voice",
            data={"session_id": "test-voice", "language": "en"},
            files={"audio": ("voice.webm", b"not-real-audio", "audio/webm")},
        )
        assert response.status_code == 503
        assert "disabled" in response.json()["detail"].lower()


def test_voice_endpoint_with_stubbed_transcription(monkeypatch):
    with TestClient(app) as client:
        rag = app.state.rag
        monkeypatch.setattr(
            rag.stt,
            "transcribe",
            lambda audio, filename="audio.webm", language=None: (
                "How do I make a WhatsApp video call?",
                "en",
            ),
        )
        response = client.post(
            "/api/voice",
            data={"session_id": "test-voice-ok", "language": "auto"},
            files={"audio": ("voice.webm", b"fake-audio-bytes", "audio/webm")},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["transcribed_text"] == "How do I make a WhatsApp video call?"
        assert body["language"] == "en"
        assert body["needs_clarification"] is False
        assert body["steps"]
