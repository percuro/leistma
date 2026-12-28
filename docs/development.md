# Development

```
backend/    FastAPI, SQLAlchemy 2, Alembic, unittest   (Python 3.13)
frontend/   React 19, TypeScript, Vite, TanStack Query, Vitest
e2e/        Playwright end-to-end tests against a running instance
Dockerfile  single image: builds the frontend, serves it and the API (/api) with uvicorn
```

| Where | What |
|---|---|
| `backend/app/services/token_service.py`, `app/api/contract.py` | Keys for other apps, and the check that the part of the API they read stays as it is (see [api.md](api.md)) |
| `backend/app/services/importing/` | Reads files of the banks: `camt.py`, `csv_files.py`; no database (see [imports.md](imports.md)) |
| `backend/app/services/money_access.py` | Who sees which account: every query for money goes through it |
| `backend/app/services/import_service.py`, `sorting.py`, `ledger.py` | Duplicates and undo, categories, and whether balances add up |
| `backend/app/services/pension/` | Works out old age, without a database: the law of each year in `rules_<year>.toml` with its sources, taxes, insurance, the projection (see [pension.md](pension.md)) |
| `backend/app/errors.py` | `AppError`: every intended error has a stable `code` and `params` |
| `frontend/src/pages/` | `TodayPage`, `BookingsPage`, `FixedPage`, `WealthPage`, `PensionPage` and the pages for accounts; the sheets of *Old age*, the profile and the administration are in `pension/`, `account/` and `admin/` |
| `frontend/src/components/Columns.tsx`, `Spark.tsx`, `Tile.tsx`, `series.ts` | The building blocks for charts and tiles, and the fixed colour of each series |
| `spike/` | A probe of the bank connection, resting; the app does not use it (see [groundwork.md](groundwork.md), German) |
| `frontend/src/i18n/de.ts`, `en.ts` | All interface texts, including those for error codes |
| `frontend/src/lib/format.ts` | Formatting by language |
| `brand.json` | Product name, read by the interface, the server and the tests (see [renaming.md](renaming.md)) |
| `frontend/src/styles/`, `frontend/src/components/Icons.tsx`, `MoneyIcons.tsx` | Styles in five layers, the shared icon set and the icons only this app has (see [design-language.md](design-language.md)) |
| `frontend/src/app/icon.svg` | App icon; `node scripts/icons.mjs` in `frontend/` writes the files in `public/` (needs `rsvg-convert`) |

## Backend

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
cd backend
export DATABASE_URL=sqlite:///./app.db PUBLIC_URL=http://localhost:5173 DEFAULT_TIMEZONE=Europe/Vienna
../.venv/bin/alembic upgrade head
../.venv/bin/uvicorn app.web:application --reload --port 8000   # prints a setup token
```

Set `API_DOCS=true` to get the OpenAPI documentation at `http://localhost:8000/api/docs`. To try e-mail without a mail server, set `MAIL_FROM=App <noreply@example.org>` and `MAIL_DIR=/tmp/mail`: every mail lands there as an `.eml` file. `PUSH_DIR=/tmp/push` does the same for push notifications, as `.json` files.

Tests and checks:

```bash
scripts/test.sh                 # every test module at the same time, about ten seconds
scripts/test.sh tokens          # one of them: tests/test_tokens.py
../.venv/bin/ruff check . && ../.venv/bin/ruff format --check .
```

**Real bookings never go into this repository**, neither as test data nor as a picture; a database with them lies outside the folder.

Database changes: edit the models in `app/models/`, then `../.venv/bin/alembic revision --autogenerate -m "…"` and review the generated file in `alembic/versions/`. `alembic check` must report that the migrations match the models.

## Frontend

```bash
cd frontend
npm ci
npm run dev      # http://localhost:5173, proxies /api to the backend on :8000
npm test         # Vitest
npm run lint
npm run build
npm run check:bundle   # size budget of the app start (after the build)
```

`PUBLIC_URL` must be the address in the browser (`http://localhost:5173` with the Vite dev server), otherwise changes are rejected by the CSRF protection.

## End-to-end tests

Against the built image (`e2e/local.sh` below does all of this in one go):

