# NOVA AI — Android Companion App

A secure Kotlin + Jetpack Compose MVVM remote controller for your local Windows **NOVA AI** desktop agent.

## Architecture

- **Android is a remote controller only** — all AI reasoning, tool execution, MongoDB storage, and permission checks stay on the Windows FastAPI backend.
- Tokens are stored encrypted via `EncryptedSharedPreferences` (`AES256_GCM`).
- All approvals are verified server-side by the central `ConfirmationManager` (single-use, plan-bound).

## Build & Run (Android Studio)

1. Open `s:\My-Ai\NOVA-AI\apps\android` in **Android Studio**.
2. Let Gradle sync (compileSdk 35, Kotlin 2.0.21, Compose BOM 2024.12.01).
3. Build Debug APK: **Build → Build Bundle(s) / APK(s) → Build APK(s)**.
4. For the **Android Emulator**, use backend URL: `http://10.0.2.2:8000`.
5. For a **physical phone on the same Wi-Fi**:
   - Start backend bound to your private LAN interface (never public internet without HTTPS/VPN!).
   - Generate a 6-digit pairing code locally on Windows:
     ```powershell
     Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/mobile/pairing/code' -Method Post
     ```
   - Enter your PC's private LAN IP (e.g. `http://192.168.1.x:8000`) and the 6-digit code in the app.

## Security Notes

- Do **not** expose the backend publicly without HTTPS or a private VPN (e.g., Tailscale/WireGuard).
- Never expose MongoDB (`27017`) to Android or the network.
