# NOVA AI — API Reference (`http://127.0.0.1:8000`)

## System & Health
- `GET /health` — Service liveness.
- `GET /api/v1/system/status` — Backend + local MongoDB connectivity & latency.
- `GET /api/v1/system/snapshot` — Live CPU/RAM/disk/battery/network, active windows, supported settings pages.
- `GET /api/v1/system/logs/recent` — Recent secret-redacted backend log lines.

## Agent & Workflows
- `POST /api/v1/agent/chat` — Send text/voice command (`message`, optional `idempotency_key`, `input_mode`, `stt_confidence`).
- `POST /api/v1/agent/tasks/{task_id}/approve` — Single-use approval & execution.
- `POST /api/v1/agent/tasks/{task_id}/reject` — Reject pending task.
- `GET /api/v1/agent/tasks` — Task history.
- `GET /api/v1/agent/tools` — All registered tools & schemas.
- `POST /api/v1/agent/stop` / `GET /api/v1/agent/execution/state` — Emergency stop & live tool state.
- `POST /api/v1/workflows/run`, `GET /api/v1/workflows`, `GET /api/v1/workflows/{id}`, `POST /api/v1/workflows/{id}/approve/{step_id}`, `pause`, `resume`, `cancel`.

## Voice, Browser, Memory & Security
- `POST /api/v1/voice/transcribe`, `POST /api/v1/voice/speak`, `GET /api/v1/voice/status`, `POST /api/v1/voice/stop`.
- `GET /api/v1/browser/status`.
- `GET/POST/DELETE /api/v1/memory`, `PATCH/DELETE /api/v1/memory/{id}`, `GET /api/v1/memory/search`, `GET/PATCH /api/v1/memory/settings`.
- `GET /api/v1/security/audit`.

## Mobile Companion (Bearer Auth Required)
- `POST /api/v1/mobile/pairing/code` *(loopback only)*
- `POST /api/v1/mobile/pair`
- `POST /api/v1/mobile/logout`
- `GET /api/v1/mobile/status`, `/tasks`, `/approvals`
- `POST /api/v1/mobile/chat`, `/tasks/{id}/approve`, `/tasks/{id}/reject`
- `WS /api/v1/mobile/ws?token=...`
