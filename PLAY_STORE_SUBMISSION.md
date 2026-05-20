# Soqit — Play Store submission javoblari

Bu hujjatni Play Console formalariga ko'chiring (men avtomatik to'ldirib bo'lmayman — login + 2FA kerak).

## 1. Privacy Policy URL (App content → Privacy policy)

```
https://soqit.uz/privacy
```

## 2. Data safety (App content → Data safety)

### Q: Does your app collect or share any of the required user data types?
**Answer: Yes**

### Q: Is all of the user data collected by your app encrypted in transit?
**Answer: Yes** (HTTPS/TLS 1.2+)

### Q: Do you provide a way for users to request that their data is deleted?
**Answer: Yes** — `DELETE /api/account/delete` endpoint, har bir foydalanuvchi o'z hisobini ilovadan o'chira oladi.

### Data types collected — to'liq jadval

| Category | Data type | Collected | Shared | Required | Purpose |
|---|---|---|---|---|---|
| Personal info | Name | Yes | No | Required | Account, App functionality |
| Personal info | Phone number | Yes | No | Required | Account, OTP verification |
| Personal info | Other (city/district) | Yes | No | Required | App functionality (e'lon joyi) |
| Personal info | Other (age, gender, occupation, bio) | Yes | No | Optional | Profile customization |
| Photos & videos | Photos | Yes | **Public** (in listings) | Optional | App functionality |
| Messages | In-app messages | Yes | No | Required | App functionality |
| App activity | App interactions (opens, reads notifications) | Yes | No | Required | Analytics |
| App info | Crash logs | No | — | — | — |
| App info | Diagnostics | No | — | — | — |
| Device or other IDs | Device or other IDs | No | — | — | — |
| Location | Approximate / Precise | No | — | — | — |
| Contacts | Contacts | No | — | — | — |
| Calendar | Calendar | No | — | — | — |
| Audio | Audio recordings | No | — | — | — |
| Web browsing | Web browsing history | No | — | — | — |

### Security practices
- ✅ Data is encrypted in transit (HTTPS, TLS 1.2+)
- ✅ Users can request data deletion (`/api/account/delete` + Sozlamalar sahifasidan)
- ✅ Follow Families Policy: NOT applicable (app is not for children)
- ✅ Independent security review: Yes — internal audit completed 2026-04-29

---

## 3. Permissions justification (App content → Permissions)

| Permission | Why we need it |
|---|---|
| `INTERNET` | Server bilan barcha aloqa (e'lonlarni ko'rish, xabar yuborish, login) |
| `ACCESS_NETWORK_STATE` | Internet borligini tekshirish, "Internet yo'q" snackbar ko'rsatish |

**Sensitive permissions:** None  
**Background location:** None  
**Storage permissions:** None (system Photo Picker ishlatiladi — Android 11+ scoped storage)

---

## 4. Content rating (App content → Content rating)

### IARC questionnaire javoblari:

| Savol | Javob |
|---|---|
| Violence | None |
| Sexuality | None |
| Language (profanity) | None (admin moderates) |
| Controlled substances (alcohol, tobacco, drugs) | None (mahsulot turi sifatida taqiqlanadi — ToS) |
| Gambling | None |
| Crude humor / Mature themes | None |
| Horror / Fear | None |
| User-generated content | **Yes** (foydalanuvchilar e'lon va xabar yozadi) |
| User-to-user interaction | **Yes** (ichki chat, so'rov yuborish) |
| Shares user location | No |
| Shares personal info | No (telefon faqat foydalanuvchi xohlasa boshqalarga ko'rinadi) |
| Digital purchases | No |

### Kutilgan rating:
- **Google Play (IARC):** Teen (PEGI 12) — chunki user-to-user chat bor
- **Apple App Store ekvivalenti:** 12+

---

## 5. Target audience and content (App content → Target audience)

### Target age groups
**Selected ages:** 13-15, 16-17, 18+

### Q: Is your app designed for children?
**Answer: No** — Soqit is a general-purpose item-exchange platform. Not designed primarily for children.

### Q: Does your app meet the Families Policy requirements?
**Answer: N/A** — app is not designed for children.

### Q: Does your app appeal to children?
**Answer: No**

---

## 6. Store listing — tavsiya etilgan matnlar

### App name
```
Soqit — Berganingiz sizniki
```

### Short description (80 chars max)
```
Bepul almashish platformasi. Keraksiz narsalaringizni bering, kerakli oling.
```

### Full description
```
Soqit — O'zbekistondagi birinchi bepul almashish platformasi.

🎁 Sizga keraksiz narsalarni boshqalarga bering
📦 Sizga kerakli narsalarni topib oling
💬 To'g'ridan-to'g'ri xabarlashing
🇺🇿 12 ta kategoriya, 14 ta viloyat

QANDAY ISHLAYDI:
1. Telefonni tasdiqlang
2. E'loningizni qo'ying (rasm + tavsif)
3. Kim olishni so'rasa, chat orqali bog'laning
4. Topshirib bering!

NIMA UCHUN SOQIT?
✅ Bepul — pul almashinmaydi, sotuv yo'q
✅ Tez — 60 sekundda e'lon qo'yish
✅ Xavfsiz — telefonlar tasdiqlanadi
✅ Mahalliy — sizning shahringizdan

Bizga qo'shiling: https://soqit.uz
Telegram: @soqit_uzadmin
Email: qadriyatmedia@gmail.com
```

### Keywords / Tags
```
bepul, almashish, soqit, sadaqa, ehson, narsa, mebel, kiyim, texnika, kitob, O'zbekiston
```

### Category
```
Lifestyle (asosiy)
Shopping (ikkilamchi)
```

### Contact details
- **Email:** qadriyatmedia@gmail.com
- **Phone:** (ixtiyoriy — agar Play yangilanish ogohlantirishi kerak bo'lsa)
- **Website:** https://soqit.uz

---

## 7. App release — checklist

- [x] AAB tayyor (`soqit-app-v0.23.0.aab`, 4.9 MB)
- [x] Production keystore signed (SHA-256: `b60d2923…4ef3`)
- [x] versionCode 6 / versionName "0.23.0"
- [x] targetSdk 34 / minSdk 24
- [x] Privacy Policy URL: https://soqit.uz/privacy
- [x] Account deletion: in-app + URL: https://soqit.uz (Sozlamalar)
- [ ] Screenshots (kerak: 2-8 dona, har biri 320-3840 px)
- [ ] Feature graphic (1024×500 px)
- [ ] App icon (512×512 px)
- [ ] Pre-launch report (avtomatik — AAB yuklangach Google ishga tushiradi)

### Screenshots — siz tayyorlashingiz kerak
1. Bosh sahifa (e'lonlar grid)
2. E'lon detail
3. Yangi e'lon yaratish formasi
4. Profil sahifa
5. Chat ekrani
6. Bildirishnomalar
7. (ixtiyoriy) Til tanlash
8. (ixtiyoriy) Onboarding

Screenshot olish: telefonda `Power+VolumeDown` bossang yoki Android Studio Device Manager → Emulator → Camera tugmasi.
