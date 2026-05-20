---
description: Loyihaning joriy holatini ko'rsat (server, DB, oxirgi log'lar, active TODO'lar)
---

Soqit.uz loyihasining joriy holatini batafsil ko'rsat. Quyidagilarni parallel tekshir va Uzbek tilida hisobot ber:

1. **Server holati** — `systemctl status soqit nginx` orqali (parallel SSH)
2. **API health** — `curl https://soqit.uz/api/items?limit=1` (HTTP 200 kutiladi, vaqt < 500ms)
3. **CDN health** — `curl -I https://img.soqit.uz/og-image.png` (HTTP 200)
4. **DB row counts** — users, active items, messages, otp_codes, notifications, requests
5. **Disk + RAM** — `df -h /` va `free -h` (free disk > 2GB, free RAM > 100MB)
6. **SSL cert expire** — soqit.uz va img.soqit.uz cert qachon tugaydi (kunlar)
7. **Last 5 nginx 401/500 errors** — tail va awk
8. **Last build outputs** — `/opt/soqit-app/app/build/outputs/` da AAB/APK mavjudmi va versionCode/versionName
9. **CLAUDE.md JARAYONDA** bo'limidan joriy active focus
10. **TaskList** — joriy sessiya task'lari (agar bor bo'lsa)

**Output format** — qisqa table + 1-2 jumla diagnoz:

```
🟢 SERVER:    soqit.service active, nginx active
🟢 API:       /api/items 200 (45ms)
🟢 CDN:       img.soqit.uz 200
🟢 DB:        12 users, 37 active items
🟡 RESOURCES: 7.8GB free disk, 542MB free RAM (tight)
🟢 SSL:       89 days remain (renews via certbot cron)
🔴 ERRORS:    3 x 500 in last hour (see /tmp/lint.log)
🟢 BUILD:     v1.0.0 (versionCode 9), AAB 5.05MB, APK 3.35MB
🎯 FOCUS:     Faza-B B3 — password hashing migration

Diagnoz: server sog'lom, faqat 3 ta server xatosi tekshirish kerak.
```

Agar biror sohada muammo aniqlansa — aniq qaytarish komandasi taklif qiling.
