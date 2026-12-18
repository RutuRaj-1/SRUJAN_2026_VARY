$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$pyExe = Join-Path $root "backend\.venv\Scripts\python.exe"
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$e2eDir = Join-Path $root "e2e"

# Isolate automated E2E strictly to Firestore Emulator & demo project
$env:FIREBASE_PROJECT_ID = "demo-jansetu-ai"
$env:GOOGLE_APPLICATION_CREDENTIALS = ""
$env:DEMO_MODE = "true"
$env:APP_ENV = "test"

$apiPort = if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { 8012 } else { 8000 }
$env:PREVIEW_PORT = "4173"
$env:PREVIEW_API_TARGET = "http://127.0.0.1:$apiPort"

& $pyExe (Join-Path $root "scripts\seed_e2e_emulator.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$uvProc = Start-Process -FilePath $pyExe -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$apiPort" -WorkingDirectory $backendDir -PassThru -NoNewWindow
$viteProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "preview", "--", "--host", "127.0.0.1", "--port", "4173" -WorkingDirectory $frontendDir -PassThru -NoNewWindow

$exitCode = 1
try {
  for ($i = 0; $i -lt 40; $i++) {
    try {
      $r1 = Invoke-WebRequest -Uri "http://127.0.0.1:$apiPort/api/v1/health" -UseBasicParsing -TimeoutSec 2
      $r2 = Invoke-WebRequest -Uri "http://127.0.0.1:4173/" -UseBasicParsing -TimeoutSec 2
      if ($r1.StatusCode -eq 200 -and $r2.StatusCode -eq 200) { break }
    } catch {}
    Start-Sleep -Milliseconds 500
  }

  Push-Location $e2eDir
  & npx.cmd playwright test
  $exitCode = $LASTEXITCODE
  Pop-Location
} finally {
  if ($uvProc -and -not $uvProc.HasExited) { Stop-Process -Id $uvProc.Id -Force -ErrorAction SilentlyContinue }
  if ($viteProc -and -not $viteProc.HasExited) {
    cmd.exe /c "taskkill /PID $($viteProc.Id) /T /F" | Out-Null
  }
  & $pyExe (Join-Path $root "scripts\seed_e2e_emulator.py") --cleanup | Out-Null
}
exit $exitCode
