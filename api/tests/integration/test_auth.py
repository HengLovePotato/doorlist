from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from accounts.models import User
from tests.conftest import PASSWORD, client_for

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_signup_returns_tokens_and_user(anon: APIClient) -> None:
    response = anon.post(
        "/api/v1/auth/signup",
        {"email": "Aisha@Example.test", "displayName": "Aisha", "password": "tiramisu-42"},
        format="json",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["access"]
    assert body["refresh"]
    assert body["user"]["email"] == "aisha@example.test"
    assert body["user"]["displayName"] == "Aisha"
    assert "password" not in body["user"]


def test_signup_rejects_duplicate_email_case_insensitively(
    anon: APIClient, make_user: Callable[..., User]
) -> None:
    make_user(email="dup@example.test")
    response = anon.post(
        "/api/v1/auth/signup",
        {"email": "DUP@example.test", "displayName": "Dup", "password": "tiramisu-42"},
        format="json",
    )
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "email" in error["fields"]


@pytest.mark.parametrize("password", ["short", "password1", "12345678901"])
def test_signup_rejects_weak_passwords(anon: APIClient, password: str) -> None:
    response = anon.post(
        "/api/v1/auth/signup",
        {"email": "weak@example.test", "displayName": "Weak", "password": password},
        format="json",
    )
    assert response.status_code == 400
    assert "password" in response.json()["error"]["fields"]


def test_login_with_correct_and_wrong_password(
    anon: APIClient, make_user: Callable[..., User]
) -> None:
    make_user(email="sam@example.test")
    ok = anon.post(
        "/api/v1/auth/login", {"email": " SAM@example.test", "password": PASSWORD}, format="json"
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "sam@example.test"

    bad = anon.post(
        "/api/v1/auth/login", {"email": "sam@example.test", "password": "nope-nope"}, format="json"
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"


def test_me_requires_a_valid_token(anon: APIClient, make_user: Callable[..., User]) -> None:
    missing = anon.get("/api/v1/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "unauthenticated"

    anon.credentials(HTTP_AUTHORIZATION="Bearer not-a-jwt")
    invalid = anon.get("/api/v1/me")
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "invalid_token"

    user = make_user("Mei")
    me = client_for(user).get("/api/v1/me")
    assert me.status_code == 200
    assert me.json()["displayName"] == "Mei"


def test_refresh_rotates_tokens(anon: APIClient, make_user: Callable[..., User]) -> None:
    make_user(email="rot@example.test")
    login = anon.post(
        "/api/v1/auth/login", {"email": "rot@example.test", "password": PASSWORD}, format="json"
    ).json()
    refreshed = anon.post("/api/v1/auth/refresh", {"refresh": login["refresh"]}, format="json")
    assert refreshed.status_code == 200
    assert refreshed.json()["access"]
    assert refreshed.json()["refresh"]

    bad = anon.post("/api/v1/auth/refresh", {"refresh": "garbage"}, format="json")
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_token"


def test_health_probes(anon: APIClient) -> None:
    assert anon.get("/healthz").json() == {"status": "ok"}
    assert anon.get("/readyz").json() == {"status": "ready"}
