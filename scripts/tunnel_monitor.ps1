param(
  [int]$CheckIntervalSeconds = 20,
  [int]$MaxReconnects = 5
)

$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pyExe = Join-Path $root "backend\.venv\Scripts\python.exe"
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$stateDir = Join-Path $env:TEMP "jansetu-https-preview"
$pidFile = Join-Path $stateDir "pids.json"
$monLog = Join-Path $stateDir "tunnel-monitor.log"
$rebuildLock = Join-Path $stateDir "rebuilding.lock"

function Write-MonLog([string]$Msg) {
  $ts = (Get-Date).ToUniversalTime().ToString("o")
  Add-Content -Path $monLog -Value "[$ts] $Msg" -Encoding UTF8
}

function Restart-AppForNewOrigin([string]$NewUrl, [object]$State) {
  $previewPort = if ($State.preview_port) { [int]$State.preview_port } else { 4175 }
  $apiPort = if ($State.api_port) { [int]$State.api_port } else { 8010 }

  & node (Join-Path $root "scripts\generate_pwa_qr.mjs") $NewUrl (Join-Path $root "data\qr") | Out-Null

  # Restart ONLY FastAPI with updated FRONTEND_ORIGINS (never touch emulator 8088 or .emulator_data)
  if ($State.uvicorn_pid) {
    cmd.exe /c "taskkill /PID $([int]$State.uvicorn_pid) /T /F >nul 2>&1" | Out-Null
  }
  $env:APP_ENV = "development"
  $env:DEMO_MODE = "true"
  $env:FIREBASE_PROJECT_ID = "demo-jansetu-ai"
  $env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8088"
  $env:GOOGLE_APPLICATION_CREDENTIALS = " "
  $env:FRONTEND_ORIGINS = "$NewUrl,http://127.0.0.1:$previewPort,http://localhost:$previewPort"

  $uvOutLog = Join-Path $stateDir "uvicorn.out.log"
  $uvErrLog = Join-Path $stateDir "uvicorn.err.log"
  $uvProc = Start-Process -FilePath $pyExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$apiPort", "--proxy-headers" `
    -WorkingDirectory $backendDir `
    -RedirectStandardOutput $uvOutLog `
    -RedirectStandardError $uvErrLog `
    -WindowStyle Hidden `
    -PassThru

  $State.tunnel_url = $NewUrl
  $State.uvicorn_pid = $uvProc.Id
  $State | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8
  Write-MonLog "Updated origin, QR code, and FastAPI CORS for rotated/reconnected URL: $NewUrl"
}

Write-MonLog "Tunnel monitor started (PID=$PID, interval=${CheckIntervalSeconds}s, maxReconnects=$MaxReconnects)."
$reconnectCount = 0
$consecutiveFailures = 0

