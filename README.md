# Soqit.uz

> **Berganingiz sizniki** — O'zbekiston uchun bepul narsalar almashish platformasi.

[![Web](https://img.shields.io/badge/web-soqit.uz-2ea44f)](https://soqit.uz)
[![Android](https://img.shields.io/badge/android-v1.2.6-3DDC84?logo=android)](https://soqit.uz)
[![iOS](https://img.shields.io/badge/iOS-MVP-007AFF?logo=apple)](https://soqit.uz)

---

## Loyiha haqida

Soqit — pulsiz almashish platformasi:

- Foydalanuvchi keraksiz narsasini ro'yxatdan o'tkazadi (rasm + tavsif + shahar)
- Boshqa foydalanuvchi ko'rib, chat orqali bog'lanadi
- Topshirib oladilar — pul yo'q, sotuv yo'q, vositachi yo'q

**12 kategoriya · 14 viloyat · 3 til (uz/ru/en) · 18+**

---

## Komponentlar

| Platform | Status | Stack |
|----------|--------|-------|
| Web | [Jonli](https://soqit.uz) | Flask + vanilla JS (single HTML) |
| Android | v1.2.6 internal soak | Java, AGP 8.1.4, minSdk 24, targetSdk 35 |
| iOS | MVP scaffolded | Swift 5.9 + SwiftUI, iOS 16+ ([`soqit-ios`](https://github.com/samironlineservice-ui/soqit-ios)) |
| Backend | Production | Python 3.12 + Flask + gunicorn + SQLite |

---

## Repository tarkibi

```
.
├── CLAUDE.md                  Loyiha operating manual (to'liq kontekst)
├── PLAY_STORE_SUBMISSION.md   Play Store form javoblari
├── README_AUTO_UPDATE.md      CLAUDE.md auto-update tizimi
├── SAVOB_admin.html           Admin panel (reference)
├── SAVOB_sayt.html            Public web app (reference)
├── savob_server.py            Flask backend (reference)
├── sms_service.py             Eskiz SMS modul (reference)
├── manifest.json              PWA manifest
├── .work/                     Server fayllar eng so'nggi nusxa
└── .claude/                   Claude Code preferences + slash commands
```

> ⚠️ **Manba kodning canonical nusxasi** production VPS'da (`/opt/soqit/` + `/opt/soqit-app/`). Bu repo asosan reference va Android source snapshot uchun.

---

## To'liq dokumentatsiya

Loyihaning HAR JIHATI — arxitektura, server yo'llari, build buyruqlari, xavfsizlik standartlari, decision log — [`CLAUDE.md`](./CLAUDE.md) faylida.

Yangi developer kelganda: avval **CLAUDE.md o'qing** (30 daqiqa).

---

## Aloqa

- Web: [soqit.uz](https://soqit.uz)
- Admin: [@soqit_uzadmin](https://t.me/soqit_uzadmin) (Telegram)
- Email: qadriyatmedia@gmail.com

---

**License:** Proprietary — barcha huquqlar Soqit.uz egasiga tegishli.
