# Career Advisor — GCP‑Native MVP (with Local Fallback)

This repo contains a **Google Cloud‑compliant** MVP that uses:
- **Vertex AI (Text Embeddings)** for role vectors (GCP mode)
- **Gemini API** for explanations (GCP mode)
- **BigQuery** (optional later) — currently CSVs are loaded; swap to BQ easily
- **Cloud Run** deployment for the backend
- **Streamlit** frontend calling the backend API

It also supports a **local free fallback** (no billing) using:
- SentenceTransformers `all-MiniLM-L6-v2` for embeddings
- Templated explainer (no LLM calls)

## Structure
```
backend/        # FastAPI app (Cloud Run)
  app/
    main.py
    services.py
    storage.py
    vectorizers.py
    vertex_gemini.py
  requirements.txt
frontend/       # Streamlit client
  app.py
  requirements.txt
data/           # CSV datasets (roles, skills, role_skill, courses, course_skill)
Dockerfile      # Builds backend container
```

## Run Locally (Free)
```bash
# Backend
pip install -r backend/requirements.txt
export MODE=local
python -m uvicorn backend.app.main:app --reload --port 8080

# Frontend
pip install -r frontend/requirements.txt
export API_URL=http://localhost:8080
streamlit run frontend/app.py
```

## GCP Mode (Hackathon‑ready)
1) **Set env vars**
```bash
export MODE=gcp
export GCP_PROJECT=<your-project-id>
export GCP_LOCATION=us-central1
export GEMINI_API_KEY=AIzaSyAZblFFV6GHddNh6Y5idWYx3VzEBE-IZsc # from aistudio.google.com
```
2) **Backend local test with ADC** (optional)
Make sure Application Default Credentials are configured:
```bash
gcloud auth application-default login
pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --port 8080
```

3) **Build & Deploy to Cloud Run**
```bash
gcloud builds submit --tag gcr.io/$GCP_PROJECT/career-api:latest
gcloud run deploy career-api --image gcr.io/$GCP_PROJECT/career-api:latest --region $GCP_LOCATION --allow-unauthenticated   --set-env-vars MODE=gcp,GCP_PROJECT=$GCP_PROJECT,GCP_LOCATION=$GCP_LOCATION,GEMINI_API_KEY=$GEMINI_API_KEY
```

4) **Frontend (local)**
```bash
pip install -r frontend/requirements.txt
export API_URL=$(gcloud run services describe career-api --region $GCP_LOCATION --format='value(status.url)')
streamlit run frontend/app.py
```

## Notes
- To switch data source to **BigQuery**, update `DataStore` in `storage.py` to query BQ instead of CSVs.
- To switch embeddings fully to **Vertex Matching Engine**, cache role vectors in ME and query via ANN (follow-up task).
- The **Gemini** usage is minimal (just the roadmap endpoint) to stay within free tier.

## GitHub Action (Cloud Run Deploy)
A minimal workflow is included at `.github/workflows/deploy-cloudrun.yml`.
Set repo secrets:
- `GCP_SA_KEY` (JSON of a deploy Service Account with Cloud Run Admin, Artifact Registry Writer)
- `GCP_PROJECT`
- `GCP_REGION`
- `SERVICE_NAME` (default `career-api`)

Trigger on push to `main`.
