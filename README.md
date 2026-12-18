# NEXUS AI – AI-Powered Resume Analysis & Job Matching System

An industry-grade recruitment intelligence platform built with **Python FastAPI**, **SQLite**, **scikit-learn**, and **React**.

## Project Structure

- `backend/` — FastAPI REST API, SQLite database models, resume text extractors, NLP parser, skill taxonomy, and TF-IDF job matching engine.
- `frontend/` — React.js (Vite) dashboard for uploading resumes, inspecting parsed candidate profiles, and ranking candidates against job descriptions (to be added in Steps 5–6).

## Backend Setup (Step 1)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Once running, open:
- Interactive API Docs: http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/api/v1/health
