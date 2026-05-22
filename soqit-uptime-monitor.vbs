' Soqit Uptime Monitor — yashirin ishga tushirgich.
' PowerShell skriptini console oynasisiz ishga tushiradi (har 15 daqiqada).
CreateObject("WScript.Shell").Run _
  "powershell.exe -NonInteractive -NoProfile -ExecutionPolicy Bypass -File ""C:\Users\User\Desktop\soqit-mobile\soqit-uptime-monitor.ps1""", _
  0, True
