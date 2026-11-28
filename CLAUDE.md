# CLAUDE.md

AI video generator (CogVideoX-2B). Three services in one repo.

## Layout
- `cloud/` — Go 1.25 hub: Fiber v2, pgx v5 (Postgres), JWT auth, WebSocket hub. Entry: `cloud/main.go`.
  - REST under `/api/v1`: `POST /login` (rate-limited), and with JWT `POST /generate`, `GET /jobs`, `GET /jobs/:id`. `GET /health`.
  - WS: `/ws/machine` (GPU engine, `X-Machine-Secret`), `/ws/dashboard`.
  - Create a user: `go run ./cmd/createuser`.
- `backend/` — Python 3.12 engine: FastAPI (`backend/main.py`, routes in `backend/api/routes.py`) + CogVideoX pipeline in `backend/engine/generator.py` (VRAM profiles, made for a Colab T4).
  - `backend/ws_client.py` connects out to the cloud hub (the engine dials the cloud) and calls the local FastAPI.
- `frontend/` — React 19 + Vite + Zustand. Polls the engine over HTTP (`/generate`, `/status/{id}`, `/download/{id}`); login goes to the cloud `/api/v1/login`.

## Cloud ↔ engine WS protocol
Change both sides together: `cloud/handlers/ws_hub.go` (`WSMessage`) and `backend/ws_client.py`.
- cloud → engine: `{"cmd":"generate","job_id","payload"}`, `{"type":"ping"}`
- engine → cloud: `{"type":"pong"}`, `{"type":"progress","job_id","pct","msg"}`, `{"type":"done","job_id","output"}`, `{"type":"error","job_id","msg"}`

## Commands (same as `.github/workflows/ci.yml`)
- Python: `ruff check backend/` · `cd backend && MOCK_MODEL=1 pytest tests/ -v`
- Go: `cd cloud && go vet ./... && go build ./... && go test ./... -race`
- Frontend: `cd frontend && npm ci && npm run lint && npm run build` · tests: `npx vitest run`
- Lint config: `ruff.toml` (line length 100, py312, bandit rules). Pre-commit: `.pre-commit-config.yaml`.
- `/check-all` runs all of the above locally.

## Gotchas
- `MOCK_MODEL=1` is set in CI, but no backend code reads it.
- The engine reads the hub address from `WS_URL` (falls back to the older `CLOUD_HUB_URL`).
- `frontend/vite.config.js` proxies `/api` to a hard-coded, temporary trycloudflare Colab URL that has to be updated for each session.
- Secrets live in `.env` (template: `.env.example`). Don't edit `.env`, `package-lock.json` files or `cloud/go.sum` by hand; a hook blocks it.
- `reports/` holds old review notes, not the spec. Trust the code over the reports.
