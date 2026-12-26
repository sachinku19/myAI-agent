# NOVA AI — Windows-First Personal AI Desktop Assistant

A modular, local-first personal AI desktop assistant built with **Electron**, **React + TypeScript + Vite + CSS Modules**, **FastAPI**, **PyMongo**, local **MongoDB Community Server**, **Playwright**, **Faster-Whisper**, **Windows SAPI TTS**, and a **Kotlin + Jetpack Compose Android Companion** project.

## Quick Start (Recommended)

```powershell
powershell -ExecutionPolicy Bypass -File s:\My-Ai\NOVA-AI\scripts\start_nova.ps1
```

This checks MongoDB, prevents duplicate backend instances, waits for `/health`, clears `ELECTRON_RUN_AS_NODE`, and launches the Electron desktop app.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Security Policy & Audit](docs/SECURITY.md)
- [Installation Guide](docs/INSTALLATION.md)
- [User Guide](docs/USER_GUIDE.md)
- [API Reference](docs/API.md)
- [Backup & Recovery](docs/BACKUP_AND_RECOVERY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Android Companion](apps/android/README.md)

## Manual Startup

```powershell
# Terminal 1 — Backend
cd s:\My-Ai\NOVA-AI\agent-engine
.\.venv\Scripts\Activate.ps1
pytest -v
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Desktop App
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
cd s:\My-Ai\NOVA-AI\apps\desktop
npm run build
npm run start:electron
```

## Security Principle

> NOVA is powerful enough to act, but never powerful enough to act without the required authorization.
