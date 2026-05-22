# ════════════════════════════════════════════════════════════
#  Soqit DB — OFFSITE BACKUP (VPS -> shu kompyuter)
#  VPS 45.138.159.36 dagi backup.sh ni ishga tushiradi (sqlite3
#  ".backup" — WAL-aware), keyin eng yangi nusxani shu Desktop'ga
#  ko'chiradi. Windows Scheduled Task "Soqit DB Offsite Backup"
#  buni har kuni chaqiradi.
# ════════════════════════════════════════════════════════════
$VPS   = 'root@45.138.159.36'
$dest  = 'C:\Users\User\Desktop\soqit-backups'
$keep  = 30   # backup'lar necha kun saqlansin
$ts    = Get-Date -Format 'yyyyMMdd-HHmmss'
$local = Join-Path $dest "savob_$ts.db"
$logf  = Join-Path $dest 'backup.log'

if (-not (Test-Path $dest)) { New-Item -ItemType Directory -Path $dest -Force | Out-Null }

function Log($msg) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $msg" | Add-Content -Path $logf -Encoding utf8
}

try {
    # 1. VPS'da yangi backup yaratish (backup.sh ichida sqlite3 .backup bor)
    ssh -o BatchMode=yes -o ConnectTimeout=15 $VPS '/opt/soqit/backup.sh'
    if ($LASTEXITCODE -ne 0) { throw "ssh backup.sh xatosi (exit $LASTEXITCODE)" }

    # 2. Eng so'nggi backup faylini aniqlash
    $latest = (ssh -o BatchMode=yes -o ConnectTimeout=15 $VPS 'ls -t /opt/soqit/backups/savob_*.db' | Select-Object -First 1)
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($latest)) {
        throw "VPS backup fayli topilmadi"
    }
    $latest = $latest.Trim()

    # 3. Shu kompyuterga ko'chirish
    scp -o BatchMode=yes -o ConnectTimeout=15 "${VPS}:$latest" $local
    if ($LASTEXITCODE -ne 0) { throw "scp xatosi (exit $LASTEXITCODE)" }

    # 4. Yuklangan faylni tekshirish
    if (-not (Test-Path $local) -or (Get-Item $local).Length -lt 1024) {
        throw "Backup fayli juda kichik yoki yo'q"
    }
    $size = (Get-Item $local).Length

    # 5. $keep kundan eski lokal backup'larni o'chirish
    Get-ChildItem $dest -Filter 'savob_*.db' |
        Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$keep) } |
        Remove-Item -Force -ErrorAction SilentlyContinue

    Log "OK    savob_$ts.db  ($size bayt)  <- $latest"
    Write-Output "Backup OK: $local ($size bayt)"
}
catch {
    Log "XATO  $_"
    Write-Output "Backup XATO: $_"
    exit 1
}
