# NOVA AI — Troubleshooting

- **Backend shows `API: disconnected`**: Confirm `http://127.0.0.1:8000/health` responds. Run `scripts\start_nova.ps1` or inspect `agent-engine\logs\nova_ai.log`.
- **MongoDB shows `disconnected`**: Run `Get-Service MongoDB` and start it with `Start-Service MongoDB`.
- **Electron exits immediately from IDE terminal**: Clear `ELECTRON_RUN_AS_NODE` before launching: `Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue`.
- **Gemini `404` model error**: New Google AI Studio `AQ.` keys require `LLM_MODEL=gemini-3.5-flash-lite` (not `gemini-2.0-flash` / `gemini-2.5-flash`).
- **Faster-Whisper `metadata_errors` error**: Ensure `av>=11,<17` (`av==16.1.0`) is installed in `agent-engine/.venv`.
- **Google CAPTCHA on search**: `browser_search` defaults to **Bing** and falls back to **DuckDuckGo** so searches work without bypassing any CAPTCHA.
