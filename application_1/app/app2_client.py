"""Calls to application 2 on behalf of the user."""

import os

import httpx
from fastapi import HTTPException, status

from app.auth import AUTHENTIK_HEADERS, INTERNAL_URL

# localhost is only the default for running outside Docker.
# In Docker, docker-compose.yml sets host.docker.internal (the Docker host).
APP2_URL = os.getenv("APP2_URL", "http://localhost:8002")
APP2_CLIENT_ID = os.getenv("APP2_CLIENT_ID", "app2-client")


def exchange_token(app1_token: str) -> str:
    """Try to exchange the user's app1 token for an app2 token.

    authentik refuses with `invalid_grant`: provider app2 does not list provider app1
    in `jwt_federation_providers`. The trust is configured only in the other direction.
    """
    response = httpx.post(
        f"{INTERNAL_URL}/application/o/token/",
        headers=AUTHENTIK_HEADERS,
        data={
            "grant_type": "client_credentials",
            "client_id": APP2_CLIENT_ID,
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": app1_token,
            "scope": "openid profile email",
        },
    )
    if response.status_code == status.HTTP_400_BAD_REQUEST:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"authentik refused to exchange the app1 token for an app2 token: "
            f"{response.json().get('error')}",
        )
    response.raise_for_status()
    return response.json()["access_token"]


def get_from_app2(path: str, app1_token: str):
    try:
        response = httpx.get(
            f"{APP2_URL}{path}",
            headers={"Authorization": f"Bearer {exchange_token(app1_token)}"},
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"{exc.request.url} returned {exc.response.status_code}: {exc.response.text}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, f"{exc.request.url} is unavailable"
        ) from exc
    return response.json()
