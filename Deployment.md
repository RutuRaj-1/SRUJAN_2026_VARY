# JANSETU AI — Deployment Guide & Vercel Feasibility Analysis

---

## 1. Can JANSETU AI Be Easily Deployed on Vercel?

### Short Verdict: **Yes — with a Split Architecture (10–15 minutes, zero code changes)**

| Deployment Option | Ease | Verdict | Why |
| :--- | :---: | :--- | :--- |
| **Option A (Recommended): Vercel (Frontend PWA) + Cloud Run / Render / Railway (FastAPI Container) + Cloud Firestore** | **Easy (Ready Today)** | **Production-Recommended** | `vercel.json` and `backend/Dockerfile` are already configured and tested. Keeps Vite PWA edge caching & security headers on Vercel while giving FastAPI + `firebase-admin` + Sarvam/Gemini long timeouts, warm gRPC Firestore connections, and full `5 MB` upload support. |
| **Option B: All-on-Vercel (Frontend + Python Serverless Function)** | Moderate (Needs Adapter) | **Not Recommended for Prod** | Requires adding an `api/index.py` adapter, writing service-account JSON to `/tmp` on cold start, keeping Python dependencies (`firebase-admin` + `grpcio`) under Vercel's `250 MB` unzipped bundle limit, staying within `4.5 MB` request body limits (vs `5 MB` `MAX_DOCUMENT_UPLOAD_BYTES`), and risking `10s` Hobby serverless timeouts during Sarvam STT/TTS or Gemini inference. |

---

## 2. Codebase Readiness Audit

All core deployment artifacts are already present in the repository:

1. **Vercel Frontend Config ([vercel.json](vercel.json)):**
   - `framework`: `"vite"`
   - `buildCommand`: `"cd frontend && npm ci && npm run build"`
   - `outputDirectory`: `"frontend/dist"`
   - SPA fallback rewrite (`/(.*) -> /index.html`)
   - Security & PWA headers: `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: microphone=(self), camera=(), geolocation=()`, `no-cache, no-store, must-revalidate` on `/sw.js`, `/registerSW.js`, and `/index.html`, and 1-year `immutable` caching on `/assets/*`.
2. **Backend Container ([backend/Dockerfile](backend/Dockerfile)):**
   - Non-root `python:3.12-slim` image (`appuser`), installs `backend/requirements.txt`, copies `backend/app`, `data/`, and `scripts/`, exposes port `8000` with `uvicorn --proxy-headers`, and includes a built-in `/api/v1/health` `HEALTHCHECK`.
3. **Production Environment Templates:**
   - Frontend public vars: [frontend/.env.production.example](frontend/.env.production.example) (`VITE_API_BASE_URL`, `VITE_PUBLIC_APP_URL`, `VITE_DEFAULT_LOCALE`)
   - Backend server secrets: [.env.production.example](.env.production.example) (`APP_ENV=production`, `DEMO_MODE=false`, strict `https://` `FRONTEND_ORIGINS`, `FIREBASE_PROJECT_ID`, `SARVAM_API_KEY`, `GEMINI_API_KEY`)
4. **Database Rules & Indexes ([firebase.json](firebase.json), [firestore.rules](firestore.rules), [firestore.indexes.json](firestore.indexes.json)):**
   - Deny-by-default client access (`allow read, write: if false;`) and `15` compound indexes.

---

## 3. Recommended Deployment Guide (Vercel Frontend + Container Backend)

### Step 1 — Deploy Firestore Rules & Indexes (`jansetu-ai-6bbcb`)

Ensure Cloud Firestore rules and compound indexes are active before pointing production traffic to `jansetu-ai-6bbcb`:

```powershell
firebase login --reauth
firebase deploy --only firestore:rules,firestore:indexes --project jansetu-ai-6bbcb
```

> **Note on Firestore Quota:** Firebase's free Spark tier enforces `50,000` document reads/day. For multi-user public demos or pilot launches, upgrade `jansetu-ai-6bbcb` to the **Blaze** plan with billing alerts configured.

---

### Step 2 — Deploy the FastAPI Backend Container (`backend/Dockerfile`)

Deploy `backend/Dockerfile` to **Google Cloud Run** (recommended so Cloud Run attaches **Application Default Credentials (ADC)** without needing a static JSON key file) or **Render / Railway**:

#### Example: Google Cloud Run

```powershell
# Build & push container from repository root
gcloud builds submit --tag gcr.io/jansetu-ai-6bbcb/jansetu-api -f backend/Dockerfile .

# Deploy (allow unauthenticated HTTPS traffic; FastAPI enforces guest Bearer tokens internally)
gcloud run deploy jansetu-api `
  --image gcr.io/jansetu-ai-6bbcb/jansetu-api `
  --platform managed `
  --region asia-south1 `
  --allow-unauthenticated `
  --port 8000 `
  --timeout 120 `
  --set-env-vars "APP_ENV=production,DEMO_MODE=false,DEFAULT_LOCALE=mr-IN,VOICE_ENABLED=true,OCR_ENABLED=false,FIREBASE_PROJECT_ID=jansetu-ai-6bbcb,LLM_PROVIDER=sarvam,FRONTEND_ORIGINS=https://your-app.vercel.app" `
  --set-secrets "SARVAM_API_KEY=SARVAM_API_KEY:latest,GEMINI_API_KEY=GEMINI_API_KEY:latest"
```

