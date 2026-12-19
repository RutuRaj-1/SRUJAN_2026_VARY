param(
  [ValidateSet("auto", "localhostrun", "cloudflare")]
  [string]$TunnelProvider = "auto",
  [int]$PreviewPort = 4175,
  [int]$ApiPort = 8010,
  [switch]$SyntheticTestFixtures,
  [switch]$SkipSeed,
  [switch]$KeepAlive
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pyExe = Join-Path $root "backend\.venv\Scripts\python.exe"
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$emulatorDataDir = Join-Path $root ".emulator_data"
$stateDir = Join-Path $env:TEMP "jansetu-https-preview"
$pidFile = Join-Path $stateDir "pids.json"

& (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
New-Item -ItemType Directory -Path $stateDir -Force | Out-Null

function Test-TcpPort([int]$Port) {
  $client = New-Object System.Net.Sockets.TcpClient
  try {
    $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
    $ok = $iar.AsyncWaitHandle.WaitOne(350, $false)
    if ($ok -and $client.Connected) {
      $client.EndConnect($iar)
      return $true
    }
    return $false
  } catch {
    return $false
  } finally {
    $client.Dispose()
  }
}

if ((Test-TcpPort $PreviewPort) -or (Test-TcpPort $ApiPort)) {
  throw "Isolated preview ports ($PreviewPort / $ApiPort) remain in use; aborting fail-closed."
}

$emuProc = $null
# Persistent Firestore Emulator mode (demo-jansetu-ai on 127.0.0.1:8088, UI on http://127.0.0.1:4000).
# Single whitespace overrides .env in pydantic-settings cleanly and normalizes to None (never live Firestore).
$env:APP_ENV = "development"
$env:DEMO_MODE = "true"
$env:FIREBASE_PROJECT_ID = "demo-jansetu-ai"
$env:FIRESTORE_EMULATOR_HOST = "127.0.0.1:8088"
$env:GOOGLE_APPLICATION_CREDENTIALS = " "
$env:PREVIEW_PORT = "$PreviewPort"
$env:PREVIEW_API_TARGET = "http://127.0.0.1:$ApiPort"

$emuOutLog = Join-Path $stateDir "emulator.out.log"
$emuErrLog = Join-Path $stateDir "emulator.err.log"
$cfOutLog = Join-Path $stateDir "cloudflared.out.log"
$cfErrLog = Join-Path $stateDir "cloudflared.err.log"
$lhrOutLog = Join-Path $stateDir "lhr.out.log"
$lhrErrLog = Join-Path $stateDir "lhr.err.log"
$uvOutLog = Join-Path $stateDir "uvicorn.out.log"
$uvErrLog = Join-Path $stateDir "uvicorn.err.log"
$viteOutLog = Join-Path $stateDir "vite.out.log"
$viteErrLog = Join-Path $stateDir "vite.err.log"
Remove-Item $emuOutLog, $emuErrLog, $cfOutLog, $cfErrLog, $lhrOutLog, $lhrErrLog, $uvOutLog, $uvErrLog, $viteOutLog, $viteErrLog -Force -ErrorAction SilentlyContinue

New-Item -ItemType Directory -Path $emulatorDataDir -Force | Out-Null
$hasExportMetadata = Test-Path (Join-Path $emulatorDataDir "firestore_export\firestore_export.overall_export_metadata")
$emuArgs = "firebase emulators:start --only firestore --project demo-jansetu-ai --export-on-exit .emulator_data"
if ($hasExportMetadata) {
  $emuArgs = "firebase emulators:start --only firestore --project demo-jansetu-ai --import .emulator_data --export-on-exit .emulator_data"
}

Write-Output "1/5 Starting persistent Firestore Emulator (demo-jansetu-ai on 127.0.0.1:8088, UI http://127.0.0.1:4000)..."
$emuProc = Start-Process -FilePath "cmd.exe" `
  -ArgumentList "/c", $emuArgs `
  -WorkingDirectory $root `
  -RedirectStandardOutput $emuOutLog `
  -RedirectStandardError $emuErrLog `
  -WindowStyle Hidden `
  -PassThru

$emuReady = $false
for ($i = 0; $i -lt 60; $i++) {
  if (Test-TcpPort 8088) {
    $emuReady = $true
    break
  }
  Start-Sleep -Milliseconds 500
}
if (-not $emuReady) {
  & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
  throw "Firestore Emulator failed to listen on 127.0.0.1:8088. Check $emuErrLog"
}

if (-not $SkipSeed) {
  if ($SyntheticTestFixtures) {
    Write-Output "2/5 Seeding isolated synthetic e2e_* fixtures into Firestore Emulator..."
    & $pyExe (Join-Path $root "scripts\seed_e2e_emulator.py")
    if ($LASTEXITCODE -ne 0) {
      & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
      throw "seed_e2e_emulator.py failed with exit code $LASTEXITCODE"
    }
  } else {
    Write-Output "2/5 Ensuring all 100 approved schemes from data/reviewed/ are loaded (idempotent)..."
    & $pyExe (Join-Path $root "scripts\ensure_emulator_catalogue.py")
    if ($LASTEXITCODE -ne 0) {
      & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
      throw "ensure_emulator_catalogue.py failed with exit code $LASTEXITCODE"
    }
  }
}

Write-Output "3/5 Opening HTTPS preview tunnel (-> http://127.0.0.1:$PreviewPort)..."
$tunnelProc = $null
$tunnelUrl = $null
$activeProvider = $null

function Start-CloudflareQuickTunnel {
  $toolDir = Join-Path $env:LOCALAPPDATA "jansetu-tools"
  $cfPath = Join-Path $toolDir "cloudflared.exe"
  if (-not (Test-Path $cfPath)) {
    New-Item -ItemType Directory -Path $toolDir -Force | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cfPath -UseBasicParsing
  }
  $p = Start-Process -FilePath $cfPath `
    -ArgumentList "tunnel", "--url", "http://127.0.0.1:$PreviewPort", "--protocol", "http2", "--no-autoupdate" `
    -WorkingDirectory $root `
    -RedirectStandardOutput $cfOutLog `
    -RedirectStandardError $cfErrLog `
    -WindowStyle Hidden `
    -PassThru

  $candidateUrl = $null
  $registered = $false
  for ($i = 0; $i -lt 90; $i++) {
    if (Test-Path $cfErrLog) {
      $cfText = Get-Content -Raw $cfErrLog -ErrorAction SilentlyContinue
      if (-not $candidateUrl -and ($cfText -match "https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")) {
        $candidateUrl = $Matches[0]
      }
      if ($candidateUrl -and ($cfText -match "Registered tunnel connection")) {
        $registered = $true
        break
      }
      if ($cfText -match "failed to request quick Tunnel") {
        break
      }
    }
    Start-Sleep -Milliseconds 500
  }
  if (-not $registered -or -not $candidateUrl) {
    cmd.exe /c "taskkill /PID $($p.Id) /T /F >nul 2>&1" | Out-Null
    return $null
  }
  $cfHost = ([System.Uri]$candidateUrl).Host
  $dnsOk = $false
  for ($d = 0; $d -lt 45; $d++) {
    try {
      $doh = Invoke-RestMethod -Uri "https://cloudflare-dns.com/dns-query?name=$cfHost&type=A" -Headers @{ Accept = "application/dns-json" } -TimeoutSec 4
      if ($doh.Status -eq 0 -and $doh.Answer -and $doh.Answer.Count -gt 0) {
        $dnsOk = $true
        break
      }
    } catch {}
    Start-Sleep -Seconds 1
  }
  if (-not $dnsOk) {
    cmd.exe /c "taskkill /PID $($p.Id) /T /F >nul 2>&1" | Out-Null
    return $null
  }
  return @{ proc = $p; url = $candidateUrl; provider = "cloudflare" }
}

function Start-LocalhostRunTunnel {
  $p = Start-Process -FilePath "ssh.exe" `
    -ArgumentList "-n", "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=20", "-o", "ServerAliveCountMax=3", "-o", "TCPKeepAlive=yes", "-o", "ConnectTimeout=15", "-o", "ExitOnForwardFailure=yes", "-T", "-R", "80:127.0.0.1:$PreviewPort", "nokey@localhost.run" `
    -WorkingDirectory $root `
    -RedirectStandardOutput $lhrOutLog `
    -RedirectStandardError $lhrErrLog `
    -WindowStyle Hidden `
    -PassThru

  for ($i = 0; $i -lt 40; $i++) {
    if (Test-Path $lhrOutLog) {
      $txt = Get-Content -Raw $lhrOutLog -ErrorAction SilentlyContinue
      if ($txt -match "https://[a-z0-9.-]+\.lhr\.life") {
        return @{ proc = $p; url = $Matches[0]; provider = "localhostrun" }
      }
    }
    if ($p.HasExited) { break }
    Start-Sleep -Milliseconds 500
  }
  cmd.exe /c "taskkill /PID $($p.Id) /T /F >nul 2>&1" | Out-Null
  return $null
}

if ($TunnelProvider -eq "cloudflare" -or $TunnelProvider -eq "auto") {
  $cfRes = Start-CloudflareQuickTunnel
  if ($cfRes) {
    $tunnelProc = $cfRes.proc
    $tunnelUrl = $cfRes.url
    $activeProvider = $cfRes.provider
  } elseif ($TunnelProvider -eq "auto") {
    Write-Output "    Cloudflare Quick Tunnel DNS unavailable within 45s; switching to localhost.run HTTPS SSH tunnel..."
  }
}

if (-not $tunnelUrl -and ($TunnelProvider -eq "localhostrun" -or $TunnelProvider -eq "auto")) {
  $lhrRes = Start-LocalhostRunTunnel
  if ($lhrRes) {
    $tunnelProc = $lhrRes.proc
    $tunnelUrl = $lhrRes.url
    $activeProvider = $lhrRes.provider
  }
}

if (-not $tunnelUrl -or -not $tunnelProc) {
  & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
  throw "Could not establish an active HTTPS preview tunnel. Check $cfErrLog and $lhrErrLog"
}

Write-Output "    Assigned HTTPS URL ($activeProvider): $tunnelUrl"

Write-Output "4/5 Building production PWA with same-origin /api proxy + generating QR..."
$env:VITE_API_BASE_URL = ""
$env:VITE_PUBLIC_APP_URL = $tunnelUrl
Push-Location $frontendDir
try {
  cmd.exe /c "npm run build < nul"
  if ($LASTEXITCODE -ne 0) { throw "Frontend production build failed." }
} finally {
  Pop-Location
}

& node (Join-Path $root "scripts\generate_pwa_qr.mjs") $tunnelUrl (Join-Path $root "data\qr")
if ($LASTEXITCODE -ne 0) {
  & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
  throw "QR code generation failed."
}

Write-Output "5/5 Starting isolated FastAPI backend ($ApiPort) & Vite PWA preview ($PreviewPort)..."
$env:FRONTEND_ORIGINS = "$tunnelUrl,http://127.0.0.1:$PreviewPort,http://localhost:$PreviewPort"
$uvProc = Start-Process -FilePath $pyExe `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$ApiPort", "--proxy-headers" `
  -WorkingDirectory $backendDir `
  -RedirectStandardOutput $uvOutLog `
  -RedirectStandardError $uvErrLog `
  -WindowStyle Hidden `
  -PassThru

$viteProc = Start-Process -FilePath "cmd.exe" `
  -ArgumentList "/c", "npm.cmd run preview -- --host 127.0.0.1 --port $PreviewPort" `
  -WorkingDirectory $frontendDir `
  -RedirectStandardOutput $viteOutLog `
  -RedirectStandardError $viteErrLog `
  -WindowStyle Hidden `
  -PassThru

$localReady = $false
for ($i = 0; $i -lt 40; $i++) {
  if ((Test-TcpPort $ApiPort) -and (Test-TcpPort $PreviewPort)) {
    $localReady = $true
    break
  }
  Start-Sleep -Milliseconds 500
}
if (-not $localReady) {
  & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
  throw "Local isolated backend/preview failed to listen. Check $uvErrLog and $viteErrLog"
}

$monitorProc = Start-Process -FilePath "powershell.exe" `
  -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "tunnel_monitor.ps1") `
  -WorkingDirectory $root `
  -WindowStyle Hidden `
  -PassThru

@{
  mode = "emulator"
  persistent_data_dir = $emulatorDataDir
  tunnel_provider = $activeProvider
  tunnel_url = $tunnelUrl
  preview_port = $PreviewPort
  api_port = $ApiPort
  monitor_pid = $monitorProc.Id
  tunnel_pid = $tunnelProc.Id
  emulator_pid = if ($emuProc) { $emuProc.Id } else { $null }
  uvicorn_pid = $uvProc.Id
  vite_pid = $viteProc.Id
  started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json | Set-Content -Path $pidFile -Encoding UTF8

# End-to-end HTTPS probe through the public tunnel URL with fail-closed emulator assertion
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$verified = $false
$lastProbeErr = $null
for ($attempt = 0; $attempt -lt 15; $attempt++) {
  try {
    $htmlRes = Invoke-WebRequest -Uri "$tunnelUrl/" -UseBasicParsing -TimeoutSec 10
    $manifestRes = Invoke-WebRequest -Uri "$tunnelUrl/manifest.webmanifest" -UseBasicParsing -TimeoutSec 10
    $swRes = Invoke-WebRequest -Uri "$tunnelUrl/sw.js" -UseBasicParsing -TimeoutSec 10
    $healthRes = Invoke-WebRequest -Uri "$tunnelUrl/api/v1/health?probe=true" -UseBasicParsing -TimeoutSec 10
    $healthObj = $healthRes.Content | ConvertFrom-Json
    if (
      -not $healthObj.demo_mode -or
      -not $healthObj.dependencies.firestore_emulator -or
      $healthObj.dependencies.firestore_auth_mode -ne "emulator"
    ) {
      throw "Isolation check failed: preview health did not report demo_mode+emulator! ($($healthRes.Content))"
    }
    if (
      $htmlRes.StatusCode -eq 200 -and
      $manifestRes.StatusCode -eq 200 -and
      $swRes.StatusCode -eq 200 -and
      $healthRes.StatusCode -eq 200
    ) {
      $verified = $true
      Write-Output "VERIFIED HTTPS PREVIEW ONLINE:"
      Write-Output "  PROVIDER: $activeProvider"
      Write-Output "  HTTPS_URL: $tunnelUrl"
      Write-Output "  MANIFEST_HTTP: $($manifestRes.StatusCode) ($($manifestRes.Content.Length) bytes)"
      Write-Output "  SW_HTTP: $($swRes.StatusCode) (Cache-Control=$($swRes.Headers['Cache-Control']))"
      Write-Output "  HEALTH_JSON: $($healthRes.Content)"
      Write-Output "  QR_PNG: $(Join-Path $root 'data\qr\jansetu-pwa-qr.png')"
      Write-Output "  QR_SVG: $(Join-Path $root 'data\qr\jansetu-pwa-qr.svg')"
      break
    }
  } catch {
    $lastProbeErr = $_.Exception.Message
    if ($lastProbeErr -match "Isolation check failed") {
      & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
      throw $lastProbeErr
    }
    ipconfig /flushdns | Out-Null
    Start-Sleep -Seconds 2
  }
}

if (-not $verified) {
  & (Join-Path $PSScriptRoot "stop_https_preview.ps1") | Out-Null
  throw "Public HTTPS tunnel verification failed for $tunnelUrl ($lastProbeErr)."
}

if ($KeepAlive) {
  Write-Output "KEEPALIVE_ACTIVE: Tunnel watchdog (PID=$($monitorProc.Id)) remains open until stopped."
  while ($monitorProc -and -not $monitorProc.HasExited) {
    Start-Sleep -Seconds 5
  }
}
