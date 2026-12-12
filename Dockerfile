FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    OLLAMA_HOST=127.0.0.1:11434 \
    OLLAMA_BASE_URL=http://127.0.0.1:11434 \
    SQLITE_PATH=/app/data/econexus.db \
    CHROMA_PATH=/app/data/chroma_db \
    UPLOAD_DIR=/app/data/uploads

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    zstd \
    && rm -rf /var/lib/apt/lists/*

# Install Ollama for local 768-dim nomic-embed-text embeddings (CPU, 274 MB)
RUN curl -fsSL https://ollama.com/install.sh | sh

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY data/econexus.db /app/data/econexus.db
COPY data/chroma_db /app/data/chroma_db
RUN mkdir -p /app/data/uploads

COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

EXPOSE 7860

CMD ["/app/start.sh"]
