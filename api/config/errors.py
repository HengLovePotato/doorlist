"""One error envelope for the whole API.

Every non-2xx response looks like::

    {"error": {"code": "waitlist_full", "message": "...", "fields": {...}, ...extra}}

`code` is stable and machine-readable; `message` is for humans; `fields` only
appears on validation errors.
"""

from typing import Any

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class ApiError(Exception):
    """A business-rule failure with a stable error code."""

    status_code: int = status.HTTP_409_CONFLICT

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int | None = None,
        **extra: Any,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.extra = extra


def not_found(what: str = "Resource") -> ApiError:
    return ApiError("not_found", f"{what} not found.", status.HTTP_404_NOT_FOUND)


def forbidden(message: str = "You do not have permission to do that.") -> ApiError:
    return ApiError("forbidden", message, status.HTTP_403_FORBIDDEN)


def validation_failed(
    fields: dict[str, list[str]], message: str = "Some fields are invalid."
) -> ApiError:
    return ApiError("validation_error", message, status.HTTP_400_BAD_REQUEST, fields=fields)


def _flatten(detail: Any) -> Any:
    """Turn DRF's nested ErrorDetail structures into plain strings and lists."""
    if isinstance(detail, dict):
        return {key: _flatten(value) for key, value in detail.items()}
    if isinstance(detail, list):
        return [
            str(item) if not isinstance(item, (dict, list)) else _flatten(item) for item in detail
        ]
    return [str(detail)]


_CODES: dict[type[exceptions.APIException], str] = {
    exceptions.NotAuthenticated: "unauthenticated",
    exceptions.AuthenticationFailed: "invalid_token",
    exceptions.PermissionDenied: "forbidden",
    exceptions.NotFound: "not_found",
    exceptions.MethodNotAllowed: "method_not_allowed",
    exceptions.ParseError: "bad_request",
    exceptions.UnsupportedMediaType: "unsupported_media_type",
    exceptions.Throttled: "rate_limited",
}


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, ApiError):
        body: dict[str, Any] = {"code": exc.code, "message": exc.message, **exc.extra}
        return Response({"error": body}, status=exc.status_code)

    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # Unexpected error: let Django log it and return a 500.

    if isinstance(exc, exceptions.ValidationError):
        fields = _flatten(exc.detail)
        if not isinstance(fields, dict):
            fields = {"non_field_errors": fields}
        response.data = {
            "error": {
                "code": "validation_error",
                "message": "Some fields are invalid.",
                "fields": fields,
            }
        }
        return response

    code = "error"
    for exc_type, mapped in _CODES.items():
        if isinstance(exc, exc_type):
            code = mapped
            break
    if getattr(exc, "default_code", None) == "token_not_valid":
        code = "invalid_token"
    detail = exc.detail if isinstance(exc, exceptions.APIException) else str(exc)
    message = detail if isinstance(detail, str) else "Request failed."
    detail_map: Any = detail
    if isinstance(detail_map, dict) and "detail" in detail_map:
        message = str(detail_map["detail"])
    response.data = {"error": {"code": code, "message": str(message)}}
    return response
