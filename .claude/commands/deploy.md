---
description: Production'ga deploy qilish (backup → build → upload → reload → health check)
---

Soqit.uz uchun production deploy. **Foydalanuvchidan tasdiq olganingizdan keyin** quyidagi qadamlarni bajaring. Har destruktiv qadamga tasdiq kerak:

## 1. Pre-flight checks

- CLAUDE.md ni o'qing — joriy versiya raqamlari
- `Desktop\soqit-final\` da yangi AAB tayyormi tekshiring (yoki yangi build qilish kerakmi)
- Foydalanuvchidan deploy turi so'rang:
  - **Web** (HTML/Python o'zgarishi) — `/opt/soqit/SAVOB_sayt.html` yoki `savob_server.py`
  - **Android** (APK/AAB Play Store'ga) — Play Console upload (avtomatlashtirilmaydi)
  - **Server config** (nginx) — `/etc/nginx/sites-enabled/soqit`

## 2. Backup

Foydalanuvchi turidan qat'i nazar, **avval backup**:

```bash
# Web/server backup
ssh root@45.138.159.36 'cp /opt/soqit/savob_server.py /root/savob_server.bak.$(date +%Y%m%d-%H%M%S).py'
ssh root@45.138.159.36 'cp /opt/soqit/SAVOB_sayt.html /root/SAVOB_sayt.bak.$(date +%Y%m%d-%H%M%S).html'

# DB backup (manual)
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db ".backup /opt/soqit/_backups/predeploy_$(date +%Y%m%d-%H%M%S).db"'

# Nginx backup
ssh root@45.138.159.36 'cp /etc/nginx/sites-enabled/soqit /root/soqit.nginx.bak.$(date +%Y%m%d-%H%M%S)'
```

## 3. Diff/preview

O'zgarishni `diff -u` orqali ko'rsating, foydalanuvchi tasdiqlasin.

## 4. Apply

- Web frontend: `mv` orqali HTML/Python qayta yozish
- Server: `systemctl reload soqit` (gunicorn graceful reload, downtime'siz)
- Nginx: `nginx -t && systemctl reload nginx` (avval validate)

## 5. Health check

```bash
# Soqit service ishlayaptimi
ssh root@45.138.159.36 'systemctl is-active soqit nginx'

# API smoke test
curl -sS -o /dev/null -w "API: %{http_code} (%{time_total}s)\n" https://soqit.uz/api/items?limit=1

# Login flow test (replace creds — never log)
# curl -X POST -H 'Content-Type: application/json' -d '{...}' https://soqit.uz/api/login

# Last 5 server log
ssh root@45.138.159.36 'journalctl -u soqit -n 5 --no-pager'
```

## 6. CLAUDE.md yangilash

- TUGATILDI ga deploy yozuvi qo'sh
- SESSIYA TARIXI ga sana + tafsilot
- Update count +1, Last auto-update yangi sana

## 7. Rollback yo'li

Agar deploy buzilsa:

```bash
ssh root@45.138.159.36 'cp /root/savob_server.bak.<ts>.py /opt/soqit/savob_server.py && systemctl reload soqit'
ssh root@45.138.159.36 'cp /root/SAVOB_sayt.bak.<ts>.html /opt/soqit/SAVOB_sayt.html'
```

## ⚠️ Deploy qilmaslik shartlari

- Agar `lint` 6+ critical xato chiqarsa
- Agar `gradle build` muvaffaqiyatsiz bo'lsa
- Agar `systemctl reload nginx` syntax xato qaytarsa
- Agar foydalanuvchi tasdiqlamasa
- Agar Cloudflare cache'da nimadir muammoli bo'lsa (HTML uchun no-cache headers shart)

## Android Play Store deploy

**Avtomatlashtirilmaydi** (Google account 2FA kerak). Foydalanuvchiga ko'rsat:
- AAB: `Desktop\soqit-final\soqit-app-v1.0.0.aab`
- mapping.txt: deobfuscation file
- Play Console URL: https://play.google.com/console
- Avval **Internal/Closed track** ga upload, beta testdan keyin Production
