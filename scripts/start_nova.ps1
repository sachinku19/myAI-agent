$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$engineDir = Join-Path $projectRoot 'agent-engine'
$desktopDir = Join-Path $projectRoot 'apps\desktop'

Write-Output '1. Checking local MongoDB service...'
$mongoSvc = Get-Service -Name 'MongoDB' -ErrorAction SilentlyContinue
if ($mongoSvc -and $mongoSvc.Status -ne 'Running') {
  Write-Output 'Starting MongoDB service...'
  Start-Service -Name 'MongoDB'
}

Write-Output '2. Checking if NOVA backend is already running on 127.0.0.1:8000...'
$alreadyUp = $false
try {
  Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2 | Out-Null
  $alreadyUp = $true
  Write-Output 'Backend is already running — skipping duplicate launch.'
} catch {}

if (-not $alreadyUp) {
  Write-Output 'Starting NOVA AI FastAPI backend...'
  $uvicornExe = Join-Path $engineDir '.venv\Scripts\uvicorn.exe'
  Start-Process -FilePath $uvicornExe -ArgumentList 'app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory $engineDir -WindowStyle Minimized | Out-Null

  $ready = $false
  for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    try {
      Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2 | Out-Null
      $ready = $true
      break
    } catch {}
  }
  if (-not $ready) {
    Write-Warning 'Backend did not respond to /health within 10s. Check agent-engine\logs\nova_ai.log.'
  } else {
    Write-Output 'Backend is healthy at http://127.0.0.1:8000.'
  }
}

Write-Output '3. Launching NOVA AI Electron desktop app...'
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
Push-Location $desktopDir
try {
  npm run start:electron
} finally {
  Pop-Location
}
