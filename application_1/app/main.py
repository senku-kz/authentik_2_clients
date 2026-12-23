from fastapi import FastAPI

from app.app2_client import get_from_app2
from app.auth import CurrentUser, Token

app = FastAPI(
    title="Application 1",
    description=(
        "Все endpoints требуют входа через authentik (провайдер app1): "
        "нажмите **Authorize**, введите client ID и secret, затем логин и пароль."
    ),
    swagger_ui_init_oauth={"scopes": "openid profile email"},
    responses={401: {"description": "Нет токена, или он выдан не провайдером app1"}},
)


@app.get("/hello", summary="Приветствие")
def hello(user: CurrentUser) -> dict:
    """Простейшая проверка, что вход в application 1 работает."""
    return {"message": "Hello world from application 1"}


@app.get("/animals", summary="Список животных")
def animals(user: CurrentUser) -> list[dict]:
    """Три объекта. Эти же данные application 2 получает через свой `/app1-data`."""
    return [
        {"id": 1, "name": "Barsik", "species": "cat"},
        {"id": 2, "name": "Sharik", "species": "dog"},
        {"id": 3, "name": "Kesha", "species": "parrot"},
    ]


@app.get("/me", summary="Содержимое моего токена")
def me(user: CurrentUser) -> dict:
    """Данные из токена. `iss` и `aud` показывают, какой провайдер и для кого его выдал."""
    return user


@app.get(
    "/app2-data",
    summary="⛔ Данные application 2 — запланированный отказ (502)",
    response_description="Возможен, только если провайдер app2 начнёт доверять провайдеру app1",
    responses={
        502: {
            "description": "**Ожидаемый ответ.** authentik отказался обменять токен",
            "content": {
                "application/json": {
                    "example": {
                        "detail": "authentik refused to exchange the app1 token "
                        "for an app2 token: invalid_grant"
                    }
                }
            },
        }
    },
)
def app2_data(user: CurrentUser, token: Token) -> dict:
    """**Этот endpoint должен завершаться ошибкой 502.** Он показывает, что доверие одностороннее.

    1. Бэкенд просит authentik обменять ваш токен app1 на токен app2.
    2. authentik отвечает `invalid_grant`: провайдер app2 не доверяет провайдеру app1.

    Запрос настоящий. Чтобы он заработал, добавьте провайдер app1 в
    *Federated OIDC Providers* провайдера app2.
    """
    return {
        "app2_user": get_from_app2("/me", token),
        "app2_cars": get_from_app2("/cars", token),
    }