```bash
docker build -t app:dev .
docker run -d --name app-e2e -p 8000:8000 -e PUBLIC_URL=http://localhost:8000 app:dev
export E2E_SETUP_TOKEN=$(docker logs app-e2e 2>&1 | grep -E '^    [A-Za-z0-9_-]{20,}$' | tail -1 | tr -d ' ')
cd e2e && npm ci && npx playwright install chromium webkit
E2E_BASE_URL=http://localhost:8000 npx playwright test
```

The mail tests need an instance that writes its mails to a directory the tests can read: start the container with `-e "MAIL_FROM=App <noreply@example.org>" -e MAIL_DIR=/mail -v /tmp/mail:/mail` (the directory writable for the container, e.g. `mkdir -m 777 /tmp/mail`) and set `E2E_MAIL_DIR=/tmp/mail`. Without it they are skipped. The same goes for push notifications: `-e PUSH_DIR=/push -v /tmp/push:/push` and `E2E_PUSH_DIR=/tmp/push`.

The tests of the login through a provider (`oidc.spec.ts`) need Dex next to the instance, both on the host network so browser and backend reach the issuer at the same address:

```bash
docker run -d --name dex --network host -v "$PWD/e2e/oidc/dex.yaml:/etc/dex/config.yaml:ro" \
  ghcr.io/dexidp/dex:v2.46.1 dex serve /etc/dex/config.yaml
docker run -d --name app-e2e --network host -e PUBLIC_URL=http://localhost:8000 -e REGISTRATION=open \
  -e TERMS_URL=https://example.org/terms -e OIDC_ISSUER=http://localhost:5556/dex -e OIDC_CLIENT_ID=app \
  -e OIDC_CLIENT_SECRET=app-e2e-secret -e OIDC_LABEL=Dex app:dev
E2E_OIDC=1 E2E_BASE_URL=http://localhost:8000 npx playwright test
```

Without `E2E_OIDC=1` they are skipped. The backend unit tests use an in-process fake provider (`backend/tests/oidc_fake.py`).

What the specs in `e2e/tests/` cover:

| Spec | What |
|---|---|
| `push`, `mail` | messages, against an instance that writes them to a directory (see above) |
| `keys` | a key for another app: what it reads, what it cannot, revoking |
| `accounts`, `settings`, `oidc` | accounts and invitations, the language, the sheets of the settings and their addresses, login through a provider |
| `planning` | regular payments taken over, what is free until payday, a notice period, a booking made a contract, shared costs of two people |
| `design`, `accessibility`, `money-pages` | axe on every page and dialog in both schemes, 320 px, chart labels that would collide, focus and titles |

Accessibility: `design.spec.ts`, `accessibility.spec.ts` and `money-pages.spec.ts` scan pages and dialogs with axe (WCAG 2.2 AA); see [Accessibility](accessibility.md).

## All of it locally

`e2e/local.sh` builds the image and runs both browser projects against it: Chromium directly, WebKit inside the Playwright container (so it also works where WebKit cannot start on the host). Each runs in five parts, every part against an instance of its own; Dex is shared. As many parts run at the same time as there is free memory (about 1.2 GB each) and processors (three each) for; `E2E_JOBS` sets another number. That takes ten ports (8000 to 8090, in tens). It uses Podman, or Docker with `ENGINE=docker`. Run it before opening a pull request. CI (`.github/workflows/ci.yml`) runs the same script with Chromium for every pull request; WebKit runs on a maintainer's machine before a release.

Without Docker, run `uvicorn app.web:application` with `FRONTEND_DIST=../frontend/dist` (after `npm run build`) and a fresh database instead. The first run creates the account through the setup page; later runs log in (`E2E_USERNAME`/`E2E_PASSWORD`, defaults in `e2e/global-setup.ts`).

## Conventions

- English for code, comments, docs and commit messages.
- Interface texts live in `frontend/src/i18n/de.ts` (the reference) and `en.ts`; TypeScript and `i18n.test.ts` report missing keys. No text in components.
- Errors the API raises on purpose use `AppError(status, code, english_message, **params)`. Add a text for every new code to both language files.
- Formatting goes through `useFormat()` (by language), never through hard-coded locales.
- What other apps use is marked in `app/api/contract.py`; `test_api_contract.py` compares it with `tests/fixtures/openapi-0.1.json` (written by `scripts/openapi_stable.py`, to be frozen with the release of 0.1.0). Only add fields.
- "Today" comes from `DEFAULT_TIMEZONE` through the `Clock` dependency (`app/api/dependencies/clock.py`), never from the server clock. Tests replace it with `FixedClock`.
