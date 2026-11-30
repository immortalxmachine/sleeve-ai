# Roboflow configuration (verified 2026-11-29)

Verified directly against the Roboflow REST API using the private key in `backend/.env`.
(The Roboflow MCP connector was not connected at verification time.)

| Item | Value |
|---|---|
| Workspace | `<roboflow-workspace>` (the collaborator's Roboflow workspace; the real slug lives only in `backend/.env`) |
| Project | `ai-driven-sleeve-identification` ("AI Driven sleeve identification") |
| Task type | **Single-label classification** (`multilabel: false`) |
| Classes | `cap` (17 imgs), `dolman` (15), `kimono` (15) — 3 classes total |
| Dataset | 47 images; split train 34 / valid 9 / test 4 |
| Preprocessing | auto-orient, resize 224x224 (stretch); no augmentation |
| Versions | 1, 2, 3 (identical dataset config) |
| Deployed models | v2 and v3 → `vit_small_patch16_dinov3` (ONNX, fp32); both resolve to the same model package. v1 has no model. |
| Selected version | **3** |
| Inference endpoint | `POST https://classify.roboflow.com/ai-driven-sleeve-identification/3?api_key=…` (base64 body) |

## Response shape (actual)

```json
{
  "inference_id": "…", "time": 0.0056,
  "resolved_model": {"model_id": "…-3-vit_small_patch16_dinov3…", "backend": "onnx"},
  "image": {"width": 224, "height": 224},
  "predictions": [{"class": "cap", "class_id": 1, "confidence": 0.3596}, …],
  "top": "cap", "confidence": 0.3596
}
```

Notes:
- With the default confidence threshold the API can return `predictions: []` and `top: ""`;
  pass `confidence=0` to receive the full probability distribution for all 3 classes.
- No bounding boxes / masks — the UI must render a classification result, not detections.
- Small dataset (47 images) → expect limited accuracy; surface low-confidence results honestly.