while (Test-Path $pidFile) {
  Start-Sleep -Seconds $CheckIntervalSeconds
  if (-not (Test-Path $pidFile)) { break }
  if (Test-Path $rebuildLock) {
    $consecutiveFailures = 0
    continue
  }

  try {
    $state = Get-Content -Raw $pidFile | ConvertFrom-Json
  } catch {
    continue
  }

  $previewPort = if ($state.preview_port) { [int]$state.preview_port } else { 4175 }
  $tunnelPid = if ($state.tunnel_pid) { [int]$state.tunnel_pid } else { 0 }
  $currentUrl = [string]$state.tunnel_url
  $provider = [string]$state.tunnel_provider
  $lhrOutLog = Join-Path $stateDir "lhr.out.log"
  $lhrErrLog = Join-Path $stateDir "lhr.err.log"

  # 1. Detect localhost.run domain rotation BEFORE health probe fails
  if ($provider -eq "localhostrun" -and (Test-Path $lhrOutLog)) {
    $matches = [regex]::Matches((Get-Content -Raw $lhrOutLog -ErrorAction SilentlyContinue), "https://[a-z0-9.-]+\.lhr\.life")
    if ($matches.Count -gt 0) {
      $latestUrl = $matches[$matches.Count - 1].Value
      if ($latestUrl -and $latestUrl -ne $currentUrl) {
        Write-MonLog "Detected localhost.run URL rotation: $currentUrl -> $latestUrl"
        $currentUrl = $latestUrl
        Restart-AppForNewOrigin -NewUrl $latestUrl -State $state
      }
    }
  }

  # 2. Check tunnel process + public health endpoint
  $procAlive = $false
  if ($tunnelPid -gt 0) {
    $pObj = Get-Process -Id $tunnelPid -ErrorAction SilentlyContinue
    if ($pObj -and -not $pObj.HasExited) { $procAlive = $true }
  }

  $healthy = $false
  if ($procAlive -and $currentUrl) {
    try {
      [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
      $res = Invoke-WebRequest -Uri "$currentUrl/api/v1/health" -UseBasicParsing -TimeoutSec 10
      if ($res.StatusCode -eq 200) { $healthy = $true }
    } catch {
      $healthy = $false
    }
  }

  if ($healthy) {
    $consecutiveFailures = 0
    continue
  }

  # Avoid killing a healthy tunnel during a brief local Vite/Uvicorn rebuild
  if ($procAlive) {
    $consecutiveFailures++
    if ($consecutiveFailures -lt 2) {
      Write-MonLog "Single health probe miss while tunnel PID=$tunnelPid is alive; waiting before reconnecting."
      continue
    }
  }
  $consecutiveFailures = 0

  # 3. Bounded reconnection if tunnel dropped or became unhealthy
  if ($reconnectCount -ge $MaxReconnects) {
    Write-MonLog "ERROR: Reached max reconnect limit ($MaxReconnects). Stopping monitor."
    break
  }
  $reconnectCount++
  Write-MonLog "Tunnel unhealthy or exited (procAlive=$procAlive). Reconnect attempt $reconnectCount/$MaxReconnects..."

  if ($tunnelPid -gt 0) {
    cmd.exe /c "taskkill /PID $tunnelPid /T /F >nul 2>&1" | Out-Null
  }

  $newProc = $null
  $newUrl = $null

  if ($provider -eq "cloudflare") {
    $cfPath = Join-Path $env:LOCALAPPDATA "jansetu-tools\cloudflared.exe"
    $cfOutLog = Join-Path $stateDir "cloudflared.out.log"
    $cfErrLog = Join-Path $stateDir "cloudflared.err.log"
    if (Test-Path $cfPath) {
      Remove-Item $cfOutLog, $cfErrLog -Force -ErrorAction SilentlyContinue
      $p = Start-Process -FilePath $cfPath `
        -ArgumentList "tunnel", "--url", "http://127.0.0.1:$previewPort", "--protocol", "http2", "--no-autoupdate" `
        -WorkingDirectory $root `
        -RedirectStandardOutput $cfOutLog `
        -RedirectStandardError $cfErrLog `
        -WindowStyle Hidden `
        -PassThru
      for ($i = 0; $i -lt 90; $i++) {
        if (Test-Path $cfErrLog) {
          $txt = Get-Content -Raw $cfErrLog -ErrorAction SilentlyContinue
          if (($txt -match "https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")) {
            $candidateCf = $Matches[0]
            if ($txt -match "Registered tunnel connection") {
              $newUrl = $candidateCf
              $newProc = $p
              break
            }
          }
        }
        Start-Sleep -Milliseconds 500
      }
      if (-not $newUrl) { cmd.exe /c "taskkill /PID $($p.Id) /T /F >nul 2>&1" | Out-Null }
    }
  }

  if (-not $newUrl) {
    Remove-Item $lhrOutLog, $lhrErrLog -Force -ErrorAction SilentlyContinue
    $p = Start-Process -FilePath "ssh.exe" `
      -ArgumentList "-n", "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=20", "-o", "ServerAliveCountMax=3", "-o", "TCPKeepAlive=yes", "-o", "ConnectTimeout=15", "-o", "ExitOnForwardFailure=yes", "-T", "-R", "80:127.0.0.1:$previewPort", "nokey@localhost.run" `
      -WorkingDirectory $root `
      -RedirectStandardOutput $lhrOutLog `
      -RedirectStandardError $lhrErrLog `
      -WindowStyle Hidden `
      -PassThru
    for ($i = 0; $i -lt 40; $i++) {
      if (Test-Path $lhrOutLog) {
        $txt = Get-Content -Raw $lhrOutLog -ErrorAction SilentlyContinue
        if ($txt -match "https://[a-z0-9.-]+\.lhr\.life") {
          $newUrl = $Matches[0]
          $newProc = $p
          $provider = "localhostrun"
          break
        }
      }
      if ($p.HasExited) { break }
      Start-Sleep -Milliseconds 500
    }
    if (-not $newUrl) { cmd.exe /c "taskkill /PID $($p.Id) /T /F >nul 2>&1" | Out-Null }
  }

  if ($newUrl -and $newProc) {
    $state.tunnel_pid = $newProc.Id
    $state.tunnel_provider = $provider
    Restart-AppForNewOrigin -NewUrl $newUrl -State $state
    $reconnectCount = 0
  } else {
    Write-MonLog "Reconnect attempt $reconnectCount failed."
    Start-Sleep -Seconds ([Math]::Min(30, $reconnectCount * 5))
  }
}
Write-MonLog "Tunnel monitor exiting cleanly."
