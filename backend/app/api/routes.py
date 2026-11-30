"""HTTP API for SLEEVE AI."""
import io
import time
from datetime import datetime, timezone

from fastapi import APIRouter, File, Query, Request, UploadFile
from fastapi.responses import FileResponse
from PIL import Image

from app import __version__
from app.core.config import Settings
from app.core.errors import AppError, NotFoundError
from app.schemas.models import (
    ClassesResponse,
    ConnectionTestResult,
    HealthResponse,
    HistoryPage,
    ModelStatus,
    ModelVersionInfo,
    PredictionResult,
    StatsResponse,
)
from app.services import history, images
from app.services.roboflow import RoboflowClient

router = APIRouter(prefix="/api")


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _rf(request: Request) -> RoboflowClient:
    return request.app.state.roboflow


def _clf(request: Request):
    """Active inference provider (RoboflowClient or LocalClassifier)."""
    return request.app.state.classifier


def _model_version_label(s: Settings) -> str:
    return "local" if s.provider == "local" else str(s.roboflow_model_version)


def _local_status(request: Request) -> ModelStatus:
    s, clf = _settings(request), _clf(request)
    base = dict(provider="local", configured=clf.available, reachable=False, authenticated=False,
                workspace=s.roboflow_workspace or None, project=s.roboflow_project or None,
                project_name=s.roboflow_project or None, task_type="classification", multilabel=False,
                model_version="local", version_exists=clf.available, versions=[], classes=[], class_counts={},
                dataset_images=None, inference_endpoint=clf.inference_endpoint,
                last_successful_inference=clf.state.last_success)
    try:
        meta = clf.meta
    except AppError as exc:
        return ModelStatus(**base, error=exc.message)
    counts = meta.get("train_counts", {})
    base.update(reachable=True, authenticated=True, classes=list(meta["classes"]), class_counts=counts,
                dataset_images=sum(counts.values()) or None)
    return ModelStatus(**base, model_id=meta.get("model_id"), backbone=meta.get("backbone"),
                       trained_at=meta.get("trained_at"), model_metrics=meta.get("metrics"),
                       training_data=meta.get("data_sources"))


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    missing = _settings(request).missing_config()
    return HealthResponse(status="ok", version=__version__,
                          roboflow_configured=not missing, missing_config=missing)


@router.get("/model/status", response_model=ModelStatus)
def model_status(request: Request, refresh: bool = False) -> ModelStatus:
    s, rf = _settings(request), _rf(request)
    if s.provider == "local":
        return _local_status(request)
    base = dict(
        configured=not s.missing_config(),
        reachable=False, authenticated=False,
        workspace=s.roboflow_workspace or None, project=s.roboflow_project or None,
        project_name=None, task_type=None, multilabel=None,
        model_version=s.roboflow_model_version or None, version_exists=None,
        versions=[], classes=[], class_counts={}, dataset_images=None,
        inference_endpoint=rf.inference_endpoint if not s.missing_config() else None,
        last_successful_inference=rf.state.last_success,
    )
    try:
        data = rf.project_info(force=refresh)
    except AppError as exc:
        base["reachable"] = exc.code not in ("roboflow_unreachable", "roboflow_timeout", "configuration_error")
        return ModelStatus(**base, error=exc.message)

    project = data["project"]
    counts = {str(k): int(v) for k, v in (project.get("classes") or {}).items()}
    versions = [
        ModelVersionInfo(id=str(v.get("id", "")).rsplit("/", 1)[-1], name=str(v.get("name", "")),
                         images=v.get("images"), splits=v.get("splits"))
        for v in data.get("versions", [])
    ]
    base.update(
        reachable=True, authenticated=True,
        project_name=project.get("name"), task_type=project.get("type"),
        multilabel=project.get("multilabel"),
        version_exists=any(v.id == str(s.roboflow_model_version) for v in versions),
        versions=versions, classes=sorted(counts), class_counts=counts,
        dataset_images=project.get("images"),
    )
    return ModelStatus(**base)


