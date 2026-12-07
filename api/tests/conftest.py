"""Shared fixtures. Integration tests run against a real PostgreSQL test database
that pytest-django creates (and migrates) once per session."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User

PASSWORD = "door-list-2026"


@pytest.fixture
def make_user(db: None) -> Callable[..., User]:
    counter = {"n": 0}

    def factory(name: str | None = None, email: str | None = None) -> User:
        counter["n"] += 1
        n = counter["n"]
        return User.objects.create_user(
            email=email or f"user{n}@example.test",
            password=PASSWORD,
            display_name=name or f"User {n}",
        )

    return factory


def client_for(user: User | None = None) -> APIClient:
    client = APIClient()
    if user is not None:
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def anon() -> APIClient:
    return APIClient()


@pytest.fixture
def host(make_user: Callable[..., User]) -> User:
    return make_user("Hana Host", "hana@example.test")


@pytest.fixture
def host_client(host: User) -> APIClient:
    return client_for(host)


def iso(dt: datetime) -> str:
    return dt.isoformat()


def event_payload(**overrides: Any) -> dict[str, Any]:
    start = timezone.now() + timedelta(days=3)
    payload: dict[str, Any] = {
        "title": "Rooftop Film Night",
        "description": "Bring a blanket.",
        "venue": "Level 9 Rooftop, Bangsar",
        "startsAt": iso(start),
        "endsAt": iso(start + timedelta(hours=3)),
        "timezone": "Asia/Kuala_Lumpur",
        "capacity": 10,
        "maxPlusOnes": 2,
        "visibility": "public",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def make_event(host_client: APIClient) -> Callable[..., dict[str, Any]]:
    def factory(client: APIClient | None = None, **overrides: Any) -> dict[str, Any]:
        response = (client or host_client).post(
            "/api/v1/events", event_payload(**overrides), format="json"
        )
        assert response.status_code == 201, response.json()
        return response.json()

    return factory


@pytest.fixture
def make_guest(make_user: Callable[..., User]) -> Callable[..., tuple[User, APIClient]]:
    def factory(name: str | None = None) -> tuple[User, APIClient]:
        user = make_user(name)
        return user, client_for(user)

    return factory


def rsvp(client: APIClient, event_id: str, plus_ones: int = 0, note: str = "") -> Any:
    return client.post(
        f"/api/v1/events/{event_id}/rsvp", {"plusOnes": plus_ones, "note": note}, format="json"
    )
