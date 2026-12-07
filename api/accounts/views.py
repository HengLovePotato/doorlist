"""Sign-up, sign-in, token refresh and the current user."""

from typing import Any

from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from accounts.serializers import (
    AccessTokenSerializer,
    LoginSerializer,
    RefreshSerializer,
    SignupSerializer,
    TokenPairSerializer,
    UserSerializer,
)
from config.errors import ApiError
from config.openapi import ERRORS


def _token_pair(user: User) -> dict[str, Any]:
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": UserSerializer(user).data,
    }


class SignupView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()
    throttle_scope = "auth"

    @extend_schema(
        tags=["auth"],
        summary="Create an account",
        request=SignupSerializer,
        responses={201: TokenPairSerializer, **ERRORS},
        auth=[],
    )
    def post(self, request: Request) -> Response:
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = User.objects.create_user(
            email=data["email"], password=data["password"], display_name=data["displayName"]
        )
        return Response(_token_pair(user), status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()
    throttle_scope = "auth"

    @extend_schema(
        tags=["auth"],
        summary="Sign in with email and password",
        request=LoginSerializer,
        responses={200: TokenPairSerializer, **ERRORS},
        auth=[],
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request,
            email=serializer.validated_data["email"].strip().lower(),
            password=serializer.validated_data["password"],
        )
        if user is None or not isinstance(user, User):
            raise ApiError(
                "invalid_credentials",
                "Email or password is incorrect.",
                status.HTTP_401_UNAUTHORIZED,
            )
        return Response(_token_pair(user))


class RefreshView(APIView):
    permission_classes = (AllowAny,)
    authentication_classes = ()
    throttle_scope = "auth"

    @extend_schema(
        tags=["auth"],
        summary="Exchange a refresh token for a new token pair",
        request=RefreshSerializer,
        responses={200: AccessTokenSerializer, **ERRORS},
        auth=[],
    )
    def post(self, request: Request) -> Response:
        serializer = TokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise ApiError(
                "invalid_token",
                "Refresh token is invalid or expired.",
                status.HTTP_401_UNAUTHORIZED,
            ) from exc
        return Response(serializer.validated_data)


class MeView(APIView):
    @extend_schema(
        tags=["auth"], summary="The signed-in user", responses={200: UserSerializer, **ERRORS}
    )
    def get(self, request: Request) -> Response:
        user = request.user
        assert isinstance(user, User)  # noqa: S101 - guaranteed by IsAuthenticated
        return Response(UserSerializer(user).data)