@router.get("/model/classes", response_model=ClassesResponse)
def model_classes(request: Request) -> ClassesResponse:
    if _settings(request).provider == "local":
        meta = _clf(request).meta
        return ClassesResponse(classes=list(meta["classes"]), class_counts=meta.get("train_counts", {}), source="local")
    data = _rf(request).project_info()
    counts = {str(k): int(v) for k, v in (data["project"].get("classes") or {}).items()}
    return ClassesResponse(classes=sorted(counts), class_counts=counts, source="roboflow")


@router.post("/model/test", response_model=ConnectionTestResult)
def model_test(request: Request) -> ConnectionTestResult:
    """Live inference round-trip with a neutral 224x224 image (not saved to history)."""
    buf = io.BytesIO()
    Image.new("RGB", (224, 224), (128, 128, 128)).save(buf, format="JPEG")
    try:
        result = _clf(request).classify(buf.getvalue())
    except AppError as exc:
        return ConnectionTestResult(ok=False, error=exc.message)
    return ConnectionTestResult(ok=True, model_id=result.model_id, latency_ms=round(result.latency_ms, 1))


@router.post("/predict", response_model=PredictionResult)
async def predict(request: Request, file: UploadFile = File(...)) -> PredictionResult:
    s, rf = _settings(request), _rf(request)
    started = time.perf_counter()
    data = await file.read(s.max_upload_bytes + 1)
    processed = images.validate_and_normalize(data, file.filename, file.content_type, s.max_upload_bytes)

    result = _clf(request).classify(processed.jpeg_bytes)  # raises typed errors; never mocked

    pred_id = images.new_id()
    images.save_image(s.uploads_dir, pred_id, processed.jpeg_bytes)
    record = {
        "id": pred_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "original_name": images.sanitize_filename(file.filename),
        "image_file": pred_id,
        "image_width": processed.width,
        "image_height": processed.height,
        "top_class": result.top_class,
        "confidence": result.confidence,
        "predictions": result.predictions,
        "model_id": result.model_id,
        "model_version": _model_version_label(s),
        "inference_time_ms": result.inference_time_ms,
        "processing_time_ms": round((time.perf_counter() - started) * 1000, 1),
    }
    try:
        history.insert(s.db_path, record)
    except Exception:
        images.delete_image(s.uploads_dir, pred_id)
        raise
    return PredictionResult(**history.get(s.db_path, pred_id, s.low_confidence_threshold))


@router.get("/history", response_model=HistoryPage)
def list_history(request: Request, limit: int = Query(20, ge=1, le=100),
                 offset: int = Query(0, ge=0), cls: str | None = Query(None, alias="class")) -> HistoryPage:
    s = _settings(request)
    items, total = history.list_page(s.db_path, limit, offset, cls, s.low_confidence_threshold)
    return HistoryPage(items=[PredictionResult(**i) for i in items], total=total)


@router.get("/history/{pred_id}", response_model=PredictionResult)
def get_history(request: Request, pred_id: str) -> PredictionResult:
    s = _settings(request)
    return PredictionResult(**history.get(s.db_path, pred_id, s.low_confidence_threshold))


@router.delete("/history/{pred_id}", status_code=204)
def delete_history(request: Request, pred_id: str) -> None:
    s = _settings(request)
    image_file = history.delete(s.db_path, pred_id)
    images.delete_image(s.uploads_dir, image_file)


@router.get("/stats", response_model=StatsResponse)
def get_stats(request: Request) -> StatsResponse:
    s = _settings(request)
    data = history.stats(s.db_path, s.low_confidence_threshold)
    recent, _ = history.list_page(s.db_path, 5, 0, None, s.low_confidence_threshold)
    return StatsResponse(**data, recent=[PredictionResult(**r) for r in recent])


@router.get("/images/{image_id}")
def get_image(request: Request, image_id: str) -> FileResponse:
    path = images.image_path(_settings(request).uploads_dir, image_id)
    if not path.is_file():
        raise NotFoundError("Image not found.")
    return FileResponse(path, media_type="image/jpeg",
                        headers={"Cache-Control": "private, max-age=86400"})
