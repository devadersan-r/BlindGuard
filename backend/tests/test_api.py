"""Phase 1 backend API and device fallback tests."""

from fastapi.testclient import TestClient
import torch

from backend.app.core.config import get_settings
from backend.app.core.device import get_runtime_device_info, select_inference_device
from backend.app.main import app


def test_health_endpoint_returns_ok() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "BlindGuard"
    assert payload["version"] == get_settings().app_version
    assert payload["database_connected"] is True
    assert "timestamp_utc" in payload


def test_system_info_endpoint_returns_runtime_metadata() -> None:
    with TestClient(app) as client:
        response = client.get("/api/system/info")

    assert response.status_code == 200
    payload = response.json()
    assert payload["application_name"] == "BlindGuard"
    assert payload["application_version"] == get_settings().app_version
    assert payload["python_version"].startswith("3.11")
    assert payload["pytorch_version"] is not None
    assert payload["opencv_version"] is not None
    assert isinstance(payload["cuda_available"], bool)
    assert payload["selected_device"] in ("cuda:0", "cpu")
    if payload["cuda_available"]:
        assert payload["gpu_name"] is not None
    else:
        assert payload["selected_device"] == "cpu"
    assert "not a certified road safety system" in payload["notice"].lower()


def test_device_selection_cpu_override() -> None:
    device, reason = select_inference_device("cpu")
    assert device == "cpu"
    assert "DEVICE_PREFERENCE=cpu" in reason


def test_device_selection_auto_matches_cuda_state() -> None:
    info = get_runtime_device_info("auto")
    if torch.cuda.is_available() and torch.cuda.device_count() > 0:
        assert info.cuda_available is True
        assert info.selected_device == "cuda:0"
    else:
        assert info.cuda_available is False
        assert info.selected_device == "cpu"


def test_pytorch_tensor_operation_on_selected_device() -> None:
    device_name, _ = select_inference_device("auto")
    device = torch.device(device_name)
    a = torch.tensor([1.0, 2.0, 3.0], device=device)
    b = torch.tensor([4.0, 5.0, 6.0], device=device)
    result = a + b
    assert result.device.type == device.type
    assert result.cpu().tolist() == [5.0, 7.0, 9.0]


def test_cors_allows_local_frontend_origin() -> None:
    with TestClient(app) as client:
        response = client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
