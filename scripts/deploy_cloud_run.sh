#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-}"
SERVICE_NAME="${SERVICE_NAME:-novavo-backend}"
REGION="${REGION:-us-central1}"
IMAGE_REPO="${IMAGE_REPO:-gcr.io/${PROJECT_ID}/${SERVICE_NAME}}"
BACKEND_DIR="${BACKEND_DIR:-./backend}"
FRONTEND_DOMAIN="${FRONTEND_DOMAIN:-http://localhost:5173}"
GEMINI_MODEL="${GEMINI_MODEL:-gemini-3-flash-preview}"
FIRESTORE_COLLECTION="${FIRESTORE_COLLECTION:-triage_sessions}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "ERROR: PROJECT_ID is required."
  echo "Usage: PROJECT_ID=your-project-id GEMINI_API_KEY=your-key FRONTEND_DOMAIN=https://your-frontend.web.app ./scripts/deploy_cloud_run.sh"
  exit 1
fi

if [[ -z "${GEMINI_API_KEY:-}" ]]; then
  echo "ERROR: GEMINI_API_KEY is required."
  exit 1
fi

echo "==> Using project: ${PROJECT_ID}"
gcloud config set project "${PROJECT_ID}" >/dev/null

echo "==> Enabling required services"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

echo "==> Building image: ${IMAGE_REPO}"
gcloud builds submit --tag "${IMAGE_REPO}" "${BACKEND_DIR}"

echo "==> Deploying service: ${SERVICE_NAME}"
gcloud run deploy "${SERVICE_NAME}" \
  --image "${IMAGE_REPO}" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_API_KEY=${GEMINI_API_KEY},GEMINI_MODEL=${GEMINI_MODEL},GOOGLE_CLOUD_PROJECT=${PROJECT_ID},FIRESTORE_COLLECTION=${FIRESTORE_COLLECTION},CORS_ORIGINS=${FRONTEND_DOMAIN}"

SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --region "${REGION}" --format='value(status.url)')"

echo "==> Cloud Run URL: ${SERVICE_URL}"
echo "==> Health check: ${SERVICE_URL}/health"
