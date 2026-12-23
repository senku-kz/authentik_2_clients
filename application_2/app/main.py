from fastapi import FastAPI

from app.app1_client import get_from_app1
from app.auth import CurrentUser, Token

app = FastAPI(
    title="Application 2",
    description=(
        "Все endpoints требуют входа через authentik (провайдер app2): "
        "нажмите **Authorize**, введите client ID и secret, затем логин и пароль."
    ),
    swagger_ui_init_oauth={"scopes": "openid profile email"},
    responses={401: {"description": "Нет токена, или он выдан не провайдером app2"}},
)


@app.get("/hello", summary="Приветствие")
def hello(user: CurrentUser) -> dict:
    """Простейшая проверка, что вход в application 2 работает."""
    return {"message": "Hello world from application 2"}


@app.get("/cars", summary="Список машин")
def cars(user: CurrentUser) -> list[dict]:
    """Собственные данные application 2."""
    return [
        {"id": 1, "brand": "Toyota"},
        {"id": 2, "brand": "BMW"},
        {"id": 3, "brand": "Kia"},
    ]


@app.get("/me", summary="Содержимое моего токена")
def me(user: CurrentUser) -> dict:
    """Данные из токена. `iss` и `aud` показывают, какой провайдер и для кого его выдал."""
    return user


@app.get(
    "/app1-data",
    summary="✅ Данные application 1 от моего имени",
    responses={502: {"description": "application 1 или authentik недоступны либо отказали"}},
)
def app1_data(user: CurrentUser, token: Token) -> dict:
    """**Должен завершаться успешно (200).** Запрос в application 1 делает бэкенд, а не браузер.

    1. Бэкенд обменивает в authentik ваш токен app2 на токен app1.
    2. С новым токеном вызывает `/me` и `/animals` в application 1.

    Обмен разрешён, потому что провайдер app1 доверяет провайдеру app2.
    В `app1_user` видно: пользователь тот же, а `iss` и `aud` уже от app1.
    """
    return {
        "app1_user": get_from_app1("/me", token),
        "app1_animals": get_from_app1("/animals", token),
    }
