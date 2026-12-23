"""Calls to application 1 on behalf of the user."""

import os

import httpx
from fastapi import HTTPException, status

from app.auth import AUTHENTIK_HEADERS, INTERNAL_URL

# localhost is only the default for running outside Docker.
# In Docker, docker-compose.yml sets host.docker.internal (the Docker host).
APP1_URL = os.getenv("APP1_URL", "http://localhost:8001")
APP1_CLIENT_ID = os.getenv("APP1_CLIENT_ID", "app1-client")


def exchange_token(app2_token: str) -> str:
    """Exchange the user's app2 token for an app1 token of the same user.

    App1 rejects app2 tokens (different `iss` and `aud`). authentik allows the exchange
    because provider app1 lists provider app2 in `jwt_federation_providers`.
    """
    response = httpx.post(
        f"{INTERNAL_URL}/application/o/token/",
        headers=AUTHENTIK_HEADERS,
        data={
            "grant_type": "client_credentials",
            "client_id": APP1_CLIENT_ID,
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": app2_token,
            "scope": "openid profile email",
        },
    )
    if response.status_code == status.HTTP_400_BAD_REQUEST:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"authentik refused to exchange the app2 token for an app1 token: "
            f"{response.json().get('error')}",
        )
    response.raise_for_status()
    return response.json()["access_token"]


def get_from_app1(path: str, app2_token: str):
    try:
        response = httpx.get(
            f"{APP1_URL}{path}",
            headers={"Authorization": f"Bearer {exchange_token(app2_token)}"},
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
