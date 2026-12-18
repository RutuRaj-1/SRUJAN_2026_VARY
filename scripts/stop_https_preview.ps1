$ErrorActionPreference = "SilentlyContinue"
$stateDir = Join-Path $env:TEMP "jansetu-https-preview"
$pidFile = Join-Path $stateDir "pids.json"

function Stop-ProcessTreeById([int]$ProcessId) {
  if ($ProcessId -gt 0) {
    cmd.exe /c "taskkill /PID $ProcessId /T /F >nul 2>&1" | Out-Null
  }
}

if (Test-Path $pidFile) {
  try {
    $state = Get-Content -Raw $pidFile | ConvertFrom-Json
    foreach ($prop in @("tunnel_pid", "cloudflared_pid", "vite_pid", "uvicorn_pid", "emulator_pid")) {
      $val = $state.$prop
      if ($val) {
        Stop-ProcessTreeById ([int]$val)
      }
    }
    Write-Output "Stopped tracked HTTPS preview processes."
  } catch {
    Write-Warning "Could not parse $pidFile; falling back to isolated preview port cleanup."
  }
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

# Cleanup strictly isolated preview/emulator ports (4175 Vite Preview, 8010 Preview API, 8088/4000/9150 Emulator)
# Never touches port 8000 or 5173 dev servers.
foreach ($port in @(4175, 8010, 8088, 4000, 9150)) {
  $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  foreach ($conn in $conns) {
    if ($conn.OwningProcess -gt 0) {
      Stop-ProcessTreeById ([int]$conn.OwningProcess)
    }
  }
}

Write-Output "JANSETU AI temporary HTTPS preview stopped (isolated ports 4175, 8010, 8088 clear)."
