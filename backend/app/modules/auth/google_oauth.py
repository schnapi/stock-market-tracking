from urllib.parse import quote

from fastapi import Response
from fastapi.responses import RedirectResponse
from fastapi_users.authentication import AuthenticationBackend, BearerTransport
from httpx_oauth.clients.google import GoogleOAuth2
from httpx_oauth.exceptions import GetIdEmailError

from app.core.config import settings
from app.modules.auth.user_manager import get_jwt_strategy

GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class VerifiedGoogleOAuth2(GoogleOAuth2):
    async def get_id_email(self, token: str) -> tuple[str, str | None]:
        async with self.get_httpx_client() as client:
            response = await client.get(
                GOOGLE_USERINFO_URL,
                headers={
                    **self.request_headers,
                    "Authorization": f"Bearer {token}",
                },
            )
        if response.status_code >= 400:
            raise GetIdEmailError(response=response)

        profile = response.json()
        if not isinstance(profile, dict):
            return "", None

        user_id = profile.get("sub")
        email = profile.get("email")
        if (
            not isinstance(user_id, str)
            or not isinstance(email, str)
            or profile.get("email_verified") is not True
        ):
            return user_id if isinstance(user_id, str) else "", None

        return user_id, email


class GoogleRedirectTransport(BearerTransport):
    async def get_login_response(self, token: str) -> Response:
        callback_url = f"{settings.FRONTEND_HOST.rstrip('/')}/oauth/callback"
        return RedirectResponse(
            f"{callback_url}#access_token={quote(token, safe='')}",
            status_code=303,
        )


google_auth_backend = AuthenticationBackend(
    name="google",
    transport=GoogleRedirectTransport(
        tokenUrl=f"{settings.API_V1_STR}/login/access-token"
    ),
    get_strategy=get_jwt_strategy,
)

google_oauth_client = (
    VerifiedGoogleOAuth2(
        settings.GOOGLE_OAUTH_CLIENT_ID,
        settings.GOOGLE_OAUTH_CLIENT_SECRET,
        scopes=["openid", "email", "profile"],
    )
    if settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET
    else None
)
