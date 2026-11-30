"""Local ONNX sleeve classifier (trained by training/train.py).

Produces the same NormalizedPrediction shape as the Roboflow client, so the rest of the app is
provider-agnostic. Real model inference only — if the model file is missing, requests fail with a
clear configuration error rather than falling back to anything fake.
"""
import io
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.core.errors import ConfigurationError, UpstreamError
from app.services.roboflow import NormalizedPrediction, _State


class LocalClassifier:
    def __init__(self, model_path: Path, threads: int = 6):
        self.model_path = model_path
        # ORT defaults to one thread per logical core; on hybrid (P/E-core) laptop CPUs that
        # oversubscribes and was ~5x slower (2.1 s vs 0.42 s) than a small fixed pool.
        self.threads = threads
        self.meta_path = model_path.with_suffix(".json")
        self.state = _State()
        self._session = None
        self._meta: dict[str, Any] | None = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self.model_path.is_file() and self.meta_path.is_file()

    def _load(self):
        if self._session is not None:
            return
        if not self.available:
            raise ConfigurationError(
                f"Local model not found at {self.model_path.name}. Run training/train.py "
                "or set INFERENCE_PROVIDER=roboflow in backend/.env.")
        with self._lock:
            if self._session is None:
                import onnxruntime as ort
                self._meta = json.loads(self.meta_path.read_text())
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = max(1, self.threads)
                opts.inter_op_num_threads = 1
                self._session = ort.InferenceSession(str(self.model_path), opts,
                                                     providers=["CPUExecutionProvider"])

    @property
    def meta(self) -> dict[str, Any]:
        self._load()
        assert self._meta is not None
        return self._meta

    @property
    def inference_endpoint(self) -> str:
        return f"local://{self.model_path.name}"

    def classify(self, jpeg_bytes: bytes) -> NormalizedPrediction:
        self._load()
        size = int(self.meta.get("input_size", 224))
        classes: list[str] = self.meta["classes"]
        started = time.perf_counter()
        try:
            with Image.open(io.BytesIO(jpeg_bytes)) as img:
                arr = np.asarray(img.convert("RGB").resize((size, size), Image.BICUBIC), dtype=np.float32) / 255.0
            pixels = arr.transpose(2, 0, 1)[None]
            t0 = time.perf_counter()
            probs = self._session.run(None, {"pixels": pixels})[0][0]  # type: ignore[union-attr]
            infer_ms = (time.perf_counter() - t0) * 1000
        except Exception as exc:  # onnxruntime/PIL failures
            raise UpstreamError("Local model inference failed.", code="local_model_error") from exc
        preds = sorted(
            ({"class_name": c, "class_id": i, "confidence": float(p)} for i, (c, p) in enumerate(zip(classes, probs))),
            key=lambda p: p["confidence"], reverse=True)
        self.state.last_success = datetime.now(timezone.utc).isoformat()
        return NormalizedPrediction(
            top_class=preds[0]["class_name"], confidence=preds[0]["confidence"], predictions=preds,
            model_id=self.meta.get("model_id"), inference_time_ms=infer_ms,
            latency_ms=(time.perf_counter() - started) * 1000)
