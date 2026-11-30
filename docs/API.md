# SLEEVE AI — API reference

Base URL: `http://127.0.0.1:5000/api` (the frontend reaches it via the Vite proxy at `/api`).
OpenAPI/Swagger: `http://127.0.0.1:5000/docs`.

Errors always use the shape `{"error": {"code": "<code>", "message": "<human readable>"}}`.

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check, and whether Roboflow config is complete (`missing_config` lists variable **names** only) |
| GET | `/model/status?refresh=true` | Live project metadata from Roboflow: task type, classes with image counts, versions, whether the selected version exists, last successful inference. Cached for 5 min unless `refresh=true`. |
| GET | `/model/classes` | `{classes, class_counts, source: "roboflow"}` |
| POST | `/model/test` | Runs live inference on a neutral grey 224×224 image and returns `{ok, model_id, latency_ms, error}`. **Not** saved to history. |
| POST | `/predict` | `multipart/form-data` with field `file` (JPG/JPEG/PNG/WEBP, ≤10 MB). Returns a `PredictionResult` and stores it in history. |
| GET | `/history?limit=20&offset=0&class=cap` | Paged history, newest first: `{items: PredictionResult[], total}` |
| GET | `/history/{id}` | One `PredictionResult` |
| DELETE | `/history/{id}` | Deletes the record and its stored image → `204` |
| GET | `/stats` | `{total_predictions, average_confidence, low_confidence_count, by_class[], recent[5]}` |
| GET | `/images/{id}` | The stored (normalised JPEG) image for a prediction |

## PredictionResult

```json
{
  "id": "8afb81c47db840deb3aaade7397addaf",
  "created_at": "2026-11-29T16:32:41.123+00:00",
  "original_name": "kimono-test-sample.jpg",
  "image_url": "/api/images/8afb81c47db840deb3aaade7397addaf",
  "image_width": 224, "image_height": 224,
  "task": "classification",
  "top_class": "kimono",
  "confidence": 0.341,
  "low_confidence": true,
  "predictions": [
    {"class_name": "kimono", "class_id": 2, "confidence": 0.341},
    {"class_name": "cap",    "class_id": 1, "confidence": 0.330},
    {"class_name": "dolman", "class_id": 0, "confidence": 0.329}
  ],
  "model_id": "<roboflow-workspace>/ai-driven-sleeve-identification-3-vit_small_patch16_dinov3.lvd1689m-t1",
  "model_version": "3",
  "inference_time_ms": 8.2,
  "processing_time_ms": 2460.0
}
```

`predictions` is sorted by confidence and contains **every** class: the backend requests `confidence=0` from Roboflow.
`low_confidence` is true when the top score is below `LOW_CONFIDENCE_THRESHOLD` (default 0.5).

## Error codes

| HTTP | code | When |
|---|---|---|
| 400 | `invalid_image` | Empty file, unsupported type, or not decodable |
| 413 | `file_too_large` | Over `MAX_UPLOAD_MB` |
| 422 | `validation_error` | Missing `file` field / bad query params |
| 404 | `not_found` | Unknown history or image id |
| 503 | `configuration_error` | Roboflow variables missing in `backend/.env` |
| 502 | `roboflow_auth` | API key rejected |
| 502 | `model_not_found` | Project/version does not exist |
| 502 | `rate_limited` | Roboflow 429 |
| 502 | `roboflow_unreachable` | Network failure |
| 502 | `roboflow_error` | Other upstream error or unexpected response format |
| 504 | `roboflow_timeout` | No response within 30 s |

Failed predictions are never stored and are never replaced with mock or random results.
