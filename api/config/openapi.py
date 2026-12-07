"""Shared OpenAPI building blocks so every endpoint documents the error envelope."""

from typing import Any

from drf_spectacular.utils import OpenApiResponse, inline_serializer
from rest_framework import serializers

ErrorBody = inline_serializer(
    name="ErrorBody",
    fields={
        "code": serializers.CharField(help_text="Stable machine-readable error code."),
        "message": serializers.CharField(),
        "fields": serializers.DictField(
            child=serializers.ListField(child=serializers.CharField()),
            required=False,
            help_text="Per-field messages, only on validation_error.",
        ),
    },
)

ErrorEnvelope = inline_serializer(name="ErrorEnvelope", fields={"error": ErrorBody})

ERRORS: dict[int, Any] = {
    400: OpenApiResponse(ErrorEnvelope, description="Validation error"),
    401: OpenApiResponse(ErrorEnvelope, description="Missing or invalid token"),
    403: OpenApiResponse(ErrorEnvelope, description="Not allowed for your role"),
    404: OpenApiResponse(ErrorEnvelope, description="Not found"),
    409: OpenApiResponse(ErrorEnvelope, description="Business rule conflict"),
}
