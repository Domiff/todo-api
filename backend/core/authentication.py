from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTStatelessUserAuthentication
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import UntypedToken


class ExternalJWTAuthentication(JWTStatelessUserAuthentication):
    """JWT from an external issuer (no SimpleJWT token_type claim)."""

    def get_validated_token(self, raw_token: bytes):
        return UntypedToken(raw_token)


def _require_token(request: Request) -> None:
    if request.auth is None:
        raise AuthenticationFailed()


def get_user_id(request: Request) -> int:
    _require_token(request)
    try:
        return int(request.auth[api_settings.USER_ID_CLAIM])
    except (KeyError, TypeError, ValueError) as error:
        raise AuthenticationFailed(
            f"Token must contain integer {api_settings.USER_ID_CLAIM} claim."
        ) from error


def get_tg_id(request: Request) -> int | None:
    if request.auth is None:
        return None
    value = request.auth.get("tg_id")
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise AuthenticationFailed("Token tg_id claim must be an integer.") from error
