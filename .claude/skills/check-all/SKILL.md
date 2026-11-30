---
name: check-all
description: Run the CI checks locally for all three services (Python engine, Go cloud, React frontend) and summarize the results.
disable-model-invocation: true
---

# /check-all

Run the same checks as `.github/workflows/ci.yml`, from the repo root. Report only: don't fix code, install tools or edit files.

For every step, first check that its tool exists with `command -v <tool>`. If it doesn't, mark the step **SKIPPED (<tool> not installed)** and continue. Run every step even if an earlier one fails.

## Steps

| # | Step | Needs | Command |
|---|------|-------|---------|
| 1 | Python lint | `ruff` | `ruff check backend/` |
| 2 | Python tests | `pytest` | `cd backend && MOCK_MODEL=1 pytest tests/ -q` |
| 3 | Go vet | `go` | `cd cloud && go vet ./...` |
| 4 | Go build | `go` | `cd cloud && go build ./...` |
| 5 | Go tests | `go` | `cd cloud && go test ./... -race` |
| 6 | Frontend lint | `npm` | `cd frontend && npm run lint` |
| 7 | Frontend build | `npm` | `cd frontend && npm run build` |
| 8 | Frontend tests | `npx` | `cd frontend && npx vitest run` |

For steps 6–8, if `frontend/node_modules` is missing, mark them SKIPPED with "run `npm ci` in frontend/" rather than installing.
Note: the Python tests import torch/diffusers. If imports fail, report the step as FAIL and name the missing module.

## Report

1. A table with columns: step | PASS / FAIL / SKIPPED | duration or reason.
2. For each FAIL, give the first ~15 relevant error lines and the file:line they point to.
3. One closing line: how many passed, failed and were skipped, plus which tools to install to remove the skips.
