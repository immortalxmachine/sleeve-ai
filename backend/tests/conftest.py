import io
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

FAKE_KEY = "test-key-should-never-leak"

PROJECT_PAYLOAD = {
    "workspace": {"name": "W", "url": "ws"},
    "project": {"id": "ws/proj", "name": "Proj", "type": "classification", "multilabel": False,
                "images": 47, "classes": {"kimono": 15, "cap": 17, "dolman": 15}},
    "versions": [{"id": "ws/proj/3", "name": "v3", "images": 47, "splits": {"train": 34}}],
}
CLASSIFY_PAYLOAD = {
    "time": 0.01,
    "resolved_model": {"model_id": "ws/proj-3-vit"},
    "image": {"width": 224, "height": 224},
    "predictions": [{"class": "dolman", "class_id": 0, "confidence": 0.2},
                    {"class": "kimono", "class_id": 2, "confidence": 0.1},
                    {"class": "cap", "class_id": 1, "confidence": 0.7}],
    "top": "cap", "confidence": 0.7,
}


def make_image(fmt: str = "PNG", size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (10, 120, 200)).save(buf, format=fmt)
    return buf.getvalue()


class FakeRoboflow:
    """Mock transport used ONLY in tests — the app itself never falls back to mocks."""

    def __init__(self):
        self.mode = "ok"
        self.calls: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("timeout", request=request)
        if self.mode == "auth":
            return httpx.Response(401, json={"message": f"bad key {FAKE_KEY}"})
        if self.mode == "notfound":
            return httpx.Response(404, json={"message": "not found"})
        if self.mode == "garbage":
            return httpx.Response(200, json={"unexpected": True})
        if request.method == "GET":
            return httpx.Response(200, json=PROJECT_PAYLOAD)
        return httpx.Response(200, json=CLASSIFY_PAYLOAD)


@pytest.fixture
def fake():
    return FakeRoboflow()


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, roboflow_api_key=FAKE_KEY, roboflow_workspace="ws",
                    roboflow_project="proj", roboflow_model_version="3",
                    roboflow_api_url="https://classify.example", data_dir=tmp_path)


@pytest.fixture
def client(settings, fake):
    app = create_app(settings, transport=httpx.MockTransport(fake))
    with TestClient(app) as c:
        yield c
