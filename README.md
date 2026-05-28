# WhisperAI

> **Universal Media Knowledge Assistant** — transcribe YouTube videos and audio files, then interact with the content via RAG-powered Q&A, summaries and notes.

## Quick Start

### Prerequisites
| Tool | Version |
|------|---------|
| Python | 3.11+ |
| Node.js | 20+ |
| ffmpeg | latest |
| Ollama | latest (with `qwen2.5:7b` pulled) |

### Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
cp .env.example .env                              # then edit .env
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for full design docs.

## License
MIT
