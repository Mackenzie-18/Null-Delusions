"""
Null Delusions — a small, hallucination-resistant chat app on top of Gemini.

Run with:  python main.py            (starts the web server)
       or:  python main.py --cli     (starts a plain terminal chat)
"""

import json
import os
import sys
import uuid
from pathlib import Path
from threading import Lock
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from google import genai
    from google.genai import types
except ImportError as error:  # pragma: no cover
    raise SystemExit(
        "The 'google-genai' package isn't installed.\n"
        "Run: pip install -r requirements.txt"
    ) from error


BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
SESSION_COOKIE = "nd_session"


# --------------------------------------------------------------------------
# Configuration helpers
# --------------------------------------------------------------------------

def load_api_key() -> str:
    """Look for the API key in the environment first, then api_key.txt."""
    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()

    key_file = BASE_DIR / "api_key.txt"
    if not key_file.exists():
        raise FileNotFoundError(
            "No Gemini API key found. Either set the GEMINI_API_KEY environment "
            "variable, or create an api_key.txt file next to main.py containing "
            "just your key."
        )

    api_key = key_file.read_text(encoding="utf-8").strip()
    if not api_key:
        raise ValueError("api_key.txt exists but is empty.")

    return api_key


def load_skill_prompt() -> str:
    skill_path = BASE_DIR / "skill.md"
    if skill_path.exists():
        text = skill_path.read_text(encoding="utf-8").strip()
        if text:
            return text
    return "You are a helpful, accurate assistant."


# --------------------------------------------------------------------------
# Session-scoped chat store
#
# The original app kept a single global Gemini chat, which meant every
# browser tab (and every visitor, if this were ever deployed) shared one
# conversation and could reset it out from under each other. Each browser
# now gets its own cookie-backed session and its own isolated chat.
# --------------------------------------------------------------------------

class SessionStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._client: Optional["genai.Client"] = None
        self._chats: Dict[str, object] = {}

    def _get_client(self) -> "genai.Client":
        if self._client is None:
            self._client = genai.Client(api_key=load_api_key())
        return self._client

    def get_chat(self, session_id: str):
        with self._lock:
            chat = self._chats.get(session_id)
            if chat is None:
                chat = self._get_client().chats.create(
                    model=MODEL_NAME,
                    config=types.GenerateContentConfig(
                        system_instruction=load_skill_prompt()
                    ),
                )
                self._chats[session_id] = chat
            return chat

    def reset(self, session_id: str) -> None:
        with self._lock:
            self._chats.pop(session_id, None)


store = SessionStore()


class ChatRequest(BaseModel):
    message: str


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------

app = FastAPI(title="Null Delusions")

if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


def get_session_id(request: Request) -> str:
    return request.cookies.get(SESSION_COOKIE) or str(uuid.uuid4())


def set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 30,
    )


@app.get("/")
def home(request: Request):
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=500,
            detail="static/index.html is missing. Reinstall the app files.",
        )
    response = FileResponse(index_file)
    set_session_cookie(response, get_session_id(request))
    return response


@app.get("/api/health")
def health():
    key_configured = True
    try:
        load_api_key()
    except Exception:
        key_configured = False
    return {"status": "ok", "model": MODEL_NAME, "api_key_configured": key_configured}


@app.post("/api/chat")
def send_message(chat_request: ChatRequest, request: Request):
    message = chat_request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    session_id = get_session_id(request)

    def event_stream():
        try:
            chat = store.get_chat(session_id)
            sent_any = False
            for chunk in chat.send_message_stream(message):
                text = getattr(chunk, "text", None)
                if text:
                    sent_any = True
                    yield f"data: {json.dumps({'type': 'chunk', 'text': text})}\n\n"
            if not sent_any:
                yield f"data: {json.dumps({'type': 'chunk', 'text': '(empty response)'})}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as error:  # noqa: BLE001
            error_text = str(error)
            if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                friendly = (
                    "Gemini quota is temporarily exhausted. Please wait a moment, "
                    "or check your Google AI plan and billing details."
                )
            elif isinstance(error, FileNotFoundError):
                friendly = str(error)
            else:
                friendly = error_text
            yield f"data: {json.dumps({'type': 'error', 'message': friendly})}\n\n"

    response = StreamingResponse(event_stream(), media_type="text/event-stream")
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    set_session_cookie(response, session_id)
    return response


@app.post("/api/reset")
def reset_chat(request: Request):
    session_id = get_session_id(request)
    store.reset(session_id)
    response = Response(status_code=204)
    set_session_cookie(response, session_id)
    return response


# --------------------------------------------------------------------------
# Optional terminal mode: `python main.py --cli`
# --------------------------------------------------------------------------

def chat_with_gemini() -> None:
    api_key = load_api_key()
    client = genai.Client(api_key=api_key)
    chat = client.chats.create(
        model=MODEL_NAME,
        config=types.GenerateContentConfig(system_instruction=load_skill_prompt()),
    )

    print("Chat with Gemini — type 'q' to quit.\n")
    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_input.lower() == "q":
            print("Goodbye!")
            break
        if not user_input:
            continue

        response = chat.send_message(user_input)
        print(f"\nGemini: {response.text}\n")


if __name__ == "__main__":
    if "--cli" in sys.argv:
        chat_with_gemini()
    else:
        import uvicorn

        print(f"Starting Null Delusions at http://127.0.0.1:8000  (model: {MODEL_NAME})")
        uvicorn.run(app, host="127.0.0.1", port=8000)
