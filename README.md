# Novavo — ER Triage Agent

Novavo is a real-time ER triage assistant built for the **Google Gemini Live Agent Challenge (Devpost)**.
It combines live voice + camera input and returns immediate triage guidance with structured outputs and session persistence.

## Demo
- Demo link: `https://your-demo-link-here`

## Core Features
- Real-time triage over WebSocket using Gemini Live (audio + image streams)
- Structured triage output:
  - Urgency level: `Critical` / `Urgent` / `Standard`
  - Reasoning: 2–3 sentence explanation
  - Suggested immediate actions: bullet list
- Audio response playback support in frontend
- Session persistence to Firestore
- Session history sidebar in dashboard

## Project Structure

```text
novavo/
  backend/
    main.py
    gemini_agent.py
    firestore_client.py
    requirements.txt
    Dockerfile
    .env.example
  frontend/
    index.html
    package.json
    vite.config.js
    .env.example
    src/
      main.jsx
      App.jsx
      styles.css
      components/
        TriagePanel.jsx
        CameraFeed.jsx
        MicButton.jsx
  architecture.png
  .gitignore
  README.md
```

## Security First (Important)
- API keys are loaded from environment variables only.
- `.env` files are ignored by Git via `.gitignore`.
- **Do not commit credentials** in source code or repo files.
- Since an API key was shared in chat, rotate/revoke it immediately in Google Cloud and generate a fresh key.

## Environment Variables

### Backend (`backend/.env`)
Use `backend/.env.example` as template.

- `HOST` (default `0.0.0.0`)
- `PORT` (default `8080`)
- `ENV`
- `LOG_LEVEL`
- `GEMINI_API_KEY` (**required**)
- `GEMINI_MODEL` (default `gemini-3-flash-preview`)
- `GOOGLE_CLOUD_PROJECT` (**required**)
- `GOOGLE_APPLICATION_CREDENTIALS` (**required locally for Firestore auth**)
- `FIRESTORE_COLLECTION` (default `triage_sessions`)
- `CORS_ORIGINS` (default `http://localhost:5173`)

### Frontend (`frontend/.env`)
Use `frontend/.env.example` as template.

- `VITE_BACKEND_HTTP_URL` (default `http://localhost:8080`)
- `VITE_BACKEND_WS_URL` (default `ws://localhost:8080/ws/triage`)

## Local Setup

### 1) Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# fill in .env values
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

Health check:

```bash
curl http://localhost:8080/health
```

### 2) Frontend

```bash
cd frontend
npm install
cp .env.example .env
# update backend URLs if needed
npm run dev
```

Open: `http://localhost:5173`

## WebSocket Contract (`/ws/triage`)

### Client -> Server
- `audio.chunk`
  - `audio_base64`
  - `mime_type`
- `image.frame`
  - `image_base64`
  - `mime_type`
- `note.text`
  - `text`
- `triage.request`
- `session.end`

### Server -> Client
- `session.started`
- `session.ready`
- `triage.partial_text`
- `triage.result`
- `audio.output`
- `turn.complete`
- `session.error`
- `session.closed`

## Deploy Backend to Google Cloud Run

From repo root:

```bash
gcloud auth login
gcloud config set project YOUR_GCP_PROJECT_ID

gcloud builds submit --tag gcr.io/YOUR_GCP_PROJECT_ID/novavo-backend ./backend

gcloud run deploy novavo-backend \
  --image gcr.io/YOUR_GCP_PROJECT_ID/novavo-backend \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GEMINI_API_KEY=YOUR_GEMINI_API_KEY,GEMINI_MODEL=gemini-3-flash-preview,GOOGLE_CLOUD_PROJECT=YOUR_GCP_PROJECT_ID,FIRESTORE_COLLECTION=triage_sessions,CORS_ORIGINS=https://YOUR_FRONTEND_DOMAIN
```

For production, prefer Secret Manager over plain env var injection:

```bash
gcloud secrets create GEMINI_API_KEY --replication-policy="automatic"
printf "YOUR_GEMINI_API_KEY" | gcloud secrets versions add GEMINI_API_KEY --data-file=-

gcloud run deploy novavo-backend \
  --image gcr.io/YOUR_GCP_PROJECT_ID/novavo-backend \
  --region us-central1 \
  --allow-unauthenticated \
  --update-secrets GEMINI_API_KEY=GEMINI_API_KEY:latest \
  --set-env-vars GEMINI_MODEL=gemini-3-flash-preview,GOOGLE_CLOUD_PROJECT=YOUR_GCP_PROJECT_ID,FIRESTORE_COLLECTION=triage_sessions,CORS_ORIGINS=https://YOUR_FRONTEND_DOMAIN
```

## Deploy Frontend to Firebase Hosting

```bash
cd frontend
npm run build
npm install -g firebase-tools
firebase login
firebase init hosting
# public directory: dist
# single-page app rewrite: yes
firebase deploy
```

After deployment, update backend `CORS_ORIGINS` with Firebase Hosting URL.

## Architecture Overview
- Frontend captures microphone chunks and camera frames and streams to backend WebSocket.
- FastAPI backend relays live multimodal chunks to Gemini Live.
- Gemini responses are normalized into structured triage events and audio output.
- Final triage summary is persisted to Firestore with timestamp and rationale.
- Frontend reads `/sessions` for historical triage records.

`architecture.png` is included as a placeholder to replace with your final architecture diagram before submission.

## Judge Review Notes
- Secrets are environment-only and gitignored.
- Backend and frontend are deployment-ready with clear Cloud Run/Firebase paths.
- UI is tablet-responsive and optimized for emergency intake workflows.