> **Important:**
> - Never set `FIRESTORE_EMULATOR_HOST` in production.
> - When `APP_ENV=production`, `Settings` enforces HTTPS-only `FRONTEND_ORIGINS` (no `*` wildcard) and disables `/docs` Swagger UI automatically.
> - If deploying on **Render** or **Railway** instead of Cloud Run, mount your Firebase service-account JSON as a secret file (e.g. `/etc/secrets/firebase-adminsdk.json`) and set `GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/firebase-adminsdk.json`.

---

### Step 3 — Deploy the Frontend PWA to Vercel

1. **Import the GitHub repository** in the [Vercel Dashboard](https://vercel.com/new) (or install the Vercel CLI: `npm i -g vercel`).
   - Keep **Root Directory** as `.` (repository root) so Vercel automatically reads [vercel.json](vercel.json).
2. **Add Frontend Environment Variables** in Vercel Project Settings → Environment Variables (**Production**):
   - `VITE_API_BASE_URL` = `https://<your-backend-domain>` (from Step 2, e.g. `https://jansetu-api-xxxx-el.a.run.app`, no trailing slash)
   - `VITE_PUBLIC_APP_URL` = `https://<your-vercel-domain>` (e.g. `https://jansetu-ai.vercel.app`)
   - `VITE_DEFAULT_LOCALE` = `mr-IN`
   > **Security Rule:** Never put `SARVAM_API_KEY`, `GEMINI_API_KEY`, or Firebase Admin private keys in Vercel frontend environment variables.
3. **Deploy:**
   - Push to `main` (auto-deploy) or run from the repo root:
     ```powershell
     npx vercel --prod
     ```
4. **Update Backend CORS Allowlist:**
   - Once Vercel assigns your exact production URL (and any custom domain), ensure `FRONTEND_ORIGINS` on your backend matches it exactly (e.g. `https://jansetu-ai.vercel.app`), then verify in browser DevTools that preflight `OPTIONS` requests succeed with `200`.

*(Optional Same-Origin `/api` Proxy on Vercel:)* If you prefer `/api/*` requests to stay same-origin on `https://jansetu-ai.vercel.app`, add a rewrite rule **above** the SPA fallback in `vercel.json`:
```json
{ "source": "/api/:path*", "destination": "https://<your-backend-domain>/api/:path*" }
```
and set `VITE_API_BASE_URL=` (empty string). Note that Vercel's proxy still enforces Vercel's `4.5 MB` payload ceiling and gateway timeout.

---

### Step 4 — Post-Deployment Verification & QR Update

1. **Health Probe:**
   ```powershell
   Invoke-RestMethod "https://<your-backend-domain>/api/v1/health?probe=true"
   ```
   Confirm `"status": "ok"`, `"firestore_connected": true`, `"firestore_auth_mode": "adc"` (or `"service_account"`), `"sarvam_configured": true`, and `"gemini_configured": true`.
2. **PWA & Security Headers Check:**
   - Visit `https://<your-vercel-domain>` in Chrome/Edge on Android and Safari on iOS.
   - Verify `/sw.js` returns `Cache-Control: no-cache, no-store, must-revalidate`.
   - Test microphone permission (`Dictate` / `Voice Talk`), session creation, `/eligibility`, and **Install App / Add to Home Screen**.
3. **Regenerate Official QR Code:**
   ```powershell
   node scripts/generate_pwa_qr.mjs https://<your-vercel-domain>
   ```

---

## 4. Why Not Pure Serverless Vercel for the Backend? (Technical Caveats)

If you ever consider running FastAPI inside Vercel Python Serverless Functions (`api/index.py`), keep these concrete codebase constraints in mind:

1. **Bundle Size (`250 MB` Unzipped Limit):** `firebase-admin>=6.6.0` pulls `google-cloud-firestore`, `google-api-core`, and `grpcio`, which are heavy for AWS Lambda/Vercel Python layers.
2. **Timeout Budget (`10s` Hobby / `60s` Pro):** Combined `STT -> LLM -> Firestore retrieval -> TTS` turns can exceed `10s` on cold starts or slower mobile uploads.
3. **Payload Limit (`4.5 MB`):** Vercel Serverless rejects request bodies `> 4.5 MB`, which sits below JANSETU AI's `MAX_DOCUMENT_UPLOAD_BYTES=5242880` (`5 MB`) default.
4. **Stateless Rate Limiter:** JANSETU AI's in-memory rate limiter resets across ephemeral Lambda containers, whereas a container host (Cloud Run min-instances / Render / Railway) preserves consistent per-instance rate-limit windows.

**Conclusion:** Deploying the **Frontend PWA on Vercel** (with [vercel.json](vercel.json) already ready) and the **FastAPI Backend on Cloud Run / Render** (with [backend/Dockerfile](backend/Dockerfile) already ready) is the fastest, cleanest, and most reliable path to production.
