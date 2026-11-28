"""Customer registration and profile isolation against disposable local Supabase."""

import os
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import Settings
from app.main import create_app

DATABASE_URL = os.getenv("SUPABASE_TEST_DATABASE_URL")
SUPABASE_URL = os.getenv("SUPABASE_TEST_URL")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_TEST_PUBLISHABLE_KEY")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_TEST_SECRET_KEY")

pytestmark = pytest.mark.skipif(
    not all(
        (
            DATABASE_URL,
            SUPABASE_URL,
            SUPABASE_PUBLISHABLE_KEY,
            SUPABASE_SECRET_KEY,
        )
    ),
    reason="Set the four SUPABASE_TEST_* variables to test customer registration",
)


def _login(email: str, password: str) -> str:
    assert SUPABASE_URL is not None
    assert SUPABASE_PUBLISHABLE_KEY is not None
    response = httpx.post(
        f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
        headers={"apikey": SUPABASE_PUBLISHABLE_KEY},
        json={"email": email, "password": password},
        timeout=10,
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_two_gmail_registrations_create_confirmed_isolated_profiles() -> None:
    assert DATABASE_URL is not None
    assert SUPABASE_URL is not None
    assert SUPABASE_SECRET_KEY is not None

    settings = Settings(
        _env_file=None,
        environment="test",
        database_url=DATABASE_URL,
        supabase_url=SUPABASE_URL,
        supabase_secret_key=SUPABASE_SECRET_KEY,
    )
    client = TestClient(create_app(settings))
    nonce = uuid4().hex
    accounts = [
        (f"cliente.uno.{nonce}@gmail.com", f"Local-{uuid4().hex}!aA1", "Cliente Uno"),
        (f"cliente.dos.{nonce}@gmail.com", f"Local-{uuid4().hex}!aA1", "Cliente Dos"),
    ]
    profiles = []

    for email, password, full_name in accounts:
        registration = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "fullName": full_name},
        )
        assert registration.status_code == 201, registration.text

        token = _login(email, password)
        profile = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert profile.status_code == 200, profile.text
        profiles.append(profile.json()["data"])

        logout = httpx.post(
            f"{SUPABASE_URL}/auth/v1/logout",
            headers={
                "apikey": SUPABASE_PUBLISHABLE_KEY,
                "Authorization": f"Bearer {token}",
            },
            timeout=10,
        )
        assert logout.status_code == 204, logout.text

    assert profiles[0]["userId"] != profiles[1]["userId"]
    assert [profile["fullName"] for profile in profiles] == ["Cliente Uno", "Cliente Dos"]
    assert {profile["role"] for profile in profiles} == {"customer"}

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    select u.email, u.email_confirmed_at is not null,
                           u.encrypted_password is not null,
                           p.full_name, p.role::text
                    from auth.users u
                    join app.profiles p on p.user_id = u.id
                    where u.email = any(:emails)
                    order by u.email
                    """
                ),
                {"emails": [account[0] for account in accounts]},
            ).all()
    finally:
        engine.dispose()

    assert len(rows) == 2
    assert all(confirmed and encrypted for _, confirmed, encrypted, _, _ in rows)
    assert {row.full_name for row in rows} == {"Cliente Uno", "Cliente Dos"}
    assert {row.role for row in rows} == {"customer"}
