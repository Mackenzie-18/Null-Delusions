# Null Delusions

A small local web app that puts a strict "don't hallucinate" system prompt in
front of Gemini, with a clean streaming chat UI.

## Setup

1. **Install Python 3.9+** if you don't already have it.
2. **Add your Gemini API key**, either way works:
   - Create a file named `api_key.txt` in this folder containing just the key, or
   - Set an environment variable: `GEMINI_API_KEY=your-key-here`
     (see `.env.example`).
   - Get a key at https://aistudio.google.com/apikey
3. **Start the app:**
   - Windows: double-click `start.bat`
   - macOS/Linux: `./start.sh`
   - Or manually: `pip install -r requirements.txt && python main.py`
4. Open http://127.0.0.1:8000 (the launcher scripts do this for you).

There's also a plain terminal mode if you don't want the browser UI:

```
python main.py --cli
```

## What changed from the original version

The original files had a working idea but a few rough edges. This pass keeps
the same look and feel and fixes/upgrades:

- **Shared global chat → per-browser sessions.** The old server kept one
  `gemini_chat` object for the whole process, so every tab/visitor read and
  reset the *same* conversation. Each browser now gets its own cookie-backed
  session with its own isolated chat history.
- **`skill.md` filename mismatch.** `main.py` looked for `skill.md`, but the
  shipped file was `SKILL (1).md`, so the hallucination-guard prompt was
  silently never loaded — it fell back to a generic "You are a helpful
  assistant." That file is renamed and normalized here.
- **Missing `static/` folder.** `main.py` served `static/index.html`, but no
  `static` folder existed in the upload, so the server would 404 on `/` if
  run as-is. `index.html` now lives at `static/index.html` as expected.
- **No feedback on missing API key.** The server now exposes `/api/health`
  so the UI can show a small connection/status indicator instead of failing
  silently, and also accepts `GEMINI_API_KEY` from the environment (not just
  a file on disk), which is friendlier for anyone deploying this rather than
  double-clicking a `.bat` file.
- **Non-streaming replies → streaming.** Responses now stream token-by-token
  over Server-Sent Events instead of waiting for the full reply, with a
  typing indicator and a stop button.
- **Trimmed `requirements.txt`.** Removed `ollama`, `requests`, and
  `python-dotenv`, which weren't used anywhere in the code.
- **UI redesign.** Same brand and color language, but with markdown/code
  rendering, copy buttons, prompt chips on the welcome screen, an animated
  background, and locally-cached message history so a page refresh doesn't
  wipe your visible conversation.

## Notes

- Conversation state lives in server memory, keyed by a cookie — restarting
  the server clears everyone's active chats (the UI's local history cache
  will still show old messages, but the model itself will have no memory of
  them until you send a new one, which starts a fresh chat behind the
  scenes).
- `skill.md` is the system prompt. Edit it to change how the assistant
  behaves.
- This is meant for local/single-user use. If you ever put it on a real
  server, put it behind HTTPS and add real authentication — right now
  "session" just means "whoever has this browser's cookie."
