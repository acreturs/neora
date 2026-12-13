#!/usr/bin/env bash
# Startet die Neora-Demo vollständig lokal: Sprachmodell (Ollama), Backend (Python) und Website (Next.js).
# Voraussetzungen: Python 3.10+, Node 20+, ffmpeg, Ollama (https://ollama.com). Details: README.md
set -euo pipefail
cd "$(dirname "$0")"
MODEL="${LLM_MODEL:-gemma4:e4b}"
export LLM_MODEL="$MODEL" LLM_BASE_URL="${LLM_BASE_URL:-http://127.0.0.1:11434/v1}"

for p in python3 node npm ffmpeg; do command -v "$p" >/dev/null || { echo "Fehlt: $p (siehe README)"; exit 1; }; done

if [[ "$LLM_BASE_URL" == *":11434"* ]]; then
  command -v ollama >/dev/null || { echo "Fehlt: ollama (https://ollama.com) – oder LLM_BASE_URL auf einen anderen lokalen Server setzen"; exit 1; }
  curl -s -o /dev/null http://127.0.0.1:11434/api/tags || { echo "Starte Ollama …"; (ollama serve >/tmp/neora-ollama.log 2>&1 &); sleep 3; }
  ollama list | grep -q "^${MODEL}" || { echo "Lade Modell $MODEL (einmalig, mehrere GB) …"; ollama pull "$MODEL"; }
fi

if [[ ! -d backend/.venv ]]; then
  echo "Richte Python-Umgebung ein …"
  python3 -m venv backend/.venv
  backend/.venv/bin/pip install -q --upgrade pip
  backend/.venv/bin/pip install -q -r backend/requirements.txt
fi
[[ -d demo/node_modules ]] || { echo "Installiere Website …"; (cd demo && npm install --no-audit --no-fund); }

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
(cd backend && .venv/bin/uvicorn server:app --port 8000) &
(cd demo && npm run dev) &
echo
echo "Demo:    http://localhost:3000"
echo "Backend: http://localhost:8000/health"
echo "Beenden mit Strg+C"
wait
