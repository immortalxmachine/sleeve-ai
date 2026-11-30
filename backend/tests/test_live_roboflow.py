"""Live integration tests against the REAL Roboflow model.

Run only when backend/.env has credentials and the dataset export exists in
backend/data/dataset-v3 (see docs/TESTING.md). Skipped otherwise — never faked.
"""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[1]
DATASET = BACKEND / "data" / "dataset-v3"
real = Settings()

pytestmark = pytest.mark.skipif(
    bool(real.missing_config()), reason="Roboflow credentials not configured in backend/.env"
)


@pytest.fixture(scope="module")
def live(tmp_path_factory):
    s = Settings(data_dir=tmp_path_factory.mktemp("live"))
    with TestClient(create_app(s)) as c:
        yield c


def test_live_model_status(live):
    s = live.get("/api/model/status").json()
    assert s["authenticated"], s.get("error")
    assert s["task_type"] == "classification"
    assert set(s["classes"]) == {"cap", "dolman", "kimono"}
    assert s["version_exists"]


def _split_images(split: str):
    root = DATASET / split
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})


@pytest.mark.skipif(not (DATASET / "test").exists(), reason="dataset export not downloaded")
@pytest.mark.parametrize("split", ["test", "valid"])
def test_live_predictions_on_held_out_images(live, split):
    images = _split_images(split)
    assert images
    correct = 0
    for img in images:
        truth = img.parent.name
        r = live.post("/api/predict", files={"file": (img.name, img.read_bytes(), "image/jpeg")})
        assert r.status_code == 200, r.text
        body = r.json()
        assert {p["class_name"] for p in body["predictions"]} == {"cap", "dolman", "kimono"}
        assert abs(sum(p["confidence"] for p in body["predictions"]) - 1) < 0.02
        correct += body["top_class"] == truth
        print(f"{split}/{truth}/{img.name[:30]} -> {body['top_class']} {body['confidence']:.3f}")
    print(f"{split}: {correct}/{len(images)} correct")
