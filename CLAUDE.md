# Два клиента authentik

## Цель

Учебный эксперимент: настроить authentik так, чтобы два независимых приложения с **разными
провайдерами** пускали одного и того же пользователя, а application 2 могло со своего бэкенда
получить данные application 1 от имени этого пользователя.

## Требования

- Python через pyenv, версия — максимальная на компьютере: 3.14.4 (`.python-version`).
- У каждого приложения свой FastAPI-проект, свой `.venv` и свой Docker Compose.
- Все endpoints закрыты. В Swagger: client ID и secret → логин и пароль пользователя → доступ.
- application 1: `/hello`, `/animals`, `/me` и `/app2-data` — демонстрация, что обратный обмен
  невозможен (ожидаемый ответ — 502).
- application 2: `/hello`, `/cars`, `/me` и `/app1-data` (запрос с бэкенда в application 1).
- authentik — версия начала 2025 года: **2025.2.4**. Ей нужен Redis.
- Запуск и остановка только через Makefile.

## Структура

| Папка | Что внутри | Адрес |
|---|---|---|
| `application_1/` | FastAPI, slug `app1`; попытка обратного обмена в `app/app2_client.py` | http://localhost:8001/docs |
| `application_2/` | FastAPI, slug `app2`; обмен токена в `app/app1_client.py` | http://localhost:8002/docs |
| `authentik/` | Compose и `blueprints/two-clients.yaml` | http://localhost:9000/if/admin/ |

`app/auth.py` в приложениях намеренно продублирован: это отдельные проекты.

## Команды

```bash
make project-up      # всё сразу; make project-down — остановить всё
make authentik up    # также down, logs; при первом запуске создаёт authentik/.env
make app1 up         # также down, logs; можно писать и make app1-up
make app2 up
make venv            # локальные .venv для IDE
```

`down` сохраняет данные authentik в томах. После первого запуска blueprint применяется
ещё несколько секунд: до этого провайдеров в authentik нет.

Client ID, секреты, логины и пароли лежат в `authentik/.env` (образец — `.env.example`).
Они только для локальной разработки. Client ID также прописаны в `docker-compose.yml` приложений.

## test.http

Все запросы для расширения REST Client в VS Code. Сначала выполнить `Login to app1` и
`Login to app2`: остальные запросы берут токен из их ответа. Ожидаемые отказы подписаны.
Секреты берутся из `.env` в корне — это ссылка на `authentik/.env`, её создаёт `make authentik up`.

Браузера здесь нет, поэтому токен запрашивается через `grant_type=password`. authentik принимает
в нём только **app password** (`DEMO_APP_PASSWORD`), а не обычный пароль пользователя.

## Проблема и решение

Токен authentik привязан к провайдеру: у токена app2 `iss` = `.../application/o/app2/` и
`aud` = `app2-client`. Поэтому app1 отвечает на него `401 Invalid issuer`, и это правильно.

Решение — обмен токена:

1. Пользователь входит в app2 и получает токен app2.
2. Бэкенд app2 отправляет его на `/application/o/token/`: `grant_type=client_credentials`,
   `client_id=app1-client`, `client_assertion_type=...:jwt-bearer`, `client_assertion=<токен app2>`.
3. authentik выдаёт токен app1 **на того же пользователя** (`sub` совпадает).
4. app2 вызывает app1 с новым токеном.

Обмен разрешён, потому что у провайдера app1 в `jwt_federation_providers` указан провайдер app2.
Доверие одностороннее. `/app2-data` в app1 делает настоящий обратный запрос, authentik отвечает
`400 invalid_grant`, а app1 возвращает 502 с этим текстом. Код не виноват: если добавить провайдер
app1 в Federated OIDC Providers провайдера app2, тот же endpoint вернёт 200 (проверено).
Секрет app1 для обмена не нужен, так что любой, у кого есть токен app2, может получить токен app1.

Альтернатива — разрешить app1 принимать `iss` и `aud` от app2. Не выбрана: тогда app1 должно
знать обо всех чужих клиентах, а политики доступа app1 в authentik не проверяются.

Пошаговая настройка в админке — в [README.md](README.md).

## Подводные камни

- **`iss` зависит от заголовка Host.** Браузер ходит на `localhost:9000`, контейнеры — на
  `host.docker.internal:9000`. Бэкенды шлют `Host: localhost:9000`, иначе `iss` не совпадёт.
- **localhost в контейнере — это сам контейнер.** Поэтому адреса для запросов между контейнерами
  в `docker-compose.yml` заданы через `host.docker.internal` (хост Docker). `AUTHENTIK_PUBLIC_URL`
  остаётся `localhost:9000`: его открывает браузер, и он же записан в `iss`.
- **502 в `/app2-data` — запланированный отказ**, а не сетевая ошибка (см. описание в Swagger).
- **SSO.** После входа в app1 app2 не спросит логин и пароль: сессия authentik общая.
  Logout в Swagger её не завершает. Для другого пользователя — приватное окно.
- **Redirect URI** задаёт и CORS: без него Swagger не сможет получить токен.
- **`AUTHENTIK_BOOTSTRAP_*`** читаются только при первом запуске на пустой базе.
- **Blueprint перезаписывает** описанные в нём поля, включая пароль `demo`. Постоянные
  изменения вносить в него, а не в админку.
