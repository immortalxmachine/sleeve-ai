"""Application settings loaded from backend/.env (never exposed to clients)."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    roboflow_api_key: str = Field(default="", repr=False)
    roboflow_workspace: str = ""
    roboflow_project: str = ""
    roboflow_model_version: str = ""
    roboflow_api_url: str = "https://classify.roboflow.com"
    roboflow_management_url: str = "https://api.roboflow.com"
    roboflow_timeout_seconds: float = 30.0

    # "roboflow" = hosted Roboflow model; "local" = ONNX model trained by training/train.py
    inference_provider: str = "roboflow"
    local_model_path: Path = BACKEND_DIR / "models" / "sleeve_classifier.onnx"
    local_model_threads: int = 6
    # Built React app; when present the backend serves it at / (single-process mode)
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"

    max_upload_mb: int = 10
    low_confidence_threshold: float = 0.5
    data_dir: Path = BACKEND_DIR / "data"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "sleeve_ai.sqlite3"

    @property
    def provider(self) -> str:
        return self.inference_provider.strip().lower()

    def missing_config(self) -> list[str]:
        if self.provider not in ("roboflow", "local"):
            return ["INFERENCE_PROVIDER (must be 'roboflow' or 'local')"]
        if self.provider == "local":
            return [] if self.local_model_path.is_file() else ["LOCAL_MODEL_PATH (model file not found)"]
        return self.missing_roboflow_config()

    def missing_roboflow_config(self) -> list[str]:
        required = {
            "ROBOFLOW_API_KEY": self.roboflow_api_key,
            "ROBOFLOW_WORKSPACE": self.roboflow_workspace,
            "ROBOFLOW_PROJECT": self.roboflow_project,
            "ROBOFLOW_MODEL_VERSION": self.roboflow_model_version,
            "ROBOFLOW_API_URL": self.roboflow_api_url,
        }
        return [name for name, value in required.items() if not str(value).strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
