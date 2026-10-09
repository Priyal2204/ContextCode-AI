@echo off
echo Starting ContextCode AI Backend...
cd /d "%~dp0"
if not exist .env (
    copy .env.example .env
    echo Created .env from .env.example
    echo Edit .env to set your GEMINI_API_KEY or change LLM_PROVIDER to mock
)
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
