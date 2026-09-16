#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if curl -s -o /dev/null -m 1 "http://127.0.0.1:8000/api/health"; then
    echo "Null Delusions is already running. Opening it in your browser..."
    open "http://127.0.0.1:8000" 2>/dev/null || xdg-open "http://127.0.0.1:8000" 2>/dev/null || true
    exit 0
fi

if [ -z "$GEMINI_API_KEY" ] && [ ! -f "api_key.txt" ]; then
    echo ""
    echo "No API key found."
    echo "Either export GEMINI_API_KEY, or create an api_key.txt file in this"
    echo "folder containing your Gemini API key."
    echo ""
    exit 1
fi

echo "Installing or checking dependencies..."
python3 -m pip install -r requirements.txt

echo ""
echo "Starting Null Delusions at http://127.0.0.1:8000"
(sleep 1 && (open "http://127.0.0.1:8000" 2>/dev/null || xdg-open "http://127.0.0.1:8000" 2>/dev/null || true)) &
python3 main.py
