---
description: To'liq backup yaratish (DB + uploads + config + arxiv + hash)
---

Soqit.uz to'liq production backup. Quyidagi qadamlar:

## 1. Database backup

```bash
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db ".backup /tmp/manual_backup_$(date +%Y%m%d-%H%M%S).db"'
```

## 2. Uploads papkasi

```bash
ssh root@45.138.159.36 'cd /opt/soqit && tar czf /tmp/uploads_$(date +%Y%m%d-%H%M%S).tar.gz uploads/'
```

Hajm odatda 100-500 MB (item rasmlari).

## 3. Configuration files

```bash
ssh root@45.138.159.36 'cd / && tar czf /tmp/config_$(date +%Y%m%d-%H%M%S).tar.gz \
  /opt/soqit/.env \
  /opt/soqit/savob_server.py \
  /opt/soqit/SAVOB_sayt.html \
  /opt/soqit/SAVOB_admin.html \
  /opt/soqit/sms_service.py \
  /opt/soqit/privacy.html \
  /opt/soqit/terms.html \
  /etc/nginx/sites-enabled/soqit \
  /etc/nginx/sites-enabled/img.soqit.uz \
  /etc/systemd/system/soqit.service \
  /etc/letsencrypt/live/soqit.uz \
  --exclude="venv" --exclude="__pycache__"'
```

## 4. Android keystore (CRITICAL — once-only artifact)

```bash
# Already at /opt/soqit-app/keystore/soqit-release.jks
# Backup to safe encrypted storage:
ssh root@45.138.159.36 'cp /opt/soqit-app/keystore/soqit-release.jks /tmp/keystore_$(date +%Y%m%d).jks'
ssh root@45.138.159.36 'cp /opt/soqit-app/keystore.properties /tmp/keystore_props_$(date +%Y%m%d).txt'
```

## 5. Hash compute

```bash
ssh root@45.138.159.36 'cd /tmp && sha256sum manual_backup_*.db uploads_*.tar.gz config_*.tar.gz keystore_*.jks > backup_hashes_$(date +%Y%m%d).txt'
```

## 6. Local download

SCP'ni ishlat (foydalanuvchi tasdiqlasin):

```bash
mkdir -p ~/Desktop/soqit-backups/$(date +%Y%m%d)
scp 'root@45.138.159.36:/tmp/manual_backup_*.db' ~/Desktop/soqit-backups/$(date +%Y%m%d)/
scp 'root@45.138.159.36:/tmp/uploads_*.tar.gz' ~/Desktop/soqit-backups/$(date +%Y%m%d)/
scp 'root@45.138.159.36:/tmp/config_*.tar.gz' ~/Desktop/soqit-backups/$(date +%Y%m%d)/
scp 'root@45.138.159.36:/tmp/keystore_*.jks' ~/Desktop/soqit-backups/$(date +%Y%m%d)/
scp 'root@45.138.159.36:/tmp/backup_hashes_*.txt' ~/Desktop/soqit-backups/$(date +%Y%m%d)/
```

## 7. Verify hashes

```bash
cd ~/Desktop/soqit-backups/$(date +%Y%m%d)
sha256sum -c backup_hashes_*.txt
# expected: all "OK"
```

## 8. Cleanup VPS /tmp

```bash
ssh root@45.138.159.36 'rm /tmp/manual_backup_*.db /tmp/uploads_*.tar.gz /tmp/config_*.tar.gz /tmp/keystore_*.jks /tmp/backup_hashes_*.txt'
```

## 9. Cloud upload (ixtiyoriy — Google Drive)

```
Foydalanuvchidan rclone konfiguratsiya kerak:
rclone copy ~/Desktop/soqit-backups/$(date +%Y%m%d)/ gdrive:Soqit-Backups/$(date +%Y%m%d)/
```

## ⚠️ Eslatmalar

- **Keystore — eng muhim fayl.** Yo'qolsa Play Store update qila olmaysiz va ilovani qaytadan publish qilish kerak (yangi installs, eski user'lar yangilanmaydi).
- **DB backup encryption** — agar pulga olamiz, GPG bilan shifrlash tavsiya etiladi (`gpg --symmetric` user-supplied password)
- **Cron backup** har 6 soatda ham mavjud (`/opt/soqit/backups/` da, 7 kun saqlanadi) — bu manual backup'dan boshqacha
- **Test restore** — har oyda kamida 1 marta test environmentga restore qilib ko'ring (DB'ni yangidan ochib, ma'lumotlar borligini tekshirish)
