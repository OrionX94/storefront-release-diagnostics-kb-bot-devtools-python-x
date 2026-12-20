import httpx
import pytest
from fastapi.testclient import TestClient
from openai import APIConnectionError, BadRequestError, InternalServerError

from storefront_kb import release_diagnostics


@pytest.mark.parametrize("status", [400, 500, None])
def test_embedding_errors_become_http_responses(monkeypatch, status):
    request = httpx.Request("POST", "https://api.infrai.cc/v1/embeddings")
    if status is None:
        error = APIConnectionError(request=request)
    else:
        error_class = BadRequestError if status == 400 else InternalServerError
        error = error_class(
            "Embedding rejected",
            response=httpx.Response(status, request=request),
            body={"code": "embedding_rejected"},
        )

    class Gateway:
        def diagnose(self, query):
            raise error

    monkeypatch.setattr(release_diagnostics, "InfraiGateway", Gateway)
    response = TestClient(release_diagnostics.app).post(
        "/diagnose/build",
        json={
            "storefront": "test",
            "release_id": "test-release",
            "summary": "Payment authorization failed",
            "failing_step": "payment authorization",
        },
    )
    assert response.status_code == (400 if status == 400 else 502)
    assert response.json()["detail"]["code"] == (
        "embedding_error" if status is None else "embedding_rejected"
    )
