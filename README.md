# EcoNexus AI

RAG-powered multi-agent environmental intelligence system for data centers, built with React, TypeScript, Tailwind CSS, FastAPI, LangGraph, SQLite, ChromaDB, Firebase Authentication, and local Ollama (`llama3.2:3b` + `nomic-embed-text`).

## Setup (Milestone 0)

### 1. Local AI (Ollama)
Install Ollama for Windows and pull the required models:
```powershell
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

### 2. Firebase Configuration
1. Create a Firebase project and enable **Email/Password** and **Google** sign-in providers.
2. Copy `.env.example` values:
   - Put public `VITE_FIREBASE_*` values in `frontend/.env`.
   - Download a Firebase Admin service account JSON (keep it out of git!) and set `FIREBASE_SERVICE_ACCOUNT_PATH` in `backend/.env`.

### 3. Run Backend
```powershell
cd backend
.\.venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```

### 4. Run Frontend
```powershell
cd frontend
npm run dev
```
