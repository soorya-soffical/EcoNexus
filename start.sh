#!/usr/bin/env bash
set -euo pipefail

# Start Ollama in the background for 768-dim nomic-embed-text embeddings
ollama serve >/tmp/ollama.log 2>&1 &

echo "Waiting for Ollama embedding server..."
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Pull nomic-embed-text if not already cached
if ! ollama list | grep -q "nomic-embed-text"; then
  echo "Pulling nomic-embed-text (768-dim)..."
  ollama pull nomic-embed-text
fi

cd /app/backend
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}" --proxy-headers
