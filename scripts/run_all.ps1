# ClaimDesk launcher: backend + all three frontends in four windows.
# Usage:  .\scripts\run_all.ps1
$root = Split-Path -Parent $PSScriptRoot

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; python -m uvicorn app.main:app --port 8000"
Start-Sleep -Seconds 2
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\apps\customer-app'; npm run dev"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\apps\ops-app'; npm run dev"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\apps\garage-app'; npm run dev"

Write-Host ""
Write-Host "ClaimDesk is starting:"
Write-Host "  Backend API   -> http://localhost:8000  (docs at /docs)"
Write-Host "  Customer app  -> http://localhost:3000"
Write-Host "  Ops app       -> http://localhost:3001"
Write-Host "  Garage Desk   -> http://localhost:3002"
