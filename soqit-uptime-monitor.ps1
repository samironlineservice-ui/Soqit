# ════════════════════════════════════════════════════════════
#  Soqit — UPTIME MONITOR (Desktop)
#  Har 15 daqiqada https://soqit.uz/api/stats ni tekshiradi.
#  Sayt yiqilsa Windows bildirishnomasi chiqaradi + log yozadi.
#  Faqat holat o'zgarganda bildiradi (UP<->DOWN) — spam yo'q.
#  Scheduled Task "Soqit Uptime Monitor" buni .vbs orqali chaqiradi.
# ════════════════════════════════════════════════════════════
$url    = 'https://soqit.uz/api/stats'
$dir    = 'C:\Users\User\Desktop\soqit-monitor'
$logf   = Join-Path $dir 'uptime.log'
$statef = Join-Path $dir 'uptime.state'

if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }

function Notify($title, $text, $level) {
    # $level: 'Warning' (yiqildi) yoki 'Info' (tiklandi)
    try {
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $ni = New-Object System.Windows.Forms.NotifyIcon
        if ($level -eq 'Warning') {
            $ni.Icon = [System.Drawing.SystemIcons]::Warning
            $tip = [System.Windows.Forms.ToolTipIcon]::Warning
        } else {
            $ni.Icon = [System.Drawing.SystemIcons]::Information
            $tip = [System.Windows.Forms.ToolTipIcon]::Info
        }
        $ni.Visible = $true
        $ni.ShowBalloonTip(20000, $title, $text, $tip)
        Start-Sleep -Seconds 12
        $ni.Dispose()
    } catch {}
}

$prev = 'UNKNOWN'
if (Test-Path $statef) { $prev = (Get-Content $statef -Raw).Trim() }

$ts     = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
$status = 'DOWN'
$detail = ''
try {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $r  = Invoke-WebRequest -Uri $url -TimeoutSec 20 -UseBasicParsing
    $sw.Stop()
    if ($r.StatusCode -eq 200 -and $r.Content -match '"ok"\s*:\s*true') {
        $status = 'UP'
        $detail = "HTTP 200  $([math]::Round($sw.Elapsed.TotalSeconds,2))s"
    } else {
        $detail = "HTTP $($r.StatusCode) - javob kutilmagan"
    }
} catch {
    $detail = "ulanmadi - $($_.Exception.Message)"
}

"$ts  $status  $detail" | Add-Content -Path $logf -Encoding utf8
Set-Content -Path $statef -Value $status -Encoding utf8 -NoNewline

if ($status -eq 'DOWN' -and $prev -ne 'DOWN') {
    Notify 'soqit.uz ISHLAMAYAPTI' "Sayt javob bermayapti.`n$detail" 'Warning'
}
elseif ($status -eq 'UP' -and $prev -eq 'DOWN') {
    Notify 'soqit.uz tiklandi' 'Sayt yana normal ishlayapti.' 'Info'
}

# Log faylni cheklash (oxirgi 1500 qator)
$lines = @(Get-Content $logf -ErrorAction SilentlyContinue)
if ($lines.Count -gt 2000) {
    $lines | Select-Object -Last 1500 | Set-Content -Path $logf -Encoding utf8
}
