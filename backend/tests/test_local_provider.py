"""Local ONNX provider: wiring, status and error handling.

Builds a tiny real ONNX model (mean-colour -> softmax) so the code path is exercised end to end
without the large trained model. This is a test fixture only; the app never fabricates predictions.
"""
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from conftest import make_image

onnx = pytest.importorskip("onnx")
pytest.importorskip("onnxruntime")
from onnx import TensorProto, helper  # noqa: E402


def _tiny_model(path):
    # probs = softmax(W @ mean_rgb + b) : (N,3,H,W) -> (N,3)
    W = np.array([[5, 0, 0], [0, 5, 0], [0, 0, 5]], dtype=np.float32)
    nodes = [
        helper.make_node("ReduceMean", ["pixels"], ["m"], axes=[2, 3], keepdims=0),
        helper.make_node("MatMul", ["m", "W"], ["z"]),
        helper.make_node("Softmax", ["z"], ["probs"], axis=1),
    ]
    graph = helper.make_graph(
        nodes, "tiny",
        [helper.make_tensor_value_info("pixels", TensorProto.FLOAT, ["n", 3, 224, 224])],
        [helper.make_tensor_value_info("probs", TensorProto.FLOAT, ["n", 3])],
        [helper.make_tensor("W", TensorProto.FLOAT, [3, 3], W.T.flatten())],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
    model.ir_version = 8
    onnx.save(model, path)
    path.with_suffix(".json").write_text(json.dumps({
        "classes": ["cap", "dolman", "kimono"], "input_size": 224, "model_id": "test/tiny",
        "backbone": "none", "trained_at": "2026-11-29T00:00:00", "train_counts": {"cap": 1, "dolman": 1, "kimono": 1},
        "metrics": {"val": None}, "data_sources": ["unit test"]}))


@pytest.fixture
def local_client(tmp_path):
    model = tmp_path / "m.onnx"
    _tiny_model(model)
    s = Settings(_env_file=None, inference_provider="local", local_model_path=model, data_dir=tmp_path / "data")
    with TestClient(create_app(s)) as c:
        yield c


def test_local_status(local_client):
    s = local_client.get("/api/model/status").json()
    assert s["provider"] == "local" and s["authenticated"] and s["classes"] == ["cap", "dolman", "kimono"]
    assert s["model_id"] == "test/tiny" and s["inference_endpoint"].startswith("local://")
    assert local_client.get("/api/health").json()["roboflow_configured"] is True


def test_local_predict_red_is_cap(local_client):
    from io import BytesIO
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (64, 64), (255, 0, 0)).save(buf, format="PNG")
    r = local_client.post("/api/predict", files={"file": ("red.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["top_class"] == "cap" and body["model_version"] == "local"
    assert abs(sum(p["confidence"] for p in body["predictions"]) - 1) < 1e-4
    assert local_client.post("/api/model/test").json()["ok"] is True


def test_local_missing_model_is_config_error(tmp_path):
    s = Settings(_env_file=None, inference_provider="local", local_model_path=tmp_path / "nope.onnx",
                 data_dir=tmp_path / "data")
    with TestClient(create_app(s)) as c:
        assert "LOCAL_MODEL_PATH" in c.get("/api/health").json()["missing_config"][0]
        r = c.post("/api/predict", files={"file": ("a.png", make_image(), "image/png")})
        assert r.status_code == 503 and r.json()["error"]["code"] == "configuration_error"
        assert c.get("/api/model/status").json()["error"]
