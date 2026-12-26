# NOVA AI — Security Model & Audit Policy

## Core Rules

1. **No arbitrary shell or Python execution**: Every action runs strictly through allowlisted `ToolRegistry` handlers with `extra="forbid"` Pydantic schemas.
2. **Centralized `PermissionPolicy`**:
   - **LOW** (no confirmation): public web search, reading public pages, searching approved user folders, reading user-selected documents, opening approved apps, media search/playback/control, system telemetry.
   - **MEDIUM / External-Impact** (explicit single-use confirmation required): `close_application`, `browser_download`, `folder_rename`, `file_move`, `file_copy`, `whatsapp_send_message`, `send_email`, `make_call`.
   - **HIGH / Prohibited** (blocked outright): destructive deletion, formatting drives, credential/password extraction, payments, disabling firewall/antivirus, bypassing UAC or CAPTCHAs.
3. **Single-use, time-limited, plan-bound confirmations**:
   - SHA-256 fingerprint binds each approval token to the exact `task_id`, `tool`, and `arguments`.
   - Tokens expire after `10 minutes`, are consumed on first use, and cannot authorize modified recipients/messages or replayed requests.
   - Backend restart safely invalidates all unapproved pending tokens.
4. **Electron hardening**:
   - `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, `webSecurity: true`, single-instance lock.
   - Only audio-only `media` permission is granted to the trusted local renderer; all other permissions are denied.
   - All IPC channels validate sender origin and payload types.
5. **Logging & Secret Redaction**:
   - `SecretRedactingFilter` strips `sk-`, `AIza`, `AQ.`, `nova_` tokens, `Bearer` headers, and password/API-key assignments from console, rotating file (`logs/nova_ai.log`), and `/api/v1/system/logs/recent`.
6. **Network & Mobile Security**:
   - MongoDB (`127.0.0.1:27017`) is never exposed to Android or external networks.
   - Pairing codes are 6-digit, single-use, 5-minute TTL, and loopback-only (`POST /api/v1/mobile/pairing/code`).
   - Mobile bearer tokens are SHA-256 hashed in MongoDB, expire after `24h`, support immediate logout revocation, and are rate-limited (`60 req / 60s`).
