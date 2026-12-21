$ErrorActionPreference = "Stop"

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process -PassThru -NoNewWindow -WorkingDirectory "$PSScriptRoot\backend" `
    -FilePath "$PSScriptRoot\backend\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000"

Write-Host "Starting Nuxt 3+ frontend on http://localhost:3000 ..." -ForegroundColor Green
try {
    Set-Location "$PSScriptRoot\frontend"
    npm run dev
}
finally {
    if ($backend -and -not $backend.HasExited) {
        Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    }
}
