import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.auth import _registration_times, router
from app.core.config import Settings, get_settings
from app.services.customer_registration import (
    CustomerRegistrationError,
    register_customer,
)


def _client(*, limit: int = 5) -> TestClient:
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None,
        customer_registration_requests_per_hour=limit,
    )
    _registration_times.clear()
    return TestClient(app)


def test_registration_normalizes_gmail_and_name(monkeypatch) -> None:
    user_id = uuid4()
    registration = AsyncMock(
        return_value={
            "user_id": str(user_id),
            "email": "ana.perez@gmail.com",
            "full_name": "Ana Pérez",
            "role": "customer",
        }
    )
    monkeypatch.setattr("app.api.v1.auth.register_customer", registration)

    response = _client().post(
        "/api/v1/auth/register",
        json={
            "email": "  Ana.Perez@Gmail.com ",
            "password": "clave-segura-123",
            "fullName": " Ana   Pérez ",
        },
    )

    assert response.status_code == 201
    assert response.json()["data"] == {
        "userId": str(user_id),
        "email": "ana.perez@gmail.com",
        "fullName": "Ana Pérez",
        "role": "customer",
    }
    assert registration.await_args.kwargs["email"] == "ana.perez@gmail.com"
    assert registration.await_args.kwargs["full_name"] == "Ana Pérez"


def test_registration_rejects_non_gmail_before_calling_provider(monkeypatch) -> None:
    registration = AsyncMock()
    monkeypatch.setattr("app.api.v1.auth.register_customer", registration)

    response = _client().post(
        "/api/v1/auth/register",
        json={
            "email": "ana@outlook.com",
            "password": "clave-segura-123",
            "fullName": "Ana Pérez",
        },
    )

    assert response.status_code == 422
    assert "@gmail.com" in response.text
    registration.assert_not_awaited()


def test_registration_is_rate_limited_per_client(monkeypatch) -> None:
    user_id = uuid4()
    registration = AsyncMock(
        return_value={
            "user_id": str(user_id),
            "email": "ana@gmail.com",
            "full_name": "Ana Pérez",
            "role": "customer",
        }
    )
    monkeypatch.setattr("app.api.v1.auth.register_customer", registration)
    client = _client(limit=1)
    body = {
        "email": "ana@gmail.com",
        "password": "clave-segura-123",
        "fullName": "Ana Pérez",
    }

    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    response = client.post("/api/v1/auth/register", json=body)

    assert response.status_code == 429
    assert registration.await_count == 1


def test_register_customer_confirms_email_and_preserves_password_at_provider(monkeypatch) -> None:
    user_id = uuid4()

    class Response:
        status_code = 200

        def json(self):
            return {"id": str(user_id)}

    class Client:
        def __init__(self, *, timeout):
            assert timeout == 20

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, url, *, headers, json):
            assert url == "https://supabase.example/auth/v1/admin/users"
            assert headers["Authorization"] == "Bearer secret-for-test"
            assert json == {
                "email": "ana@gmail.com",
                "password": "clave-segura-123",
                "email_confirm": True,
                "user_metadata": {"full_name": "Ana Pérez"},
            }
            return Response()

    monkeypatch.setattr("app.services.customer_registration.httpx.AsyncClient", Client)
    result = asyncio.run(
        register_customer(
            email="ana@gmail.com",
            password="clave-segura-123",
            full_name="Ana Pérez",
            settings=Settings(
                _env_file=None,
                supabase_url="https://supabase.example",
                supabase_secret_key="secret-for-test",
            ),
        )
    )

    assert result == {
        "user_id": str(user_id),
        "email": "ana@gmail.com",
        "full_name": "Ana Pérez",
        "role": "customer",
    }
    assert "password" not in result


def test_register_customer_requires_server_secret() -> None:
    try:
        asyncio.run(
            register_customer(
                email="ana@gmail.com",
                password="clave-segura-123",
                full_name="Ana Pérez",
                settings=Settings(_env_file=None),
            )
        )
    except CustomerRegistrationError as error:
        assert error.status_code == 503
    else:
        raise AssertionError("Expected a registration configuration error")
