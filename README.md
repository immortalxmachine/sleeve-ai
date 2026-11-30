# SLEEVE AI

> Built in collaboration with a student from **NIFT (National Institute of Fashion Technology)**.

Garment sleeve classification web app. Upload a garment photo, and a secure FastAPI backend classifies it as
**cap**, **dolman** or **kimono**, with a probability for every class. Every prediction is stored in a browsable history.

```
Browser (React + Vite :5173)
   │  /api/*  (Vite proxy — no secrets in the browser)
   ▼
FastAPI backend (:5000) ── validates & normalises image ── SQLite history + stored images
   │  INFERENCE_PROVIDER (backend/.env)
   ├─ local    → ONNX classifier (DINOv2-base + logistic head) via onnxruntime   ← default since 2026-11-29
   └─ roboflow → Roboflow hosted inference  classify.roboflow.com/ai-driven-sleeve-identification/3
```

## Inference providers

| Provider | Model | Held-out accuracy (your 13 images) | Mean confidence |
|---|---|---|---|
| `local` (**active**) | DINOv2-base features + class-balanced logistic regression, trained on your Roboflow dataset plus 466 licensed Fashionpedia crops ([training/README.md](training/README.md)) | **13/13** | ~86–96% |
| `roboflow` | Roboflow-hosted v3 (ViT-S/16 DINOv3, trained on 34 images) | 11/13 | ~37% |

Switch by setting `INFERENCE_PROVIDER=local` or `roboflow` in `backend/.env` and restarting the backend. Both return the
same response format, so the frontend needs no changes. The local model file (`backend/models/sleeve_classifier.onnx`,
347 MB) is gitignored. Rebuild it with `training/train.py`, or use `roboflow`.

## Two separate Roboflow integrations

