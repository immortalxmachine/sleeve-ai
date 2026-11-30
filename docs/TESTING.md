# Testing report — 2026-11-29

## Backend: `pytest` → **16 passed**

Unit and API tests (`tests/test_api.py`, Roboflow mocked **only here** through an httpx mock transport):

- Health check, plus the missing-config report and a 503 response on predict
- Model status and classes parsed from the project payload
- Full predict → history → detail → stats → delete flow, with the image file removed afterwards
- JPEG, PNG and WEBP accepted; GIF and non-image bytes rejected (400) **without** calling Roboflow; empty file 400; missing field 422; oversize 413
- Upstream 401, 404, timeout and malformed JSON mapped to 502/504 with typed codes; failures not persisted
- API key absent from every response body, including upstream error messages
- Image path traversal blocked
- `/model/test` succeeds and fails as expected

Live tests (`tests/test_live_roboflow.py`) use the **real Roboflow model v3** with held-out images from the
dataset's own version-3 export:

| Split | Correct (top-1) | Top-confidence range |
|---|---|---|
| test (4) | 3 / 4 | 34.1 – 41.2 % |
| valid (9) | 8 / 9 | 33.6 – 42.8 % |

Misses: one test *dolman* predicted *cap*, and one valid *dolman* predicted *kimono*. Probabilities always sum to 1 across the 3 classes.

To reproduce, download the dataset export into `backend/data/dataset-v3` (gitignored):
`GET https://api.roboflow.com/<workspace>/<project>/3/folder?api_key=…`, then unzip the `export.link` archive.

## Frontend

- `tsc -b`: no errors. `vite build`: succeeds (316 kB JS / 30 kB CSS, gzip 99 kB / 6 kB).
- Built bundle scanned: it contains no Roboflow URL or API key. The only match is the variable *name* list on the Settings page.

## Browser (in-app browser, both servers running)

- Dashboard renders with real (initially empty) stats. No console errors on any route.
- Analyze: a held-out *kimono* image was injected into the real file input. Preview, upload progress, "Running inference…" state,
  then redirect to the result. Result: **Kimono 34.1%** (cap 33.0%, dolman 32.9%), marked low confidence. Correct class.
- Network: the browser made no request to any `roboflow.com` host. All calls went to `/api`.
- History lists the prediction with the class filter. The Model page shows a live connection and the real classes and versions. Settings
  shows all 5 variables as "Set", and "Test live inference" succeeded in 1.34 s.
- Unknown route → 404 page. Mobile (375 px): no horizontal overflow on any page, after fixing a grid min-width issue and an
  `sr-only` positioning overflow.

## Not tested / limitations

- Deleting from the UI was not clicked through in the browser. The delete flow is covered at the API level by the tests, and the UI calls
  the same endpoint.
- The "backend offline" UI state was not exercised live. Its error handling is implemented, but no screenshot was taken.
- Roboflow MCP connector: **not connected** in the agent session at test time (OAuth must be completed by the user).
  The project details were verified through the Roboflow REST API with the same account instead.

---

# Update — accuracy improvement, 2026-11-29 (local model)

**Problem:** the hosted Roboflow v3 model (trained on 34 images) ranked the right class first on most images, but its
confidence was nearly uniform (~37% over 3 classes), and it got 0/3 dolman photos from outside sources right.

**Fix:** trained a local classifier on the Roboflow dataset plus 466 licensed Fashionpedia garment crops. The method is in
[training/README.md](../training/README.md). The backend now serves it with `INFERENCE_PROVIDER=local`, and Roboflow stays switchable.

| Held-out set | Roboflow v3 | Local DINOv2-base |
|---|---|---|
| Your valid split (9) | 8/9, conf ~37% | **9/9**, conf 95.6% |
| Your test split (4) | 3/4, conf ~37% | **4/4**, conf 85.2% |
| Fashionpedia val (22 cap, 3 dolman) | 21/25 (dolman 0/3) | 21/25 (dolman 1/3) |

The backbone was selected on the validation split only.

Verification after switching:
- `pytest`: **19 passed** (13 API, 3 local-provider with a tiny real ONNX model, 3 live tests through `/api/predict` on the active model).
- Running all 13 held-out images through the running server's `/api/predict` gave 13/13 correct.
- Browser: a held-out dolman photo uploaded through the real file input came back **Dolman 97.4%**, with
  "model local" on the result page. The Model page shows the provider, backbone, training data and evaluation table. No console errors.
- Performance: ONNX Runtime's default threading (24 threads) took 2.1 s per image. With 6 threads it takes 0.4–1.3 s
  (`LOCAL_MODEL_THREADS`).

Not done: the Roboflow-hosted model was **not** retrained. Training happened locally, so no Roboflow training credits were used and
the Roboflow project is unchanged.
