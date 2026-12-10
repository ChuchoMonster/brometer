#!/bin/zsh
# Start Brometer on this Mac (site + the laptop-only archive search) and open it in the browser.
cd "$(dirname "$0")"
(sleep 6 && open "http://127.0.0.1:${BROMETER_PORT:-8790}") &
exec /Users/johnfreund/Projects/Creative/alan-watts-corpus/qa_prototype/.venv/bin/python -I server.py
