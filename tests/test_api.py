import json
from pathlib import Path
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

import pytest
from a2wsgi import ASGIMiddleware
from fastapi.testclient import TestClient

from backend.app.main import create_app, initialize_application_state
from backend.app.services import auth as auth_service_module
from backend.app.services.auth import AuthService


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "baseline.json"
BASELINES = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["cases"]
INPUT_KEYS = {
    "Temperature": "temperature",
    "Rainfall": "rainfall",
    "Humidity": "humidity",
    "pH": "ph",
    "Nitrogen": "nitrogen",
    "Phosphorus": "phosphorus",
    "Potassium": "potassium",
    "Fertilizer": "fertilizer",
    "Pesticide": "pesticide",
}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    codes = {}
    test_app = create_app(
        database_path=tmp_path_factory.mktemp("cropyield-api") / "users.sqlite3",
        verification_sender=lambda email, code: codes.__setitem__(email, code),
    )
    with TestClient(test_app) as test_client:
        email = "model-tests@example.test"
        test_client.post(
            "/api/auth/signup",
            json={
                "full_name": "Model Test User",
                "email": email,
                "password": "TestPassword123",
                "confirm_password": "TestPassword123",
                "terms_accepted": True,
            },
        )
        verified = test_client.post(
            "/api/auth/verify-email", json={"email": email, "code": codes[email]}
        )
        assert verified.status_code == 200
        yield test_client


def test_health_reports_loaded_model(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "model_loaded": True}


def test_wsgi_bridge_initializes_application_without_asgi_lifespan(tmp_path):
    test_app = create_app(database_path=tmp_path / "users.sqlite3")

    initialize_application_state(
        test_app,
        database_path=tmp_path / "users.sqlite3",
        model_runtime_factory=lambda: "loaded-runtime",
    )
    wsgi_app = ASGIMiddleware(test_app)
    environ = {}
    setup_testing_defaults(environ)
    environ["PATH_INFO"] = "/api/health"
    response_data = {}

    def start_response(status, headers, exc_info=None):
        response_data["status"] = status
        response_data["headers"] = headers

    body = b"".join(wsgi_app(environ, start_response))

    assert response_data["status"] == "200 OK"
    assert json.loads(body) == {"status": "ok", "model_loaded": True}


def test_verification_email_uses_resend_api_when_key_is_configured(
    monkeypatch, tmp_path
):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

    monkeypatch.setattr(auth_service_module.config, "RESEND_API_KEY", "test-api-key")
    monkeypatch.setattr(
        auth_service_module.config, "SMTP_SENDER", "CropYield <verified@example.com>"
    )
    service = AuthService(database_path=tmp_path / "users.sqlite3")

    with patch(
        "backend.app.services.auth.urllib.request.urlopen", return_value=Response()
    ) as urlopen:
        service._send_verification("farmer@example.com", "123456")

    request = urlopen.call_args.args[0]
    assert request.full_url == "https://api.resend.com/emails"
    assert request.get_header("Authorization") == "Bearer test-api-key"
    assert json.loads(request.data) == {
        "from": "CropYield <verified@example.com>",
        "to": ["farmer@example.com"],
        "subject": "Your CropYield Predictor verification code",
        "text": (
            "Your CropYield Predictor verification code is 123456. "
            "It expires in 15 minutes."
        ),
    }


def test_frontend_is_served_by_the_same_app(client):
    page = client.get("/")
    stylesheet = client.get("/css/styles.css")
    favicon = client.get("/favicon.svg")
    assert page.status_code == 200
    assert "CropYield Predictor" in page.text
    assert stylesheet.status_code == 200
    assert "--green:" in stylesheet.text
    assert favicon.status_code == 200


def test_metadata_matches_saved_categories(client):
    response = client.get("/api/metadata")
    assert response.status_code == 200
    metadata = response.json()
    assert metadata["target"] == "Yield"
    assert metadata["target_unit"] == "kg/ha"
    assert len(metadata["region_options"]) == 309
    assert len(metadata["crop_options"]) == 21
    soil_field = next(field for field in metadata["input_fields"] if field["key"] == "soil_type")
    assert len(soil_field["options"]) == 6
    assert len(metadata["region_defaults"]) == 309
    assert metadata["decision_support"]["ranking_basis"] == "difference_vs_historical_mean_pct descending"


def test_valid_prediction_returns_all_crops_ranked_by_historical_improvement(client):
    baseline = BASELINES[0]
    response = client.post(
        "/api/predict",
        json={"region": baseline["input"]["region"]},
    )
    assert response.status_code == 200
    result = response.json()
    assert result["unit"] == "kg/ha"
    assert len(result["rankings"]) == 21
    assert result["recommended_crop"] == result["rankings"][0]["crop"]
    assert result["predicted_yield"] == result["rankings"][0]["predicted_yield"]
    assert result["ranking_basis"] in {
        "relative_improvement_vs_same_region_crop_historical_mean_pct",
        "predicted_yield_fallback_no_local_benchmark",
    }


