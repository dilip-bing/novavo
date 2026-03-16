# Novavo — ER Triage Agent

Novavo is a real-time multimodal ER triage assistant built for the **Gemini Live Agent Challenge**. It streams microphone + camera context to a FastAPI backend, uses Gemini Live for agentic reasoning, and returns structured triage guidance with persisted session history.

---

## 1) Submission Metadata (Fill Before Submitting)

- **Selected Category:** `Live Agent`
- **Public Code Repository URL:** `<<PASTE PUBLIC GITHUB/REPO URL>>`
- **Live App URL (if available):** `<<PASTE DEPLOYED FRONTEND URL>>`
- **Backend Cloud Run URL:** `<<PASTE CLOUD RUN SERVICE URL>>`
- **Demo Video (YouTube/Vimeo, public):** `<<PASTE VIDEO URL>>`
- **Google Cloud Deployment Proof (short recording):** `<<PASTE PROOF URL>>`
- **Architecture Diagram:** `architecture.png` (included in repo)

---

## 2) Project Summary (Submission Description)

### Problem
Emergency triage is time-sensitive and information can arrive from multiple channels at once (voice, visual cues, and written notes). Intake teams need fast, consistent, and explainable triage support.

### Solution
Novavo provides a live multimodal triage workflow:
- Streams audio chunks and image frames in real time over WebSocket.
- Uses Gemini Live as an agentic reasoning layer for context-aware triage.
- Produces structured outputs:
  - `urgency_level`: `Critical` / `Urgent` / `Standard`
  - `reasoning`: concise explanation
  - `suggested_immediate_actions`: actionable bullets
  - `input_summary`: summary of intake context
- Persists triage sessions to Firestore for history and auditability.

### Key Features
- Real-time multimodal ingestion (microphone + camera)
- Agentic triage decisions using Gemini Live
- Structured, machine-readable triage response format
- Audio response support
- Session history endpoint backed by Firestore

---

## 3) Technologies Used

### Frontend
- React + Vite
- Browser media capture APIs
- WebSocket client for live triage streaming

### Backend
- Python + FastAPI + Uvicorn
- Gemini Live WebSocket integration
- Pydantic for response schema validation
- Firestore (Google Cloud) for session storage

### Google Cloud / Google AI
- Gemini Live API (multimodal, real-time model interaction)
- Google Cloud Run (backend deployment)
- Cloud Firestore (persistent triage session data)

---

## 4) Data Sources

- **Primary data source:** user-provided live session input (audio, camera frames, intake notes)
- **Persistence layer:** Firestore collection for session records
- **No external third-party dataset is required** for core functionality

---

## 5) Findings & Learnings

- Real-time multimodal quality depends heavily on chunk/frame cadence and turn-completion timing.
- Constraining model output to strict JSON significantly improves downstream reliability.
- Separating `triage.partial_text` and `triage.result` events makes UI updates smoother.
- Firestore integration improves reproducibility for judge validation and historical inspection.

---

## 6) Proof of Google Cloud Deployment

This project includes Google Cloud service usage in code:
- Gemini Live integration: `backend/gemini_agent.py`
- Firestore usage: `backend/firestore_client.py`
- Cloud-run deployable backend: `backend/Dockerfile` and deployment steps below

For submission, add one of the following:
1. **Short screen recording** (recommended) showing Cloud Run service, logs, and successful `/health` call.
2. **Direct code links in your public repo** proving Google Cloud service usage.

> Add your proof URL in Section 1.

---

## 7) Architecture Diagram

The architecture diagram is included at:
- `architecture.png`

Expected flow:
1. Frontend captures mic + camera + note text.
2. WebSocket sends media and notes to FastAPI backend.
3. Backend bridges events to Gemini Live.
4. Backend normalizes model responses into structured triage events.
5. Backend stores final session summary in Firestore.
6. Frontend fetches history from `/sessions`.

---

## 8) Demo Video Requirements Checklist (Must Pass)

- [ ] Video shows **actual software in action** (no mockups only)
- [ ] Demonstrates multimodal/agentic features in real time
- [ ] Includes pitch: problem + solution value
- [ ] Duration is **4 minutes or less**
- [ ] Uploaded to **public YouTube or Vimeo**
- [ ] Video is in English or includes English subtitles
- [ ] Content is non-offensive, lawful, and does not violate third-party rights
- [ ] No third-party sponsorship/advertising elements that violate contest spirit

---

## 9) Spin-up Instructions (Reproducibility)

### Prerequisites
- Python 3.11+
- Node.js 18+
- Google Cloud SDK (`gcloud`)
- A Google Cloud project with Firestore enabled

### A) Backend (Local)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill required values in `backend/.env`:
- `GEMINI_API_KEY`
- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_APPLICATION_CREDENTIALS` (local auth path)

Run backend:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8080
curl http://localhost:8080/health
```

### B) Frontend (Local)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open: `http://localhost:5173`

---

## 10) Deploy Backend to Google Cloud Run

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

Recommended for production (Secret Manager):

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

---

## 11) Deploy Frontend (Firebase Hosting)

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

After deployment, update backend `CORS_ORIGINS` to your frontend domain and redeploy Cloud Run.

---

## 12) Optional Bonus Contributions

### A) Public content post (blog/video/podcast)
- [ ] Publish a public post about how this project uses Google AI + Google Cloud
- [ ] Include statement: created for this hackathon submission
- [ ] Add hashtag: `#GeminiLiveAgentChallenge`
- [ ] Add URL(s) here: `<<PASTE URL(S)>>`

### B) Automated cloud deployment
- [ ] Add deployment automation script or IaC to this repo
- [x] Reference file(s): `scripts/deploy_cloud_run.sh`

Run automation script:

```bash
PROJECT_ID=novavo \
GEMINI_API_KEY=YOUR_GEMINI_API_KEY \
FRONTEND_DOMAIN=https://YOUR_FRONTEND_DOMAIN \
./scripts/deploy_cloud_run.sh
```

### C) GDG membership
- [ ] Add your public GDG profile URL: `<<PASTE URL>>`

---

## 13) Final Pre-Submission Checklist

- [ ] Chosen category is selected on contest form
- [ ] Public repo is accessible without login
- [ ] README includes all required links and metadata
- [ ] Demo video is public and within 4 minutes
- [ ] GCP deployment proof link is included
- [ ] Architecture diagram is present and accurate
- [ ] Spin-up instructions run successfully from clean environment
- [ ] No secrets committed in repository
- [ ] Submission form fields match README links exactly

