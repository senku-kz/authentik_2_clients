"""Swagger login through authentik and verification of its access tokens."""

import os
from typing import Annotated
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2AuthorizationCodeBearer

# PUBLIC_URL is what the browser uses, and therefore what authentik puts into `iss`.
# INTERNAL_URL is how this backend reaches authentik (differs inside Docker).
PUBLIC_URL = os.getenv("AUTHENTIK_PUBLIC_URL", "http://localhost:9000")
INTERNAL_URL = os.getenv("AUTHENTIK_INTERNAL_URL", PUBLIC_URL)
APP_SLUG = os.getenv("AUTHENTIK_APP_SLUG", "app2")
CLIENT_ID = os.getenv("AUTHENTIK_CLIENT_ID", "app2-client")

ISSUER = f"{PUBLIC_URL}/application/o/{APP_SLUG}/"
# authentik builds URLs from the Host header, so always present the public one.
AUTHENTIK_HEADERS = {"Host": urlsplit(PUBLIC_URL).netloc}

oauth2_scheme = OAuth2AuthorizationCodeBearer(
    authorizationUrl=f"{PUBLIC_URL}/application/o/authorize/",
    tokenUrl=f"{PUBLIC_URL}/application/o/token/",
    scopes={"openid": "OpenID", "profile": "Username", "email": "Email"},
)
jwks = jwt.PyJWKClient(
    f"{INTERNAL_URL}/application/o/{APP_SLUG}/jwks/", headers=AUTHENTIK_HEADERS
)

Token = Annotated[str, Depends(oauth2_scheme)]


def get_current_user(token: Token) -> dict:
    try:
        return jwt.decode(
            token,
            jwks.get_signing_key_from_jwt(token).key,
            algorithms=["RS256"],
            audience=CLIENT_ID,
            issuer=ISSUER,
        )
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "authentik is unavailable"
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            f"Invalid token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


CurrentUser = Annotated[dict, Depends(get_current_user)]
