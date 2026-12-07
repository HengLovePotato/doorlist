"""The OpenAPI document is generated from the code; keep it complete and in sync."""

from pathlib import Path

import pytest
import yaml
from django.urls import URLPattern, URLResolver, get_resolver
from drf_spectacular.generators import SchemaGenerator

DOCS_SPEC = Path(__file__).resolve().parents[3] / "docs" / "openapi.yaml"


def _api_routes() -> set[str]:
    routes: set[str] = set()

    def walk(patterns: list[URLPattern | URLResolver], prefix: str) -> None:
        for pattern in patterns:
            route = prefix + str(pattern.pattern)
            if isinstance(pattern, URLResolver):
                walk(pattern.url_patterns, route)
            elif route.startswith("api/v1/") and "openapi" not in route:
                routes.add(route)

    walk(get_resolver().url_patterns, "")
    return routes


def _to_openapi(route: str) -> str:
    out = "/" + route
    for converter in ("uuid:", "str:"):
        out = out.replace("<" + converter, "{")
    return out.replace(">", "}")


@pytest.fixture(scope="module")
def schema() -> dict:
    return SchemaGenerator().get_schema(request=None, public=True)


def test_every_api_route_is_documented(schema: dict) -> None:
    documented = set(schema["paths"])
    expected = {_to_openapi(r) for r in _api_routes()}
    assert expected, "no routes found"
    assert expected == documented


def test_every_operation_documents_the_error_envelope(schema: dict) -> None:
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if path.startswith("/api/v1/auth/"):
                continue
            assert "401" in operation["responses"], f"{method.upper()} {path} misses 401"


def test_committed_spec_matches_the_code(schema: dict) -> None:
    if not DOCS_SPEC.exists():
        pytest.skip("docs/openapi.yaml not generated yet")
    committed = yaml.safe_load(DOCS_SPEC.read_text())
    assert committed["paths"].keys() == schema["paths"].keys(), (
        "docs/openapi.yaml is stale: run `make openapi`"
    )
    assert committed["info"]["version"] == schema["info"]["version"]
