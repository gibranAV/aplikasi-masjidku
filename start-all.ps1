# start-all.ps1 — menyalakan Django + Falak + Ngrok sekaligus.
# Cara pakai:  powershell -ExecutionPolicy Bypass -File .\start-all.ps1
# Opsional    : powershell -File .\start-all.ps1 -FalakDir "D:\skyfield-falak-api" -NgrokUrl "xxx.ngrok-free.dev"

param(
    # Lokasi clone skyfield-falak-api (yang punya .venv sendiri).
    [string]$FalakDir = "$PSScriptRoot\..\skyfield-falak-api",
    # Domain statis ngrok (opsional, dari dashboard ngrok). Kosongkan = URL acak.
    [string]$NgrokUrl = ""
)

$Root = $PSScriptRoot
Write-Host "== Masjid ku : start-all ==" -ForegroundColor Cyan

# --- 1. Django (port 8000) ---
if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "[1/3] Django sudah jalan di 8000" -ForegroundColor Green
} else {
    Write-Host "[1/3] Menyalakan Django (8000)…" -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root'; .venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000"
}

# --- 2. Falak (port 5000) ---
if (Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "[2/3] Falak sudah jalan di 5000" -ForegroundColor Green
} elseif (Test-Path "$FalakDir\.venv\Scripts\python.exe") {
    Write-Host "[2/3] Menyalakan Falak (5000)…" -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FalakDir'; .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 5000"
} else {
    Write-Host "[2/3] PERINGATAN: Falak tidak ditemukan di '$FalakDir'." -ForegroundColor Red
    Write-Host "      Clone & siapkan: git clone https://github.com/avivw/skyfield-falak-api" -ForegroundColor Red
    Write-Host "      (python -m venv .venv && pip install -r requirements.txt)" -ForegroundColor Red
}

# --- 3. Ngrok (HTTPS) ---
if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
    Write-Host "[3/3] ngrok belum terpasang — lewati (Mode A/LAN tetap bisa)." -ForegroundColor DarkYellow
} elseif (Get-NetTCPConnection -LocalPort 4040 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "[3/3] Ngrok sudah jalan." -ForegroundColor Green
} else {
    Write-Host "[3/3] Menyalakan Ngrok…" -ForegroundColor Yellow
    $ngArgs = if ($NgrokUrl) { "http 8000 --url=$NgrokUrl" } else { "http 8000" }
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok $ngArgs"
    Start-Sleep -Seconds 5
}

# --- Tampilkan URL publik ---
try {
    $t = Invoke-RestMethod "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 8
    $pub = ($t.tunnels | Where-Object { $_.proto -eq 'https' }).public_url
    Write-Host ""
    Write-Host "URL HP : $pub" -ForegroundColor Cyan
    Write-Host "LAN HP : http://$( (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like '192.168.*' -or $_.IPAddress -like '10.*' } | Select-Object -First 1).IPAddress ):8000" -ForegroundColor DarkCyan
} catch {
    Write-Host "Ngrok aktif tapi API lokal belum siap — cek jendela ngrok untuk URL." -ForegroundColor DarkYellow
}
Write-Host "Selesai. Jangan lupa: Sleep laptop = Never, & cron NotifSholat aktif." -ForegroundColor Green
