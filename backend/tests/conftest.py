import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

# Run the test suite without Ollama, cloud keys, Whisper, or a Qdrant server.
os.environ["EMBEDDING_PROVIDER"] = "hash"
os.environ["LLM_PROVIDER"] = "fallback"
os.environ["STT_PROVIDER"] = "none"
os.environ["QDRANT_URL"] = ""
os.environ["QDRANT_PATH"] = tempfile.mkdtemp(prefix="saathi-test-qdrant-")
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="saathi-test-data-")
os.environ["KNOWLEDGE_DIR"] = str(ROOT / "knowledge")
os.environ["FRONTEND_DIR"] = str(ROOT / "frontend")
