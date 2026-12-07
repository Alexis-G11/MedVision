# MedVision AI

A medical imaging research platform: a React frontend, a FastAPI backend, and
Supabase for authentication, data and private image storage.

| Module | Status |
|---|---|
| Malaria detection (thin-smear cell microscopy) | **Live** — accepts analyses once its model is deployed |
| Bone fracture detection (X-ray) | In development |
| Brain tumor classification (MRI) | In development |

Outputs are research results for qualified review. No module is clinically validated.

## Repository layout

```
frontend/              React 18 + TypeScript + Vite + Tailwind
backend/               FastAPI service
  app/routers/         HTTP endpoints (analyses, dashboard, assistant, profile, …)
  app/ml/              model card contract, preprocessing, predictors, Grad-CAM
  app/ml/architectures/  network classes you write during model development
  model_store/         deployed model cards + weights (weights are git-ignored)
  tests/               pytest suite
ml/                    training pipeline for the models (see ml/README.md)
supabase/migrations/   database schema, RLS policies, storage bucket
docs/                  setup guide, architecture, research handover
```

## Quick start

See **[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)** for the full walkthrough (Supabase,
email, keys, deployment). Short version:

```bash
# backend
cd backend && python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env   # fill in
pytest && uvicorn app.main:app --reload --port 8000

# frontend
cd frontend && npm ci && cp .env.example .env.local           # fill in
npm run dev
```

## Features

- Email/password accounts with confirmation and password reset (Supabase Auth)
- Malaria workspace: single-image and batch analysis, zoomable viewer, Grad-CAM overlay with compare slider
- Results with class probabilities, decision threshold, reviewer agree/disagree/uncertain and comments
- History with search, filters and pagination; CSV export; PDF reports
- Dashboard with activity, label distribution and review backlog
- Model performance page rendered from the deployed model card (test metrics, confusion matrix, training curves, preprocessing, dataset, limitations)
- AI assistant (Claude) with streaming replies, saved conversations, and optional context from a linked analysis
- Notifications, command palette (Ctrl/⌘ K), light and dark themes, audit log

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the pieces fit together.
