$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Starting FLOODLINE backend (http://localhost:8000) and frontend (http://localhost:5173)..." -ForegroundColor Cyan

$BackendJob = Start-Job -ScriptBlock {
    param($Dir)
    Set-Location "$Dir\backend"
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
} -ArgumentList $Root

$FrontendJob = Start-Job -ScriptBlock {
    param($Dir)
    Set-Location "$Dir\frontend"
    npm run dev
} -ArgumentList $Root

Write-Host "Backend URL:  http://localhost:8000" -ForegroundColor Green
Write-Host "Frontend URL: http://localhost:5173" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Yellow

try {
    while ($true) {
        Receive-Job $BackendJob -ErrorAction SilentlyContinue
        Receive-Job $FrontendJob -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
} finally {
    Stop-Job $BackendJob, $FrontendJob -ErrorAction SilentlyContinue
    Remove-Job $BackendJob, $FrontendJob -ErrorAction SilentlyContinue
}
