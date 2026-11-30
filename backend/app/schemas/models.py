"""Pydantic response schemas — the public API contract."""
from pydantic import BaseModel


class ClassScore(BaseModel):
    class_name: str
    class_id: int | None = None
    confidence: float


class PredictionResult(BaseModel):
    id: str
    created_at: str
    original_name: str
    image_url: str
    image_width: int
    image_height: int
    task: str = "classification"
    top_class: str | None
    confidence: float | None
    low_confidence: bool
    predictions: list[ClassScore]
    model_id: str | None
    model_version: str
    inference_time_ms: float | None
    processing_time_ms: float


class HistoryPage(BaseModel):
    items: list[PredictionResult]
    total: int


class HealthResponse(BaseModel):
    status: str
    version: str
    roboflow_configured: bool
    missing_config: list[str]


class ModelVersionInfo(BaseModel):
    id: str
    name: str
    images: int | None = None
    splits: dict[str, int] | None = None


class ModelStatus(BaseModel):
    provider: str = "roboflow"
    model_id: str | None = None
    backbone: str | None = None
    trained_at: str | None = None
    model_metrics: dict | None = None
    training_data: list[str] | None = None
    configured: bool
    reachable: bool
    authenticated: bool
    workspace: str | None
    project: str | None
    project_name: str | None
    task_type: str | None
    multilabel: bool | None
    model_version: str | None
    version_exists: bool | None
    versions: list[ModelVersionInfo]
    classes: list[str]
    class_counts: dict[str, int]
    dataset_images: int | None
    inference_endpoint: str | None
    last_successful_inference: str | None
    error: str | None = None


class ClassesResponse(BaseModel):
    classes: list[str]
    class_counts: dict[str, int]
    source: str


class ConnectionTestResult(BaseModel):
    ok: bool
    model_id: str | None = None
    latency_ms: float | None = None
    error: str | None = None


class ClassStat(BaseModel):
    class_name: str
    count: int


class StatsResponse(BaseModel):
    total_predictions: int
    average_confidence: float | None
    low_confidence_count: int
    by_class: list[ClassStat]
    recent: list[PredictionResult]
