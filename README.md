# Два клиента authentik: настройка

Два FastAPI-приложения входят через authentik, у каждого **свой провайдер**, пользователь общий.
Application 2 со своего бэкенда получает данные application 1 от имени этого пользователя.

| Что | Адрес |
|---|---|
| Application 1 | http://localhost:8001/docs |
| Application 2 | http://localhost:8002/docs |
| Админка authentik 2025.2.4 | http://localhost:9000/if/admin/ |

## Быстрый запуск: всё настроится само

```bash
make project-up
```

Остановить всё: `make project-down`, данные authentik сохранятся. По отдельности:
`make authentik up`, `make app1 up`, `make app2 up` и так же с `down`.

Провайдеры, приложения и пользователя создаёт blueprint `authentik/blueprints/two-clients.yaml`.
Логины, пароли и секреты лежат в `authentik/.env`, админ — `akadmin`.
Дальше можно сразу перейти к [проверке](#проверка).

Остальная часть README объясняет, как настроить то же самое руками.

## Ручная настройка

Чтобы пройти её с нуля, blueprint нужно отключить **до первого запуска** на пустой базе: в
`authentik/blueprints/two-clients.yaml` поставьте `blueprints.goauthentik.io/instantiate: "false"`.
Если база уже создана, все объекты в ней есть, и шаги ниже подойдут, чтобы сверить настройки.

Войдите в админку как `akadmin`. Начинаем с application 2: провайдер app1 будет на него ссылаться.

### Шаг 1. Application 2

**Applications → Applications → Create with Provider.**

1. **Application.** Name: `Application 2`, Slug: `app2`. Slug важен: он входит в `iss` токена.
2. **Choose A Provider.** OAuth2/OpenID Provider.
3. **Configure Provider.** Заполните поля:

   | Поле | Значение |
   |---|---|
   | Name | `Provider app2` |
   | Authorization flow | `default-provider-authorization-implicit-consent` |
   | Client type | Confidential |
   | Client ID | `app2-client` |
   | Client Secret | `APP2_CLIENT_SECRET` из `authentik/.env` |
   | Redirect URIs/Origins | Strict, `http://localhost:8002/docs/oauth2-redirect` |

4. **Configure Bindings.** Пропустите: без привязок приложение доступно всем пользователям.
5. **Review and Submit Application.** Сохраните.

### Шаг 2. Application 1

То же самое, но с другими значениями и одной дополнительной настройкой.

1. **Application.** Name: `Application 1`, Slug: `app1`.
2. **Choose A Provider.** OAuth2/OpenID Provider.
3. **Configure Provider.** Заполните поля:

   | Поле | Значение |
   |---|---|
   | Name | `Provider app1` |
   | Authorization flow | `default-provider-authorization-implicit-consent` |
   | Client type | Confidential |
   | Client ID | `app1-client` |
   | Client Secret | `APP1_CLIENT_SECRET` из `authentik/.env` |
   | Redirect URIs/Origins | Strict, `http://localhost:8001/docs/oauth2-redirect` |
   | **Federated OIDC Providers** | **`Provider app2`** |

   Последнее поле находится в разделе **Machine-to-Machine authentication settings**: перенесите
   `Provider app2` из Available Providers в Selected Providers.
4. **Configure Bindings.** Пропустите.
5. **Review and Submit Application.** Сохраните.

> **Federated OIDC Providers — главная настройка.** Она разрешает обменять токен app2 на токен
> app1. У `Provider app2` это поле остаётся пустым, поэтому обратный обмен невозможен.

### Поля, которые authentik заполняет сам

Менять их не нужно, но у обоих провайдеров должно быть так:

| Поле | Значение | Зачем |
|---|---|---|
| Signing Key | `authentik Self-signed Certificate` | Без ключа токен подписывается секретом, и приложения его не примут |
| Scopes | `openid`, `email`, `profile` | Из `profile` берётся имя пользователя |
| Issuer mode | Each provider has a different issuer | Приложения проверяют `iss` со своим slug |
| Include claims in id_token | включено | |
| Invalidation flow | `default-provider-invalidation-flow` | |

### Шаг 3. Пользователь

1. **Directory → Users → Create.** Username: `demo`, остальное по желанию.
2. Откройте пользователя и задайте пароль: **Set password**.

### Шаг 4. App password (только для `test.http`)

Для Swagger этот шаг не нужен. Без браузера authentik не принимает обычный пароль.

1. **Directory → Tokens and App passwords → Create.**
2. User: `demo`, Intent: **App password**. Переключатель **Expiring** выключите, иначе токен скоро истечёт.
3. Скопируйте значение созданного токена в `DEMO_APP_PASSWORD` в `authentik/.env`.

### Что указано на стороне приложений

Client ID и slug должны совпадать с `docker-compose.yml` приложений:

| Переменная | application 1 | application 2 |
|---|---|---|
| `AUTHENTIK_APP_SLUG` | `app1` | `app2` |
| `AUTHENTIK_CLIENT_ID` | `app1-client` | `app2-client` |
| Client ID второго приложения | `APP2_CLIENT_ID=app2-client` | `APP1_CLIENT_ID=app1-client` |
| `AUTHENTIK_PUBLIC_URL` (адрес для браузера, входит в `iss`) | `http://localhost:9000` | `http://localhost:9000` |
| `AUTHENTIK_INTERNAL_URL` (адрес для бэкенда) | `http://host.docker.internal:9000` | `http://host.docker.internal:9000` |

Client Secret приложениям не нужен: его вводят в Swagger.

## Проверка

1. Откройте Swagger приложения и нажмите **Authorize**.
2. Введите client ID и secret этого приложения, затем логин и пароль `demo`.
   Во втором приложении пароль не спросят: сессия authentik общая.
3. Вызовите endpoints:

| Запрос | Ожидаемый ответ |
|---|---|
| app2 `/app1-data` | `200`, данные application 1 |
| app1 `/app2-data` | `502`, `invalid_grant` — запланированный отказ |
| Остальные endpoints с токеном | `200` |
| Любой endpoint без токена | `401` |

Те же проверки собраны в `test.http` для расширения REST Client.

## Если не работает

| Симптом | Что проверить |
|---|---|
| authentik пишет про Redirect URI | Адрес в провайдере должен совпадать полностью, включая порт |
| `401 Invalid issuer` | Токен от другого приложения, либо slug не совпадает с `AUTHENTIK_APP_SLUG` |
| `401 Audience doesn't match` | Client ID не совпадает с `AUTHENTIK_CLIENT_ID` |
| `/app1-data` отвечает `invalid_grant` | В `Provider app1` не выбран `Provider app2` в Federated OIDC Providers |
| Правки в админке пропали | Их перезаписал blueprint: меняйте `two-clients.yaml` |

Начать с пустой базы (**удалит всё, что настроено в authentik**):

```bash
docker compose --project-directory authentik down -v
make authentik up
```

Почему токен приходится обменивать, описано в [CLAUDE.md](CLAUDE.md).
