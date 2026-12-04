import httpx
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import APIException, NotAuthenticated, PermissionDenied
from rest_framework.request import Request

_USER_CACHE_ATTR = "_auth_user"


class BearerAuthentication(BaseAuthentication):
    def authenticate(self, request: Request):
        return None

    def authenticate_header(self, request: Request) -> str:
        return "Bearer"


async def get_current_user(request: Request) -> dict:
    cached = getattr(request, _USER_CACHE_ATTR, None)
    if cached is not None:
        return cached

    authorization = request.headers.get("Authorization")
    if authorization is None:
        raise NotAuthenticated()

    try:
        async with httpx.AsyncClient(base_url=settings.AUTH_URL, timeout=5.0) as client:
            response = await client.post(
                "/auth/verify", headers={"Authorization": authorization}
            )
    except httpx.ConnectError as exc:
        raise APIException(detail="Auth service is unavailable") from exc

    if response.status_code == 401:
        raise NotAuthenticated()
    if response.status_code == 403:
        raise PermissionDenied()

    user = response.json()
    setattr(request, _USER_CACHE_ATTR, user)
    return user


async def get_user_id(request: Request) -> int:
    user = await get_current_user(request)
    return int(user["id"])


async def get_tg_id(request: Request) -> int | None:
    user = await get_current_user(request)
    value = user.get("tg_id")
    if value is None:
        return None
    return int(value)