| | Purpose | Auth | Needed for the website? |
|---|---|---|---|
| **Roboflow MCP connector** (`https://mcp.roboflow.com/mcp`) | Lets the coding agent inspect your workspace while developing | OAuth in the agent's client | **No** |
| **Inference integration** (this app's backend) | Sends images to the trained model | Private API key in `backend/.env` | **Yes** |

The website keeps working when no agent session is running.

## Verified Roboflow configuration

See [docs/ROBOFLOW_CONFIG.md](docs/ROBOFLOW_CONFIG.md). In summary: workspace `<roboflow-workspace>` (set in `backend/.env`), project
`ai-driven-sleeve-identification`, **single-label classification**, classes `cap / dolman / kimono`, model version **3**
(ViT-S/16 DINOv3, hosted). It is a classification model, so the UI shows labels and probabilities, **not bounding boxes**.

## Setup

Requirements: Python 3.11+ (tested with 3.13), Node 20+ (tested with 23).

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env    # then fill in the values (see below)

# Frontend
cd ..\frontend
npm install
```

### Environment variables (`backend/.env`)

| Variable | Value for this project |
|---|---|
| `ROBOFLOW_API_KEY` | Your **private** key (Roboflow → Settings → API Keys). Never commit it. |
| `ROBOFLOW_WORKSPACE` | the Roboflow workspace slug that owns the project |
| `ROBOFLOW_PROJECT` | `ai-driven-sleeve-identification` |
| `ROBOFLOW_MODEL_VERSION` | `3` |
| `ROBOFLOW_API_URL` | `https://classify.roboflow.com` |

Optional: `INFERENCE_PROVIDER` (`local` or `roboflow`, default `roboflow`), `LOCAL_MODEL_THREADS` (default 6; ONNX Runtime ran ~5× slower with its default of one thread per logical core on this hybrid laptop CPU), `MAX_UPLOAD_MB` (default 10) and `LOW_CONFIDENCE_THRESHOLD` (default 0.5).

If a value is missing, the backend still starts. `/api/health` lists what is missing, the Settings page shows it,
and `/api/predict` returns a `configuration_error`.

## Run

Use two terminals:

```powershell
# Terminal 1 — backend on http://127.0.0.1:5000
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 5000
```

```powershell
# Terminal 2 — frontend on http://localhost:5173
cd frontend
npm run dev
```

Open http://localhost:5173. Health check: http://127.0.0.1:5000/api/health. Interactive API docs: http://127.0.0.1:5000/docs.

## Test

```powershell
cd backend
.venv\Scripts\python -m pytest -q -s tests
```

- `tests/test_api.py` contains 13 unit and API tests. Roboflow is mocked only inside these tests, never in the app.
- `tests/test_local_provider.py` contains 3 tests that run the local-provider path with a tiny real ONNX model.
- `tests/test_live_roboflow.py` calls the **active real model** (local or Roboflow) with the held-out test and validation images. It is skipped when
  credentials or the dataset export are missing. See [docs/TESTING.md](docs/TESTING.md).

Frontend: `npm run typecheck` and `npm run build`.

## Project structure

```
SLEEVE-AI/
├── backend/
│   ├── app/
│   │   ├── api/routes.py         HTTP endpoints
│   │   ├── core/                 config (.env), SQLite, typed errors
│   │   ├── schemas/models.py     Pydantic response contract
│   │   ├── services/roboflow.py  the ONLY module that talks to Roboflow
│   │   ├── services/images.py    validation, normalisation, safe storage
│   │   ├── services/history.py   prediction history repository
│   │   └── main.py               app factory, CORS, error handlers
│   ├── models/                   sleeve_classifier.onnx + .json metadata (onnx gitignored)
│   ├── scripts/evaluate_model.py evaluate a Roboflow version on labelled folders
│   ├── tests/
│   ├── data/                     (gitignored) SQLite DB, uploaded images, dataset export
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── components/  layouts/  pages/  hooks/  services/  types/  utils/
│       ├── App.tsx  main.tsx  index.css (design tokens)
├── training/  train.py · build_fashionpedia_subset.py · README.md (method + results)
├── docs/  API.md · ROBOFLOW_CONFIG.md · TESTING.md
└── README.md
```

## Security

- The API key is read only by `backend/app/services/roboflow.py`. It is never logged (httpx request logging is
  silenced), never returned in a response, and redacted from upstream error messages. Tests assert this.
- The frontend calls only same-origin `/api`. The production bundle contains no Roboflow URL or key, and source maps are off.
- Uploads are capped at 10 MB, checked by decoding the image with Pillow (JPEG/PNG/WEBP only, decompression-bomb guard), re-encoded
  to JPEG, and stored under server-generated UUID names. Image IDs are validated against `^[0-9a-f]{32}$` to block path traversal.
- `.env`, `backend/data/` (uploads, DB, dataset) and build output are gitignored.

## Known limitations

- **Small evaluation sets.** The local model gets 13/13 of your held-out images, but that is only 13 images (4 test).
  On outside Fashionpedia photos it still confuses some dolman sleeves with cap (1/3 correct), and kimono has the least
  training data (84 images). More labelled dolman and kimono photos are the most valuable next step.
- **Local inference speed.** CPU inference is about 0.4–1.3 s per image on this laptop. The Roboflow provider uses hosted credits instead.
- Classification only: no localisation, boxes or masks (the model does not produce them).
- History is single-user local SQLite with no authentication. Add auth before exposing the app beyond localhost.
- Each request makes a hosted Roboflow inference call, which uses your Roboflow inference credits.

## Share it with someone (one double-click, no GPU, no installs)

```powershell
cd frontend; npm run build; cd ..
python scripts\build_portable.py --from-venv --embed <python-3.13.x-embed-amd64.zip> --out D:\projects\resume\SLEEVE-AI-build
```

This produces `SLEEVE-AI-portable.zip` (~390 MB). It contains:
- an official portable Python 3.13 runtime with CPU-only packages,
- the trained ONNX model,
- the prebuilt website, which the backend serves itself (no Node.js needed),
- `Start SLEEVE AI.bat`.

The recipient extracts the zip and double-clicks **`Start SLEEVE AI.bat`**, and their browser opens the app. It works on
Windows 10/11 x64, offline, with no GPU. The bundled `.env` uses the local model and contains **no API key**.

The same `.bat` also works in this developer copy: it falls back to `backend\.venv`, and the backend serves
`frontend/dist` whenever that folder exists.

## Credits

SLEEVE AI was built in collaboration with a student from NIFT (National Institute of Fashion Technology).
Fashionpedia crops are used under their individual licences (CC BY, CC BY-SA, public domain, Unsplash, Pexels,
freestocks, Burst); see [training/README.md](training/README.md). No images are stored in this repository.
