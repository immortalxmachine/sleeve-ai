import httpx
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from conftest import FAKE_KEY, make_image


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["roboflow_configured"] is True


def test_health_reports_missing_config(tmp_path):
    s = Settings(_env_file=None, roboflow_api_key="", data_dir=tmp_path)
    with TestClient(create_app(s)) as c:
        body = c.get("/api/health").json()
        assert "ROBOFLOW_API_KEY" in body["missing_config"]
        r = c.post("/api/predict", files={"file": ("a.png", make_image(), "image/png")})
        assert r.status_code == 503
        assert r.json()["error"]["code"] == "configuration_error"


def test_model_status_and_classes(client):
    s = client.get("/api/model/status").json()
    assert s["authenticated"] and s["task_type"] == "classification"
    assert s["classes"] == ["cap", "dolman", "kimono"]
    assert s["version_exists"] is True
    assert client.get("/api/model/classes").json()["classes"] == ["cap", "dolman", "kimono"]


def test_predict_flow_and_history(client, fake):
    r = client.post("/api/predict", files={"file": ("shirt.png", make_image(), "image/png")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["top_class"] == "cap" and body["confidence"] == 0.7
    assert [p["class_name"] for p in body["predictions"]] == ["cap", "dolman", "kimono"]
    assert body["low_confidence"] is False
    # confidence=0 is requested so all class probabilities are returned
    assert fake.calls[-1].url.params["confidence"] == "0"

    assert client.get(body["image_url"]).headers["content-type"] == "image/jpeg"
    hist = client.get("/api/history").json()
    assert hist["total"] == 1 and hist["items"][0]["id"] == body["id"]
    assert client.get(f"/api/history/{body['id']}").status_code == 200
    stats = client.get("/api/stats").json()
    assert stats["total_predictions"] == 1 and stats["by_class"][0]["class_name"] == "cap"

    assert client.delete(f"/api/history/{body['id']}").status_code == 204
    assert client.get(f"/api/history/{body['id']}").status_code == 404
    assert client.get(body["image_url"]).status_code == 404


def test_webp_and_jpeg_accepted(client):
    for fmt, name, ct in [("WEBP", "a.webp", "image/webp"), ("JPEG", "a.jpg", "image/jpeg")]:
        r = client.post("/api/predict", files={"file": (name, make_image(fmt), ct)})
        assert r.status_code == 200, r.text


def test_rejects_non_image(client, fake):
    r = client.post("/api/predict", files={"file": ("x.png", b"not an image", "image/png")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_image"
    r = client.post("/api/predict", files={"file": ("x.gif", make_image("GIF"), "image/gif")})
    assert r.status_code == 400
    assert not fake.calls  # invalid uploads never reach Roboflow


def test_rejects_empty_and_missing(client):
    assert client.post("/api/predict", files={"file": ("a.png", b"", "image/png")}).status_code == 400
    assert client.post("/api/predict").status_code == 422


def test_rejects_oversized(settings, fake):
    settings.max_upload_mb = 1
    with TestClient(create_app(settings, transport=httpx.MockTransport(fake))) as c:
        big = make_image("PNG") + b"\0" * (1024 * 1024 + 10)
        r = c.post("/api/predict", files={"file": ("a.png", big, "image/png")})
        assert r.status_code == 413


def test_upstream_errors_are_mapped_and_key_redacted(client, fake):
    for mode, status, code in [("auth", 502, "roboflow_auth"), ("notfound", 502, "model_not_found"),
                               ("timeout", 504, "roboflow_timeout"), ("garbage", 502, "roboflow_error")]:
        fake.mode = mode
        r = client.post("/api/predict", files={"file": ("a.png", make_image(), "image/png")})
        assert r.status_code == status, (mode, r.text)
        assert r.json()["error"]["code"] == code
        assert FAKE_KEY not in r.text
    assert client.get("/api/history").json()["total"] == 0  # failures are not persisted


def test_status_when_auth_fails(client, fake):
    fake.mode = "auth"
    s = client.get("/api/model/status")
    assert s.status_code == 200
    assert s.json()["authenticated"] is False and FAKE_KEY not in s.text


def test_path_traversal_blocked(client):
    for bad in ["..%2F..%2Fapp%2Fmain.py", "abc", "0" * 31 + "g"]:
        assert client.get(f"/api/images/{bad}").status_code == 404


def test_api_key_never_in_responses(client):
    client.post("/api/predict", files={"file": ("a.png", make_image(), "image/png")})
    for path in ["/api/health", "/api/model/status", "/api/history", "/api/stats"]:
        assert FAKE_KEY not in client.get(path).text


def test_model_connection_test(client, fake):
    assert client.post("/api/model/test").json()["ok"] is True
    fake.mode = "auth"
    res = client.post("/api/model/test").json()
    assert res["ok"] is False and FAKE_KEY not in res["error"]
