# NOVA AI — Installation Guide (Windows x64)

## Prerequisites

- **Windows 10/11 (x64)**
- **MongoDB Community Server 8.0** running locally on `127.0.0.1:27017`
- **Python 3.11+** (tested on `3.13.14`)
- **Node.js 20+** & **npm** (tested on Node `v26.14.0`, npm `12.2.3`)

## Backend Setup

```powershell
cd s:\My-Ai\NOVA-AI\agent-engine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env
```

Edit `agent-engine/.env` with your LLM provider key (never commit `.env`):

```env
LLM_PROVIDER=gemini
LLM_API_KEY=your_key_here
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta
LLM_MODEL=gemini-3.5-flash-lite
```

## Desktop Setup

```powershell
cd s:\My-Ai\NOVA-AI\apps\desktop
npm install
npm run build
```

## Launch

```powershell
powershell -ExecutionPolicy Bypass -File s:\My-Ai\NOVA-AI\scripts\start_nova.ps1
```

## Android Companion (Optional)

Open `s:\My-Ai\NOVA-AI\apps\android` in **Android Studio**, sync Gradle, and build the Debug APK (**Build → Build APK(s)**). See `apps/android/README.md`.
