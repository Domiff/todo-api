# ToDo API

A **Django REST API** for task management. Clients call it with a **Bearer JWT** issued by an external identity service (this repo does not
register users or issue tokens). Tasks have categories, deadlines, priorities and completion status.

## Features

- **Tasks**: full CRUD through a single viewset; each user sees only their own tasks.
- **Completion**: `complete` and `in-progress` actions toggle a task's status; `completed_at` records when it was completed.
- **Priorities**: every task has a priority: low, middle (default) or high.
- **Categories**: a predefined list (work, study, personal, home, shopping, health, finance, other); a task may have none.
- **Search**: full-text search over the user's tasks (title and body) with PostgreSQL `tsvector` and a GIN index.
- **Auth**: forwards `Authorization: Bearer …` to an external auth service (`POST /auth/verify`); user id and optional `tg_id` come from the verify response.
- **API docs**: OpenAPI schema and **Swagger UI** (drf-spectacular).
- **Task events**: every create, update or delete publishes an event with the full task to RabbitMQ;
  a Celery Beat job also publishes when a task's deadline has passed.
  [todo-bot](https://github.com/Domiff/todo-bot) notifies the owner in Telegram, and todo-ai indexes the task for AI search.
- **User events**: a separate worker consumes hard-delete events from [todo-auth](https://github.com/Domiff/todo-auth)
  and removes that user's tasks (`creator` = user id). Soft delete in todo-auth does not emit an event.

## Tech stack

| Layer          | Technologies                                                       |
|----------------|--------------------------------------------------------------------|
| API            | Django 6, Django REST Framework, async views (adrf), Daphne (ASGI) |
| Auth           | External auth service via httpx (`AUTH_URL` + `/auth/verify`)      |
| Database       | PostgreSQL (required: full-text search uses `tsvector`)            |
| Messaging      | RabbitMQ (aio-pika), Celery (worker + beat), events in CloudEvents 1.0 JSON format |
| Tooling        | uv, Ruff, pre-commit                                               |
| Infrastructure | Postgres, RabbitMQ, the Caddy reverse proxy and logging live in [todo-infrastructure](#infrastructure) |


## Application structure

### Repository tree

```text
.
├── backend/
│   ├── manage.py
│   ├── run_user_events.py            # worker: consume todo-auth user events (separate process)
│   ├── core/                         # Django project (settings, routing, ASGI)
│   │   ├── asgi.py
│   │   ├── celery.py                 # Celery app (worker + beat)
│   │   ├── rabbitmq.py               # publish task events, consume(), CloudEvents Event
│   │   ├── settings/                 # split settings (env, apps, base, database, rabbitmq, celery, ...)
│   │   ├── authentication.py         # Auth-service verify + user id / tg_id helpers
│   │   ├── urls.py                   # mounts /api/, /admin/, /schema/
│   │   └── wsgi.py
│   ├── todo/                         # Tasks & categories
│   │   ├── migrations/
│   │   ├── events.py                 # TaskData payload and ChangedVia
│   │   ├── handlers.py               # handle_user_event: dispatch by event type
│   │   ├── serializers.py
│   │   ├── services.py               # TaskService: create/update/complete/delete/overdue + event publishing
│   │   ├── tasks.py                  # Celery: notify_overdue_tasks
│   │   ├── models.py
│   │   ├── urls.py                   # router: tasks/, categories/; search/
│   │   └── views.py                  # TaskViewSet (HTTP only), CategoryViewSet, SearchView
├── Dockerfile
├── Justfile
├── docker-compose.yml                # backend, users-consumer, celery worker/beat; infrastructure is in todo-infrastructure
├── pyproject.toml                    # uv dependency groups: backend, dev
└── uv.lock
```

## Requirements

- **Python 3.13+**
- **[uv](https://docs.astral.sh/uv/)** (recommended) for installs and scripts
- **Docker** / Docker Compose and a running [todo-infrastructure](#infrastructure) stack

## Configuration

Create an env file at the **repository root** (it is gitignored; do not commit secrets):

### `.env`

| Variable                                            | Purpose                                                                      |
|-----------------------------------------------------|------------------------------------------------------------------------------|
| `DJANGO_SECRET_KEY`                                 | Django secret                                                                |
| `DJANGO_DEBUG`                                      | Django debug mode (`False` by default); keep it `False` in production. It does not choose the database: Postgres is always used |
| `ALLOWED_HOSTS`                                     | Comma-separated list of allowed hosts (e.g. `localhost,127.0.0.1`; add the domain in production) |
| `CORS_ALLOWED_ORIGINS`                              | Comma-separated frontend origins (e.g. `http://localhost:5173`)              |
| `CSRF_TRUSTED_ORIGINS`                              | Comma-separated origins with scheme for forms and the admin (e.g. `https://api.example.com`) |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Same credentials as in todo-infrastructure's `.env`                          |
| `POSTGRES_HOST`, `POSTGRES_PORT`                    | `todo-pg` and `5432` in Docker; `127.0.0.1` when running on the host         |
| `AUTH_URL`                                          | Base URL of the auth service (e.g. `http://auth:8010` in Docker, `http://127.0.0.1:8010` on the host) |
| `RABBITMQ_USER`, `RABBITMQ_PASSWORD`                | Same credentials as in todo-infrastructure's `.env` (required)               |
| `RABBITMQ_HOST`, `RABBITMQ_PORT`                    | `todo-rabbitmq` and `5672` in Docker; `127.0.0.1` when running on the host   |

HTTPS settings. Their defaults are for production, so they must be turned off when the API is opened over plain HTTP:

| Variable                         | Default    | Local (HTTP) | Purpose                                              |
|----------------------------------|------------|--------------|------------------------------------------------------|
| `SECURE_SSL_REDIRECT`            | `True`     | `False`      | redirect every `http` request to `https`             |
| `CSRF_COOKIE_SECURE`             | `True`     | `False`      | send the CSRF cookie over HTTPS only                 |
| `SESSION_COOKIE_SECURE`          | `True`     | `False`      | send the session cookie over HTTPS only (admin login) |
| `SECURE_HSTS_SECONDS`            | `31536000` | `0`          | tell browsers to use only HTTPS for this host (1 year) |
| `SECURE_HSTS_INCLUDE_SUBDOMAINS` | `True`     | `False`      | apply HSTS to all subdomains                         |
| `SECURE_HSTS_PRELOAD`            | `True`     | `False`      | allow adding the domain to the browsers' HSTS preload list |

With `SECURE_SSL_REDIRECT=True` over HTTP Django answers with a permanent `301` to `https`, and the
browser caches it: after setting it to `False`, open the site in a private window or clear the
browser cache. Turn HSTS on only when HTTPS works on the domain: browsers then refuse plain HTTP for
it for `SECURE_HSTS_SECONDS`.

Behind the proxy HTTPS ends at Caddy, and Django learns the original scheme from the
`X-Forwarded-Proto` header (`SECURE_PROXY_SSL_HEADER` in `core/settings/security.py`).

## Local development (without Docker)

1. Install dependencies:
   ```bash
   uv sync
   ```

2. Start Postgres from todo-infrastructure (`todo-pg` publishes port `5432` to the host) and create
   `.env` at the repo root with at minimum:
   ```env
   DJANGO_SECRET_KEY=your-secret-key
   DJANGO_DEBUG=True
   ALLOWED_HOSTS=localhost,127.0.0.1
   POSTGRES_DB=todo
   POSTGRES_USER=todo
   POSTGRES_PASSWORD=change-me
   POSTGRES_HOST=127.0.0.1
   POSTGRES_PORT=5432
   AUTH_URL=http://127.0.0.1:8010
   SECURE_SSL_REDIRECT=False
   ```
   The project always uses Postgres, whatever `DJANGO_DEBUG` is: full-text search
   (`todo/migrations/0001_squashed_0015.py`) needs a `tsvector` column and a GIN index, so
   `migrate` and the tests need a running Postgres. The other HTTPS settings from the table above
   should be turned off for plain HTTP as well.
   The `RABBITMQ_*` variables have no defaults, so they must be set too. RabbitMQ itself only has
   to be reachable when an event is published (the connection is opened lazily).

3. Run migrations:
   ```bash
   just migrate
   ```

4. Start the API:
   ```bash
   just run
   ```
   Or with Daphne (ASGI):
   ```bash
   just run-asgi
   ```

## Infrastructure

Postgres, RabbitMQ, Redis, the Caddy reverse proxy and logging (Grafana, Loki, Alloy) are not part
of this repository. They run in the separate **todo-infrastructure** stack, and this service
connects to it over the external Docker network **`todo-network`**.

Start order: **todo-infrastructure → todo-api and todo-auth → todo-bot, todo-ai**. This compose file has no `depends_on`
on Postgres or RabbitMQ (Compose cannot depend on another project), so the infrastructure must be
up and healthy before the backend starts.

## Docker Compose

1. Start todo-infrastructure. It also expects the `todo-network` network and the `todo-static`
   volume (see its README).

2. In this repository set `POSTGRES_HOST=todo-pg` and `POSTGRES_PORT=5432` in `.env`, so the
   backend reaches Postgres over `todo-network`, and `DJANGO_DEBUG=False` for production.

3. Build and start the backend:

   ```bash
   docker compose up -d --build
   ```

4. Migrations run automatically when the container starts (`migrate` in the backend command).
   Create a Django admin user if needed:

   ```bash
   docker compose exec backend python manage.py createsuperuser
   ```

5. Open the API through the proxy: `http://localhost:8080` locally (`SITE_ADDRESS=:8080` in
   todo-infrastructure) or the domain in production.

| Service          | Container              | Port                  | Notes                                                        |
|------------------|------------------------|-----------------------|--------------------------------------------------------------|
| Backend (Daphne) | `todo-backend`         | 8000 (not published)  | Reachable as `todo-backend:8000` from other services in `todo-network` |
| User events      | `todo-users-consumer`  | —                     | `python run_user_events.py`; consumes `todo-api.users`       |
| Celery worker    | `todo-celery-worker`   | —                     | `celery -A core.celery worker`; runs `notify_overdue_tasks`  |
| Celery beat      | `todo-celery-beat`     | —                     | `celery -A core.celery beat`; schedules overdue checks       |

### Static files and the reverse proxy

Daphne does not serve static files, so the backend is not published to the host and is opened only
through Caddy from todo-infrastructure. Caddy answers `/static/*` itself and forwards everything
else to `todo-backend:8000`.

```
browser ──> todo-caddy ──/static/*──> volume todo-static
                       └─everything else──> todo-backend:8000
```

- `STATIC_ROOT` is `backend/static` (`/backend/static` in the container).
- The external volume `todo-static` is mounted there. On every start the container runs
  `collectstatic`, then `migrate`, then Daphne, so static files and the DB schema match the running version.
- Caddy mounts the same volume read-only and serves it.

The `static/` folder on the host is not used by Docker (only `backend/` is copied into the image)
and is gitignored.

Check that static files are served:

```bash
curl -I http://localhost:8080/static/admin/css/base.css
```

`404` means the volume is empty: check that the backend started and ran `collectstatic`
(`docker logs todo-backend`).

## Messaging

RabbitMQ connects this service to todo-auth, todo-bot and todo-ai. Exchanges, queues and bindings
live in todo-infrastructure (`definitions.json`); this repository publishes task events and consumes
user lifecycle events.

- **Broker**: `todo-rabbitmq` from todo-infrastructure. The HTTP backend opens the connection lazily
  on the first publish, so Daphne starts even if the broker is down, but publishing then fails. The
  user-events worker, Celery worker and Celery beat need RabbitMQ at startup. Celery uses the same
  broker URL (`RABBITMQ_URL`).

### Outbound task events

- **Exchange**: `todo.tasks` (topic, durable). Queues `todo-bot.tasks` and `todo-ai.tasks` bind with
  `tasks.#` in todo-infrastructure, so every routing key below (including `tasks.overdue`) is copied
  to both consumers.
- **Events** are published for every change, whoever made it. Each consumer decides itself what to
  do with an event (todo-bot, for example, skips users without Telegram and changes made in the bot):

  | Routing key      | Event type              | Published when                                                                      |
  |------------------|-------------------------|-------------------------------------------------------------------------------------|
  | `tasks.created`  | `todo.task.created.v1`  | a task is created                                                                   |
  | `tasks.updated`  | `todo.task.updated.v1`  | a task is updated (PUT / PATCH) or its status changes (`complete` / `in-progress`) |
  | `tasks.deleted`  | `todo.task.deleted.v1`  | a task is deleted (`data` holds the task as it was before deletion)                 |
  | `tasks.overdue`  | `todo.task.overdue.v1`  | Celery Beat finds an incomplete task whose deadline has passed                      |

  All four events carry the same `data` (`TaskData`):

  | Field         | Type             | Description                                                                 |
  |---------------|------------------|-----------------------------------------------------------------------------|
  | `task_id`     | int              | task id                                                                     |
  | `user_id`     | int              | owner's user id                                                             |
  | `tg_id`       | int or `null`    | owner's Telegram id; `null` if Telegram is not linked                       |
  | `changed_via` | string           | `telegram` for requests with `X-Client: Telegram`, otherwise `web`          |
  | `title`, `body` | string         | task text                                                                   |
  | `completed`   | bool             | completion status                                                           |
  | `deadline`    | ISO 8601 datetime | deadline                                                                   |
  | `priority`    | int              | 1 (low), 2 (middle) or 3 (high)                                             |
  | `category`    | string           | category slug, an empty string if the task has none                         |

  The payload lives in `todo/events.py`. Exchange, queue, routing keys and event types live in
  `core/settings/rabbitmq.py` (`TASKS_EXCHANGE`, `USERS_QUEUE`, `TASK_ROUTING_KEYS`,
  `TASK_EVENT_TYPES`, `USER_EVENT_TYPES`) and are read via Django `settings`. Publishing is in
  `todo/services.py` (`TaskService`). Overdue events use `changed_via` `web`.

  **Overdue.** Celery Beat runs `todo.tasks.notify_overdue_tasks` every hour
  (`crontab(minute=0)`, timezone `Europe/Moscow`). The task selects incomplete tasks with
  `deadline` in the past and `overdue_notified=False`, publishes one event per task, then sets
  `overdue_notified=True` so the same deadline is not notified again. Changing the deadline resets
  the flag. `overdue_notified` is internal (not in the HTTP API). Locally:

  ```bash
  cd backend && uv run celery -A core.celery worker -l info
  cd backend && uv run celery -A core.celery beat -l info
  ```

- **Format**: [CloudEvents 1.0](https://cloudevents.io/) JSON, persistent delivery:

  ```json
  {
    "specversion": "1.0",
    "id": "3f2b8c1e-7a4d-4f0e-9b6a-2d1c5e8f7a90",
    "source": "todo-api",
    "type": "todo.task.created.v1",
    "time": "2026-10-27T14:30:00+00:00",
    "subject": "tasks/42",
    "datacontenttype": "application/json",
    "data": {
      "task_id": 42,
      "user_id": 7,
      "tg_id": 1165414400,
      "changed_via": "web",
      "title": "Buy milk",
      "body": "and bread",
      "completed": false,
      "deadline": "2026-10-28T18:00:00+00:00",
      "priority": 2,
      "category": "shopping"
    }
  }
  ```

The event type and payload are a contract with consumers: todo-bot and todo-ai keep their own
copy of the payload model. Messages already waiting in the queue keep the format they were
published with. Breaking changes are meant to get a new event version (`...v2`).

### Inbound user events

```
todo-auth ──> todo.users (topic) ──users.#──> todo-api.users ──> run_user_events.py
```

todo-auth publishes `todo.user.deleted.v1` with routing key `users.deleted` after a **hard** user
delete (transactional outbox + relay). The worker `run_user_events.py` calls `consume()` from
`core/rabbitmq.py` on `settings.USERS_QUEUE` (`todo-api.users`) and dispatches in `todo/handlers.py`.

| Event type               | Action                                              |
|--------------------------|-----------------------------------------------------|
| `todo.user.deleted.v1`   | delete all tasks with `creator` = `data.id`         |

The `data` object matches todo-auth's user snapshot (`id`, `email`, `tg_id`, …); the handler uses
`id` only. Unknown event types are rejected; failed messages go to `todo-api.users.dlq` (see
todo-infrastructure).

Run locally with `cd backend && uv run python run_user_events.py` or as the `users-consumer`
service in Docker Compose.

## API overview

Base URL prefix: `/api/`.

| Area  | Example paths                                                                                                                                 |
| ----- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Tasks | `GET api/tasks/`, `POST api/tasks/`, `GET api/tasks/<id>`, `PUT/PATCH api/tasks/<id>`, `DELETE api/tasks/<id>`, `POST api/tasks/<id>/complete`, `POST api/tasks/<id>/in-progress` |
| Search | `GET api/search/?query=<text>`                                                                                                        |
| Categories | `GET api/categories/`, `GET api/categories/<slug>` (read-only)                                                                        |

**Authentication.** This service does not issue tokens. Every `api/` route expects
`Authorization: Bearer <access token>` from your identity provider. The API forwards that header to
`AUTH_URL` (`POST /auth/verify`). On success the response body supplies **`id`** (task owner / `creator`)
and optional **`tg_id`** (copied into RabbitMQ events). Invalid or missing tokens return `401`;
`403` from the auth service is passed through as `403`. If the auth service is unreachable, the API
returns `500`. Request throttling: 100/day for anonymous clients, 1000/minute for authenticated
users (`429` when exceeded).

Interactive OpenAPI docs reflect the same Bearer scheme.

The trailing slash on task routes is optional: `api/tasks/5` and `api/tasks/5/` both work. `api/search/` needs it: without the
slash Django answers with a `301` redirect to `api/search/`.

When creating or updating a task, `priority` is `1`, `2` or `3` (optional, defaults to `2`) and `category` is a category slug
such as `work` (optional, `null` for no category). Categories are created by a migration and managed in the admin.

`POST api/tasks/<id>/complete` marks a task as completed and `POST api/tasks/<id>/in-progress` reopens it; both take no body
and return the task. `completed_at` is read-only: it is set when a task becomes completed (through these actions or `completed`
in PUT / PATCH), kept while the task stays completed, and cleared when the task is reopened. Repeating an action on a task that
is already in that state changes nothing and publishes no event.

### Search

`GET api/search/?query=<text>` searches the current user's tasks by `title` and `body` and returns them sorted by relevance;
matches in the title rank higher than matches in the body. Other users' tasks are never returned.

| Parameter | In    | Type   | Required | Description                                                                 |
|-----------|-------|--------|----------|-----------------------------------------------------------------------------|
| `query`   | query | string | yes      | Search text; must not be empty. Supports web search syntax (see below)      |

- Words are matched by their stem with the `russian` text search configuration, so `отчёты` finds `отчёт`; Latin words
  go through the English stemmer (`running` finds `run`).
- Syntax (`websearch_to_tsquery`): words are combined with AND, `"quoted phrase"` matches the words in order, `or` gives
  OR, `-word` excludes a word. Invalid syntax is ignored instead of causing an error.
- The response is a JSON array of tasks with the same fields as `GET api/tasks/`, without pagination; `[]` when nothing
  matches.

Request:

```bash
curl -H "Authorization: Bearer <access token>" "http://localhost:8080/api/search/?query=отчёт%20-черновик"
```

Response `200`:

```json
[
  {
    "pk": 42,
    "title": "Сдать отчёт",
    "body": "Квартальный отчёт для бухгалтерии",
    "deadline": "2026-11-12T18:00:00+03:00",
    "priority": 3,
    "category": "work",
    "completed": false,
    "created_at": "2026-11-09T10:15:00+03:00",
    "updated_at": "2026-11-09T10:15:00+03:00",
    "completed_at": null
  }
]
```

Errors:

| Code  | When                                                                 |
|-------|----------------------------------------------------------------------|
| `400` | `query` is missing or empty: `{"query": ["This field is required."]}` or `{"query": ["This field may not be blank."]}` |
| `401` | No bearer token, or the token is invalid or expired                  |
| `429` | Throttle limit exceeded                                              |

Interactive documentation:

- **OpenAPI schema**: `/schema/`
- **Swagger UI**: `/schema/swagger-ui/`

Django admin (Unfold theme): `/admin/`

CORS origins come from `CORS_ALLOWED_ORIGINS` in `.env` (e.g. `http://localhost:5173` for the Vite dev server).

## Development tooling

- **Ruff**: `uv run ruff check` (see `pyproject.toml`)
- **pre-commit**: install hooks with `pre-commit install` and run `pre-commit run --all-files`
