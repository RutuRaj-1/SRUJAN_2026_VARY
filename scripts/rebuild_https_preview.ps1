$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pyExe = Join-Path $root "backend\.venv\Scripts\python.exe"
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$stateDir = Join-Path $env:TEMP "jansetu-https-preview"
$pidFile = Join-Path $stateDir "pids.json"

if (-not (Test-Path $pidFile)) {
  throw "No active HTTPS preview found at $pidFile. Run scripts\start_https_preview.ps1 first."
}

$state = Get-Content -Raw $pidFile | ConvertFrom-Json
$tunnelUrl = [string]$state.tunnel_url
$lhrOutLog = Join-Path $stateDir "lhr.out.log"
if ($state.tunnel_provider -eq "localhostrun" -and (Test-Path $lhrOutLog)) {
  $matches = [regex]::Matches((Get-Content -Raw $lhrOutLog), "https://[a-z0-9.-]+\.lhr\.life")
  if ($matches.Count -gt 0) {
    $tunnelUrl = $matches[$matches.Count - 1].Value
    $state.tunnel_url = $tunnelUrl
  }
}
$previewPort = if ($state.preview_port) { [int]$state.preview_port } else { 4175 }
$apiPort = if ($state.api_port) { [int]$state.api_port } else { 8010 }
if (-not $tunnelUrl) {
  throw "Missing tunnel_url in $pidFile. Run scripts\start_https_preview.ps1."
}

Write-Output "Rebuilding & restarting isolated app servers while preserving HTTPS tunnel: $tunnelUrl"
$rebuildLock = Join-Path $stateDir "rebuilding.lock"
Set-Content -Path $rebuildLock -Value (Get-Date).ToUniversalTime().ToString("o") -Encoding UTF8
try {

foreach ($prop in @("vite_pid", "uvicorn_pid")) {
  $val = $state.$prop
  if ($val) {
    cmd.exe /c "taskkill /PID $([int]$val) /T /F >nul 2>&1" | Out-Null
  }
}
foreach ($port in @($previewPort, $apiPort)) {
  $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  foreach ($conn in $conns) {
    if ($conn.OwningProcess -gt 0) {
      cmd.exe /c "taskkill /PID $($conn.OwningProcess) /T /F >nul 2>&1" | Out-Null
    }
  }
}

# Always keep rebuild strictly in persistent Firestore Emulator mode (never live Firestore).
$env:APP_ENV = "development"
$env:DEMO_MODE = "true"
$env:FIREBASE_PROJECT_ID = "demo-jansetu-ai"
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8088"
$env:GOOGLE_APPLICATION_CREDENTIALS = " "
$env:PREVIEW_PORT = "$previewPort"
$env:PREVIEW_API_TARGET = "http://127.0.0.1:$apiPort"
$env:FRONTEND_ORIGINS = "$tunnelUrl,http://127.0.0.1:$previewPort,http://localhost:$previewPort"
$env:VITE_API_BASE_URL = ""
$env:VITE_PUBLIC_APP_URL = $tunnelUrl

Push-Location $frontendDir
try {
  cmd.exe /c "npm run build < nul"
  if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
} finally {
  Pop-Location
}

& node (Join-Path $root "scripts\generate_pwa_qr.mjs") $tunnelUrl (Join-Path $root "data\qr") | Out-Null

$uvOutLog = Join-Path $stateDir "uvicorn.out.log"
$uvErrLog = Join-Path $stateDir "uvicorn.err.log"
$viteOutLog = Join-Path $stateDir "vite.out.log"
$viteErrLog = Join-Path $stateDir "vite.err.log"

$uvProc = Start-Process -FilePath $pyExe `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$apiPort", "--proxy-headers" `
  -WorkingDirectory $backendDir `
  -RedirectStandardOutput $uvOutLog `
  -RedirectStandardError $uvErrLog `
  -WindowStyle Hidden `
  -PassThru

$viteProc = Start-Process -FilePath "cmd.exe" `
  -ArgumentList "/c", "npm.cmd run preview -- --host 127.0.0.1 --port $previewPort" `
  -WorkingDirectory $frontendDir `
  -RedirectStandardOutput $viteOutLog `
  -RedirectStandardError $viteErrLog `
  -WindowStyle Hidden `
  -PassThru

$state.uvicorn_pid = $uvProc.Id
$state.vite_pid = $viteProc.Id
$state | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

Start-Sleep -Seconds 2
$healthRes = Invoke-WebRequest -Uri "$tunnelUrl/api/v1/health?probe=true" -UseBasicParsing -TimeoutSec 10
$swRes = Invoke-WebRequest -Uri "$tunnelUrl/sw.js" -UseBasicParsing -TimeoutSec 10
Write-Output "Rebuild complete! HTTPS URL preserved: $tunnelUrl"
Write-Output "Health check: $($healthRes.Content)"
Write-Output "Service worker Cache-Control: $($swRes.Headers['Cache-Control'])"
Write-Output "Installed PWA users will receive the 'Update App Safely' prompt on next open/refresh."
} finally {
  Remove-Item $rebuildLock -Force -ErrorAction SilentlyContinue
}