def test_predictions_match_notebook_baselines_independent_of_new_ranking_order(client):
    for baseline in BASELINES:
        inputs = {
            api_key: baseline["input"][feature]
            for feature, api_key in INPUT_KEYS.items()
        }
        response = client.post(
            "/api/predict",
            json={"region": baseline["input"]["region"], "inputs": inputs},
        )
        assert response.status_code == 200
        result = response.json()
        actual = {row["crop"]: row for row in result["rankings"]}
        expected = {row["crop"]: row for row in baseline["predictions"]}
        assert set(actual) == set(expected)
        for crop, expected_row in expected.items():
            assert actual[crop]["predicted_yield"] == pytest.approx(
                expected_row["prediction"], rel=1e-7, abs=1e-6
            )
        scored = [
            row["difference_vs_historical_mean_pct"]
            for row in result["rankings"]
            if row["difference_vs_historical_mean_pct"] is not None
        ]
        assert scored == sorted(scored, reverse=True)


def test_invalid_region_is_rejected(client):
    response = client.post("/api/predict", json={"region": "Nile Delta / North Region"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_prediction_input"


def test_unknown_request_fields_are_rejected(client):
    response = client.post(
        "/api/predict",
        json={"region": BASELINES[0]["input"]["region"], "unexpected": 1},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_non_finite_input_is_rejected(client):
    response = client.post(
        "/api/predict",
        content=(
            '{"region": '
            + json.dumps(BASELINES[0]["input"]["region"])
            + ', "inputs": {"temperature": NaN}}'
        ),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_out_of_training_range_is_rejected(client):
    response = client.post(
        "/api/predict",
        json={
            "region": BASELINES[0]["input"]["region"],
            "inputs": {"temperature": 999},
        },
    )
    assert response.status_code == 422


def test_authentication_and_verification_flow(tmp_path_factory):
    codes = {}
    test_app = create_app(
        database_path=tmp_path_factory.mktemp("cropyield-auth") / "users.sqlite3",
        verification_sender=lambda email, code: codes.__setitem__(email, code),
    )
    with TestClient(test_app) as test_client:
        assert test_client.get("/api/auth/me").status_code == 401
        email = "nadia@example.test"
        payload = {
            "full_name": "Nadia Mansour",
            "email": email,
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
            "terms_accepted": True,
        }
        assert test_client.post("/api/auth/signup", json=payload).status_code == 201
        assert test_client.post(
            "/api/auth/login", json={"email": email, "password": payload["password"]}
        ).status_code == 403
        assert test_client.post(
            "/api/auth/verify-email", json={"email": email, "code": "000000"}
        ).status_code == 400
        verified = test_client.post(
            "/api/auth/verify-email", json={"email": email, "code": codes[email]}
        )
        assert verified.status_code == 200
        assert verified.json()["user"]["verified"] is True
        assert test_client.get("/api/auth/me").status_code == 200
        assert test_client.get("/api/metadata").status_code == 200
        assert test_client.post("/api/auth/logout").status_code == 200
        assert test_client.get("/api/auth/me").status_code == 401


def test_history_is_private_and_records_prediction(client):
    response = client.post("/api/predict", json={"region": BASELINES[0]["input"]["region"]})
    assert response.status_code == 200
    history = client.get("/api/history")
    assert history.status_code == 200
    payload = history.json()
    assert payload["total"] >= 1
    item = payload["items"][0]
    assert item["region"] == BASELINES[0]["input"]["region"]
    assert item["inputs"]["Temperature"] == BASELINES[0]["input"]["Temperature"]
    assert item["result"]["recommended_crop"] == response.json()["recommended_crop"]
    assert item["created_at"]


def test_free_predictions_are_unlimited_and_demo_upgrade(tmp_path_factory):
    codes = {}
    test_app = create_app(
        database_path=tmp_path_factory.mktemp("cropyield-quota") / "users.sqlite3",
        verification_sender=lambda email, code: codes.__setitem__(email, code),
    )
    with TestClient(test_app) as test_client:
        email = "quota@example.test"
        test_client.post(
            "/api/auth/signup",
            json={
                "full_name": "Quota User",
                "email": email,
                "password": "QuotaPassword123",
                "confirm_password": "QuotaPassword123",
                "terms_accepted": True,
            },
        )
        verified = test_client.post(
            "/api/auth/verify-email", json={"email": email, "code": codes[email]}
        )
        assert verified.status_code == 200
        request_body = {"region": BASELINES[0]["input"]["region"]}
        for _ in range(7):
            assert test_client.post("/api/predict", json=request_body).status_code == 200
        quota = test_client.get("/api/auth/me").json()["quota"]
        assert quota["limit"] is None
        assert quota["remaining"] is None
        assert quota["used"] == 7
        assert test_client.get("/api/history").json()["total"] == 7
        upgraded = test_client.post(
            "/api/billing/demo-upgrade", json={"payment_method": "mobile_wallet_demo"}
        )
        assert upgraded.status_code == 200
        assert upgraded.json()["payment_collected"] is False
        assert test_client.get("/api/auth/me").json()["quota"]["remaining"] is None
        assert test_client.post("/api/predict", json=request_body).status_code == 200
