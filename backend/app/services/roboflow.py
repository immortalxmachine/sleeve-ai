"""Roboflow integration — the ONLY module that talks to Roboflow.

Uses the official hosted Roboflow APIs:
  * Inference:   POST {ROBOFLOW_API_URL}/{project}/{version}?api_key=…  (base64 body)
  * Management:  GET  https://api.roboflow.com/{workspace}/{project}?api_key=…

The API key never leaves this process: it is not logged, returned, or echoed in errors.
"""
import base64
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import Settings
from app.core.errors import ConfigurationError, UpstreamError, UpstreamTimeoutError

log = logging.getLogger("sleeve_ai.roboflow")

PROJECT_CACHE_SECONDS = 300


@dataclass
class NormalizedPrediction:
    top_class: str | None
    confidence: float | None
    predictions: list[dict[str, Any]]
    model_id: str | None
    inference_time_ms: float | None
    latency_ms: float


@dataclass
class _State:
    project_cache: dict[str, Any] | None = None
    project_cache_at: float = 0.0
    last_success: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def _redact(text: str, secret: str) -> str:
    return text.replace(secret, "***") if secret else text


class RoboflowClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        self._transport = transport
        self.state = _State()

    # ---------- helpers ----------
    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self.settings.roboflow_timeout_seconds, transport=self._transport
        )

    def _require_config(self) -> None:
        missing = self.settings.missing_config()
        if missing:
            raise ConfigurationError(
                "Roboflow is not configured. Set these in backend/.env: " + ", ".join(missing)
            )

    @property
    def inference_endpoint(self) -> str:
        s = self.settings
        return f"{s.roboflow_api_url.rstrip('/')}/{s.roboflow_project}/{s.roboflow_model_version}"

    def _upstream_error(self, response: httpx.Response) -> UpstreamError:
        status = response.status_code
        try:
            message = str(response.json().get("message") or response.json().get("error") or "")
        except ValueError:
            message = ""
        message = _redact(message, self.settings.roboflow_api_key)[:300]
        if status in (401, 403):
            return UpstreamError(
                "Roboflow rejected the API key. Check ROBOFLOW_API_KEY in backend/.env.",
                code="roboflow_auth",
            )
        if status == 404:
            return UpstreamError(
                "Roboflow could not find this project/model version. Check ROBOFLOW_PROJECT "
                "and ROBOFLOW_MODEL_VERSION in backend/.env.",
                code="model_not_found",
            )
        if status == 429:
            return UpstreamError("Roboflow rate limit reached. Try again shortly.", code="rate_limited")
        return UpstreamError(f"Roboflow returned HTTP {status}. {message}".strip())

    # ---------- inference ----------
    def classify(self, jpeg_bytes: bytes) -> NormalizedPrediction:
        self._require_config()
        body = base64.b64encode(jpeg_bytes)
        started = time.perf_counter()
        try:
            with self._client() as client:
                response = client.post(
                    self.inference_endpoint,
                    # confidence=0 → Roboflow returns the full distribution for every class
                    params={"api_key": self.settings.roboflow_api_key, "confidence": 0},
                    content=body,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("Roboflow did not respond in time. Try again.") from exc
        except httpx.HTTPError as exc:
            log.warning("Roboflow network error: %s", type(exc).__name__)
            raise UpstreamError("Could not reach Roboflow. Check your network connection.",
                                code="roboflow_unreachable") from exc
        latency_ms = (time.perf_counter() - started) * 1000

        if response.status_code >= 400:
            raise self._upstream_error(response)
        try:
            payload = response.json()
        except ValueError as exc:
            raise UpstreamError("Roboflow returned a non-JSON response.") from exc

        result = self.normalize(payload, latency_ms)
        self.state.last_success = datetime.now(timezone.utc).isoformat()
        return result

    @staticmethod
    def normalize(payload: Any, latency_ms: float) -> NormalizedPrediction:
        """Normalise Roboflow classification output.

        Handles the single-label shape actually returned by this model
        (`predictions: [{class, class_id, confidence}], top, confidence`) and, defensively,
        the multi-label dict shape (`predictions: {name: {confidence, class_id}}`).
        """
        if not isinstance(payload, dict) or "predictions" not in payload:
            raise UpstreamError("Unexpected response format from Roboflow (no predictions field).")
        raw = payload["predictions"]
        preds: list[dict[str, Any]] = []
        try:
            if isinstance(raw, list):
                for p in raw:
                    preds.append({
                        "class_name": str(p["class"]),
                        "class_id": p.get("class_id"),
                        "confidence": float(p["confidence"]),
                    })
            elif isinstance(raw, dict):
                for name, p in raw.items():
                    preds.append({
                        "class_name": str(name),
                        "class_id": p.get("class_id") if isinstance(p, dict) else None,
                        "confidence": float(p["confidence"] if isinstance(p, dict) else p),
                    })
            else:
                raise TypeError("predictions is neither list nor dict")
        except (KeyError, TypeError, ValueError) as exc:
            raise UpstreamError("Unexpected prediction format from Roboflow.") from exc

        preds.sort(key=lambda p: p["confidence"], reverse=True)
        top = payload.get("top") or (preds[0]["class_name"] if preds else None)
        conf = payload.get("confidence")
        if conf is None and preds:
            conf = preds[0]["confidence"]
        if not top:
            top, conf = None, None
        time_s = payload.get("time")
        model = payload.get("resolved_model") or {}
        return NormalizedPrediction(
            top_class=top,
            confidence=float(conf) if conf is not None else None,
            predictions=preds,
            model_id=model.get("model_id") if isinstance(model, dict) else None,
            inference_time_ms=float(time_s) * 1000 if isinstance(time_s, (int, float)) else None,
            latency_ms=latency_ms,
        )

    # ---------- project metadata ----------
    def project_info(self, force: bool = False) -> dict[str, Any]:
        self._require_config()
        now = time.monotonic()
        if (not force and self.state.project_cache
                and now - self.state.project_cache_at < PROJECT_CACHE_SECONDS):
            return self.state.project_cache
        s = self.settings
        url = f"{s.roboflow_management_url.rstrip('/')}/{s.roboflow_workspace}/{s.roboflow_project}"
        try:
            with self._client() as client:
                response = client.get(url, params={"api_key": s.roboflow_api_key})
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("Roboflow did not respond in time.") from exc
        except httpx.HTTPError as exc:
            raise UpstreamError("Could not reach Roboflow.", code="roboflow_unreachable") from exc
        if response.status_code >= 400:
            raise self._upstream_error(response)
        try:
            data = response.json()
        except ValueError as exc:
            raise UpstreamError("Roboflow returned a non-JSON response.") from exc
        if "project" not in data:
            raise UpstreamError("Unexpected project format from Roboflow.")
        self.state.project_cache = data
        self.state.project_cache_at = now
        return data
