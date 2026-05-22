<!-- Auto-updated: 2026-05-07 by Claude Code (session 4 — iOS MVP scaffolding) -->

# 🎁 SOQIT.UZ — CLAUDE CODE OPERATING MANUAL

> **Last auto-update:** 2026-05-22 (UTC+5)
> **Update count:** 5
> **Maintained by:** Claude Code (auto-update on each session — see "META" section at the bottom)
> **Project root:** `C:\Users\User\Desktop\soqit-mobile\`
> **Sister project:** `C:\Users\User\Desktop\soqit-ios\` — native iOS app (Swift+SwiftUI, MVP scaffolded 2026-05-07; o'z `CLAUDE.md` fayli bor)

---

## ⚡ QUICK CONTEXT (3 sekunda holat tushunish)

Soqit.uz — O'zbekiston uchun bepul narsalar almashish platformasi. **Web** (https://soqit.uz) jonli ishlamoqda; **Android v1.2.6** (versionCode 17, targetSdk 35) Play Store internal track soak'da; **iOS MVP** kod yozildi (`soqit-ios/`, 28 fayl, build Mac kutilmoqda). Barcha Play Store talablari bajarilgan. AAB joyi: `Desktop\soqit-final-v1.2.6-sdk35\`.

## 🎯 ACTIVE FOCUS (hozir nima ustida ishlayapmiz)

**Ikki yo'nalish parallel:**
1. **Android v1.2.6 internal soak** kutilmoqda (eslatma agent **2026-05-08 09:00 Tashkent**, ID `trig_01VVEmeGWTMKk4gXh4HTmRsY`). User'da test ketyapti, bug list keladi.
2. **iOS MVP kod tayyor** (`Desktop\soqit-ios\`) — Swift+SwiftUI, iOS 16+, 5 ekran (Login/Home/ItemDetail/PostItem/Chat) + auth + UGC + 3-step register. Build uchun Mac kerak (Xcode 15+); user'da hozircha Mac yo'q. Backend bir xil (`uz.soqit.app` bundle ID, hech qanday server o'zgarish kerak emas).
Keyingi: Android soakdan keyin production promotion yoki v1.2.7 bug fix; investor outreach; Mac topib iOS compile.

---

## 📌 LOYIHA HAQIDA

**Soqit** — "berganingiz sizniki" (Uzbek: "what you give returns to you") — pulsiz almashish platformasi:

- Foydalanuvchi keraksiz narsasini ro'yxatdan o'tkazadi (rasm + tavsif + shahar)
- Boshqa foydalanuvchi ko'rib, chat orqali bog'lanadi
- Topshirib oladilar — pul yo'q, sotuv yo'q, vositachi yo'q
- 12 ta kategoriya, 14 ta viloyat (O'zbekiston bo'ylab)
- 18+ uchun (ToS), Telegram orqali admin moderatsiya: `@soqit_uzadmin`

**Slogan (uz/ru/en):** "Berganingiz sizniki" / "Передайте — получите взамен" / "Give freely, gain karma"

**Auditoriya:** O'zbek + Rus tilli foydalanuvchilar (English ham — uchinchi)

**Muvaffaqiyat metrikasi:** har oyda topshirilgan e'lonlar soni (sotilmagan, balki haqiqatan kimgadir berilgan)

---

## 🌐 INFRASTRUKTURA

### Domenlar va serverlar

| Komponent | Manzil | Vazifa |
|-----------|--------|--------|
| Asosiy sayt | `https://soqit.uz` (Cloudflare → 45.138.159.36) | Web ilova + REST API |
| Rasmlar CDN | `https://img.soqit.uz` (Cloudflare → 45.138.159.36) | Static images via nginx |
| Production VPS | `45.138.159.36` (vps09540.eskiz.uz, Ubuntu 24.04) | Backend + Android build host |
| Telegram | `@soqit_uzadmin` | Admin/support kanali |
| Email | `qadriyatmedia@gmail.com` | Support, Eskiz SMS, Play Console owner |

### Authentication credentials

> ⚠️ **MUHIM:** Hech qanday parol bu faylga yozilmagan. Quyidagilar **qayerda saqlanishi** ko'rsatilgan:

| Secret | Saqlash joyi | Hech qachon |
|--------|--------------|-------------|
| `SOQIT_AUTH_SECRET` (HMAC token signing) | `/opt/soqit/.env` (chmod 600) | Plain text yozma, git commit qilma |
| `ESKIZ_EMAIL`, `ESKIZ_PASSWORD` (SMS) | `/opt/soqit/.env` | --- |
| `ADMIN_PW` (admin panel) | `/opt/soqit/.env` | --- |
| Android keystore parollar | `/opt/soqit-app/keystore.properties` (root only) | --- |
| Production keystore | `/opt/soqit-app/keystore/soqit-release.jks` (PKCS12, 2048-bit RSA, valid to 2051) | **NEVER REGENERATE** |
| nginx admin Basic Auth | `/etc/nginx/.htpasswd_admin` | --- |

Qulay tashqi parol menejer (Bitwarden, 1Password) tavsiya etiladi `qadriyatmedia@gmail.com` master akkauntiga.

### Tashqi xizmatlar

| Service | Status | Notes |
|---------|--------|-------|
| Cloudflare | Active | TLS termination, WAF, DDoS, no-cache HTML |
| Let's Encrypt | Auto-renew via certbot | Cert 2026-04-28 → 2026-07-27 (90 kunlik) |
| Eskiz SMS | Active | OTP for registration; `sms_service.py` |
| Google Play Console | **Pending first upload** | Account: qadriyatmedia@gmail.com |
| Firebase | **Not yet integrated** | Faza-B B6 — Crashlytics |
| Yandex Metrika | **Not yet integrated** | Faza-B B7 — analytics |
| MobSF security scan | **Not yet run** | Faza-B/C — needs Docker on VPS |

---

## 💻 TEXNOLOGIYA STACK

### Backend (`/opt/soqit/`)

- **Runtime:** Python 3.12 in `/opt/soqit/venv`
- **Framework:** Flask 3.x + flask-cors
- **Server:** gunicorn 25 (2 workers, 120s timeout, 127.0.0.1:5000)
- **DB:** SQLite at `/opt/soqit/savob.db` (~148 KB, 10 tables, indexed)
- **Auth:** HMAC-SHA256 stateless tokens (60-day TTL via `SOQIT_AUTH_SECRET`)
- **Image processing:** Pillow (JPEG + WebP variants, max 1920px)
- **SMS:** Eskiz (`sms_service.py` — `send_sms()`, `send_otp()`)
- **Single file:** `savob_server.py` (~56 KB, 1346 lines)

### Frontend (Web)

- **Stack:** Single static HTML — `SAVOB_sayt.html` (~130 KB, 1841 lines)
- Vanilla JavaScript ES5, no framework, no build step
- Inline CSS with custom properties (CSS variables)
- localStorage for auth (`sq_token`, `sq_user`)
- 3-language i18n inline in JS (uz/ru/en strings table)
- Fetch-based API client: `api(path, method, body, cb)`

### Mobile (Android — native Java)

- **Language:** Java (no Kotlin)
- **AGP:** 8.1.4 / Gradle 8.2 / JDK 17
- **minSdk 24** (Android 7.0+) / **targetSdk 34** (Android 14)
- **applicationId:** `uz.soqit.app`
- **Package layout:** `uz.soqit.app.{adapter, api, fragment, model, util, view}` — 59 .java files, 14 Activities
- **Libraries:** AppCompat 1.6.1, Material 1.11.0, RecyclerView 1.3.2, OkHttp 4.12 + logging-interceptor, Gson 2.10, Glide 4.16, Lottie 6.3, CircleImageView 3.1
- **Build:** ProGuard/R8 (minify + shrinkResources), V2 signature scheme, PKCS12 keystore
- **Output:** AAB ~5.0 MB / universal APK ~3.35 MB

### DevOps

- **systemd:** `soqit.service` (gunicorn, restart-always)
- **nginx:** vhosts `soqit` + `img.soqit.uz`; rate limits: OTP 3/min, auth 10/min, mutations 60/min
- **Backup:** `/opt/soqit/backup.sh` — sqlite `.backup` to `/opt/soqit/backups/savob_<ts>.db` har 6 soatda; 7 kun saqlanadi
- **TLS:** certbot auto-renew (`/etc/cron.d/certbot`)
- **Logs:** `journalctl -u soqit`, `/var/log/nginx/{access,error}.log` + `/var/log/nginx/img.soqit.uz.{access,error}.log`
- **Build host:** Same VPS — Android SDK at `/opt/android-sdk`, Gradle at `/opt/gradle-8.2`

---

## 📂 LOYIHA STRUKTURASI

### Mahalliy (`C:\Users\User\Desktop\soqit-mobile\`)

```
.
├── CLAUDE.md                       ← bu fayl (auto-maintained)
├── README_AUTO_UPDATE.md           ← bu tizim qanday ishlaydi
├── PLAY_STORE_SUBMISSION.md        ← Play Store form javoblari
├── SAVOB_admin.html                ← admin panel HTML (reference copy)
├── SAVOB_sayt.html                 ← public web app HTML (reference copy)
├── savob_server.py                 ← Flask backend (eski reference copy)
├── sms_service.py                  ← Eskiz SMS module (reference copy)
├── manifest.json, logo.png, ...    ← static assets reference
├── soqit-skelet-v0.18.1.apk        ← eski test APK
├── soqit-skelet-v0.19.0.apk        ← oldingi test APK
├── .claude/
│   ├── settings.local.json         ← Claude Code preferences
│   └── commands/                   ← custom slash commands
│       ├── status.md
│       ├── deploy.md
│       └── backup.md
└── .work/                          ← server fayllar eng so'nggi nusxa
    ├── SAVOB_admin.html
    ├── SAVOB_sayt.html             ← yangi (1840 qator, token-auth + zombie-session guard)
    ├── savob_server.py             ← yangi (1346 qator, HMAC token auth)
    ├── privacy.html, terms.html
```

> ⚠️ **Bu papka Android source code'ni o'z ichiga olmaydi** — faqat APK output va HTML/Python reference nusxalari. Real Android source `/opt/soqit-app/` da (VPS).

> ⚠️ **Git emas** — bu papkada `.git/` yo'q. Versiya nazorati VPS'da fayl backup'lari orqali (`/root/*.bak.<ts>`).

### Server — `/opt/soqit/` (Backend + Web)

```
/opt/soqit/
├── savob_server.py             ← jonli backend
├── SAVOB_sayt.html             ← jonli web app (Flask `send_file('/')`)
├── SAVOB_admin.html            ← admin panel
├── privacy.html, terms.html    ← Play Store talabi
├── manifest.json, sw.js, logo.png  ← PWA
├── savob.db                    ← SQLite (17 user, 11 item, 22 msg — seed-data tozalandi 2026-05-21)
├── .env                        ← secrets (chmod 600)
├── backup.sh                   ← cron har 6 soatda
├── backups/                    ← oxirgi 7 kunlik DB
├── _backups/                   ← qo'lda olingan zaxiralar
├── uploads/items/              ← item rasmlari (.jpg + .webp)
├── venv/                       ← Python virtualenv
└── sms_service.py
```

### Server — `/opt/soqit-app/` (Android source)

```
/opt/soqit-app/
├── build.gradle, settings.gradle, gradle.properties
├── keystore.properties         ← signing config (root only)
├── keystore/soqit-release.jks  ← production signing key
└── app/
    ├── build.gradle            ← versionCode 9 / versionName "1.0.0"
    └── src/main/
        ├── AndroidManifest.xml ← INTERNET + ACCESS_NETWORK_STATE only
        ├── java/uz/soqit/app/  ← 59 .java files
        │   ├── api/Api.java         ← OkHttp + auth + SSL pinning
        │   ├── adapter/             ← 12 RecyclerView adapters
        │   ├── fragment/            ← Home, Profile, ChatList, Favorites, Onboarding
        │   ├── model/Chat.java
        │   ├── util/                ← Prefs, Validators, Categories, Cities, ImageCompressor, ...
        │   ├── view/OtpEditText.java
        │   ├── SoqitApp.java        ← Application — Api.init()
        │   └── *Activity.java       ← 14 Activities
        └── res/
            ├── layout/, values/, values-ru/, values-en/
            ├── menu/, anim/, font/, mipmap-*, xml/
```

### Database schema (SQLite)

```
users        : id, name, phone (unique), city, password (bcrypt; eski SHA-256 lazy upgrade), avatar (unused), rating, blocked, age, gender, job, bio, created
items        : id, title, description, category, city, district, user_id, user_name, images (json), status, views, created
messages     : id, from_id, to_id, item_id, text, is_read, from_name, to_name, created
requests     : id, from_id, to_id, item_id, message, status, from_name, created
otp_codes    : id, phone, code, verify_token, created, expires, attempts, verified, used
notifications: id, user_id, type, title, body, item_id, from_user_id, read, created
settings     : key (pk), value, updated
reports      : id, reporter_id, target_type ('listing'|'user'), target_id, reason, description, created_at, status — UGC
blocks       : id, blocker_id, blocked_id (UNIQUE pair), created_at — UGC
deletion_requests: id, phone, reason, language, ip, user_agent, created_at, status — Play Store /delete-account
```

---

## ⚠️ MUHIM QOIDALAR

### ALWAYS DO ✅

1. **Production tegishidan oldin backup ol** — `cp file file.bak.$(date +%Y%m%d-%H%M%S)`
2. **Diff/preview ko'rsat** — har destruktiv qadamdan oldin foydalanuvchiga
3. **Foydalanuvchidan tasdiq so'ra** — agar qadam destruktiv yoki ko'p ta'sirli bo'lsa
4. **Auth tokenlardan foydalan** — har API chaqiriqda `Authorization: Bearer <token>`
5. **Parametrized SQL** — har bir DB operatsiyasida `?` placeholder, hech qachon string concat
6. **Input clipping** — `clip_str(v, n)` orqali (savob_server.py'dagi helper)
7. **Image dedup** — file SHA topib, eski rasmni `delete_image_file()` bilan yo'q qil
8. **Token-based auth** — `require_auth()` helper'idan foydalanish, hech qachon client-supplied user_id'ga ishonma
9. **Backup'larni saqla** — `/root/*.bak.<ts>` formatda, ro'lback uchun
10. **CHANGELOG yangila** — bu CLAUDE.md ning RECENT ACTIVITY LOG bo'limi

### NEVER DO ❌

1. **Plain text parol fayllarda** — har doim `.env` yoki keystore.properties (chmod 600)
2. **`/.git` yoki `.env` commit qilma** — `.gitignore` da bo'lishi kerak (agar repo bo'lsa)
3. **Production keystore'ni qayta yaratma** — `/opt/soqit-app/keystore/soqit-release.jks` o'lganda hammasi yo'qoladi
4. **`apk install`'siz Play upload qilma** — har AAB'ni avval real qurilmada test qilish
5. **Hardcoded URL** — har doim `BuildConfig.API_URL` (Android) yoki Flask `url_for()`
6. **MD5/SHA-1 hashing** — passwords uchun bcrypt yoki argon2id (hozir SHA-256, Faza-B B3 da migrate)
7. **Exposed `/admin`** — har doim Basic Auth + token auth ikki qatlam
8. **Skip lint errors** — release build oldida `gradle lint` o'tishi shart
9. **`--no-verify` git commit** — hooks'ni chetlash xavfsizlik teshikiga olib keladi
10. **`rm -rf` parametrsiz** — har doim aniq yo'l ko'rsat
11. **Cloudflare cache HTML uchun bermaslik** — backend'da `Cache-Control: no-cache` shart (HTML)

### CODING STANDARDS

| Til | Naming | Indent | Quotes | Notes |
|-----|--------|--------|--------|-------|
| Python | snake_case (functions/vars), CONSTANT (constants), CamelCase (classes) | 4 spaces | Single `'` | f-strings, type hints not enforced |
| Java | camelCase (vars/methods), PascalCase (classes), CONSTANT (final) | 4 spaces | Double `"` | Avoid `var`, prefer explicit types |
| JavaScript (HTML) | camelCase, kebab-case (CSS classes) | 2 spaces | Single `'` | ES5 only — no arrow funcs, no `let`/`const` in this codebase |
| XML (Android) | snake_case (ids), camelCase (attrs) | 4 spaces | Double `"` | `@string/...` for all user-visible text |
| Bash | lower_case | 4 spaces | Double `"` | `set -e`, quote variables |

**File naming:**
- Python: `snake_case.py`
- Java: `PascalCase.java`
- HTML/CSS: `kebab-case.html`
- Resources: `snake_case.xml`

**Comments:**
- Default: yozma. Faqat WHY noobvyali bo'lsa (xidden constraint, bug workaround)
- WHAT'ni izohlamayman — kod o'zi aytadi

---

## 🔐 XAVFSIZLIK STANDARTI

| Layer | Standard |
|-------|----------|
| Transport | HTTPS only, TLS 1.2+, HSTS preload, no plain HTTP |
| Auth | HMAC-SHA256 stateless tokens, 60-day TTL, `Authorization: Bearer` |
| Headers | CSP locked-down (default-src 'self'), X-Frame-Options DENY, X-Content-Type-Options nosniff |
| Rate limiting | nginx `limit_req`: OTP 3/min, auth 10/min, mutations 60/min |
| SQL | parametrized only, no string concat |
| XSS | `esc()` / `escAttr()` helpers in HTML; no `innerHTML` with user data |
| Passwords | SHA-256 (currently — to be replaced by argon2id in Faza-B B3) |
| Mobile signing | V2 (V3+ deferred), 2048-bit RSA |
| SSL pinning | OkHttp CertificatePinner with 7 SPKI pins (LE intermediates + ISRG roots + DigiCert backup) |
| Sensitive paths | `/.env`, `/.git`, `*.bak`, `*.old`, `*.backup`, `*.sql`, `*.swp` → 444 |
| Manifest | `allowBackup=false`, `dataExtractionRules` configured, all non-launcher activities `exported=false` |

---

## 📊 LOYIHA STATUSI

### ✅ TUGATILDI (oxirgi sessiya 2026-05-04 — investor pages)

**Investor pages deploy (`https://soqit.uz/investors/*`):**
- 5 ta URL jonli: `/investors` (landing), `/investors/deck-en`, `/investors/deck-uz`, `/investors/deck-en.pdf`, `/investors/deck-uz.pdf`
- Pure static via nginx — Flask'ga teginmadi (`location ^~ /investors` `root /opt/soqit/static`)
- Clean URL: `try_files $uri $uri.html $uri/index.html =404`
- Cache: HTML 1h, PDF 1d; CF edge HIT tasdiqlandi
- Security headers (CSP, HSTS, XCTO) parent server{}'dan inherit (`expires` add_header'ni buzmaydi)
- Landing'dagi `Soqit-Pitch-Deck.{pdf,html}` linklari `deck-en.{pdf,html}` ga sed orqali yangilandi
- Backups: `/opt/soqit-backups/soqit-nginx-enabled-pre-investors-20260504_132923.conf`, `investors-index-pre-sed-20260504_132444.html`

**Discovered + fixed:** `/etc/nginx/sites-enabled/soqit` — symlink emas, alohida fayl. `sites-available` drift edi (security bloklar va `/logo.png` faqat `enabled`'da bor edi). Birinchi reload 404 berdi — sabab shu. Tuzatildi: `enabled`'ga to'g'ri yozildi, `available` `enabled`'dan sync qilindi (memory'ga saqlandi: `project_nginx_config_drift.md`).

### ✅ TUGATILDI (sessiya 2026-04-30 → 2026-05-02)

**Auth + onboarding redesign:**
- Auth ekranlari to'q yashil (#0F2818) OLX uslubida (Login/Register/Forgot)
- Google Sign-In tugma UI tayyor (disabled, "TEZ ORADA" badge — keyingi sprint'da real ulanish)
- Forgot password to'liq oqim (sayt + Android, `/api/password/reset`)
- Registration soddalashdi: 5 maydon → 3 (telefon + ism + parol; viloyat/shahar/parol2 olib tashlandi)
- bcrypt parol hashing (eski SHA-256 → opportunistic upgrade on login)

**UGC (Google Play MAJBURIY):**
- `reports` + `blocks` jadvallari (server)
- `/api/report`, `/api/block`, `/api/unblock`, `/api/blocked-users` endpoint'lar
- Sayt: e'lon detalida 🚩, profil modal'da Report+Block, dropdown'da Bloklangan ro'yxat
- Android: ItemDetail/Chat/UserProfile 3-dot menu (PopupMenu/Toolbar), `BlockedUsersActivity`, `ReportBlockHelper`, Settings'da link
- Admin: "Shikoyatlar" tab (filter/status/actions), shikoyat detal modal (`showReport`)
- Filterlash: bloklangan user'larning items + chats yashirin (server-side ikki tomonlama)
- Admin "Bloklash" → blocked user darhol 403 (mavjud token bekor)

**Foydalanuvchi xususiyatlari:**
- `UserProfileActivity` (boshqa user profilini ko'rish, "Xabar yozish" + Report/Block)
- Kameradan rasm olish (Android `PostItemActivity` + AlertDialog chooser + FileProvider)
- Seller card to'liq tappable (chevron + ripple)
- ItemDetail apostrof bug fix (`openProfMod(uid)` faqat ID)
- Vaqt bug fix: yangi e'lon "5 soat oldin" yo'q (UTC → local migration)
- Profile redesign: guest-mode dark green, logged-in oq menu

**Web kontent (3 til, Play Store talabi):**
- `/privacy` — privacy.html 3 tilli (uz/ru/en, hash routing)
- `/terms` — terms.html 3 tilli
- `/delete-account` — DataSafety MAJBURIY (deletion request form + DB log)
- Sayt va Android'dagi linklar `/terms` va `/privacy` URL'larga yo'naltirilgan

**Play Store readiness:**
- Target SDK **35** (Aug 2025 talabi) — AGP 8.1.4 saqlandi (variant A muvaffaqiyatli)
- versionCode evolyutsiyasi: 9 (v1.0.0) → 17 (v1.2.6) — har release +1
- Production AAB + universal APK + mapping.txt: `Desktop\soqit-final-v1.2.6-sdk35\`
- Imzo SHA-256 har versiyada `b60d2923...4ef3` (production keystore stabil)
- Android Developer Verification (ADI token, March 2026 rollout) — paket nomi `uz.soqit.app` rasman tasdiqlandi 2026-05-01
- Google Play test bypass (reviewer uchun): phone `+998900000001` / SMS `123456` / login parol `Test1234!` (savob_server.py qator 49–53 + send-otp/verify-otp/login bypass)

**Admin paneli:**
- User delete (cascade — items+images+messages+requests+notifications+blocks+reports+otp_codes)
- Reports tab (filter pending/reviewed/resolved + 1-click status + actions)
- User detail items table — har e'lon "Ko'rish" tugma + clickable row → e'lon detal panel

### 🔄 JARAYONDA

- v1.2.6 internal track soak (1 hafta sinov) — eslatma agent 2026-05-08 ga sozlangan; user'da hozir test ketyapti, bug list keladi
- Real qurilmada edge-to-edge xulqi sinov (Android 15, auth ekranlar status bar overlap potensialligi)
- **iOS MVP** — kod tayyor (`Desktop\soqit-ios\`), Mac topib Xcode'da compile + simulator sinov kutilmoqda. Birinchi compile'da kichik xatolar (deprecated API, async issue) ehtimoli bor — Mac'da 30 daqiqada tuzatiladi

### ⏳ REJADA (priority order)

1. **Play Store internal → Production track** (1 hafta soak'dan keyin)
2. **iOS — Mac topib Xcode'da compile** (yangi project, drag-drop `SoqitApp/`, simulator test, App Store Connect setup)
3. **Real Google Sign-In integratsiyasi** (UI tayyor, OAuth Client ID + sayt SDK + Android GoogleSignInClient + `/api/login/google` endpoint; iOS uchun ham parallel qo'shiladi)
4. **Admin "Akkaunt o'chirish so'rovlari" tab** (hozir SQL/journal orqali — UX yaxshilash)
5. **B4** — Lint warnings sweep (~142 warnings)
6. **B6** — Firebase Crashlytics (hozir hech qanday crash analytics yo'q; iOS'ga ham)
7. **B7** — Yandex Metrika integration (iOS'ga ham)
8. **B8** — MobSF static + dynamic scan
9. **B9** — Unit tests (Android + iOS)
10. **AGP 8.1.4 → 8.5+** (compileSdk 35 uchun rasman tavsiya)
11. **APK Signature Scheme v3+** (polish)
12. **Firebase App Check / Play Integrity** (anti-abuse)
13. **iOS push notifications** (APNs + Firebase Cloud Messaging)

---

## 🐛 MA'LUM MUAMMOLAR

| # | Muammo | Severity | Status | Plan |
|---|--------|----------|--------|------|
| 1 | Eski 45+ ta items.created UTC formatda (yangi e'lonlar local) | LOW | OPEN | Migratsiya tasdiq bilan: `UPDATE items SET created = datetime(created, '+5 hours')` |
| 2 | Edge-to-edge (Android 15) — auth ekranlar status bar ortida content overlap potensiali | LOW | NEEDS-DEVICE-TEST | v1.2.6 internal soak'da real qurilmada sinov |
| 3 | AGP 8.1.4 + compileSdk 35 — soft warning ("Use newer AGP") | LOW | DEFERRED | Faza-B AGP 8.5+ upgrade (alohida sprint) |
| 4 | 142 lint warnings (UnusedResources × 25, Overdraw × 23, HardcodedText × 18) | MED | OPEN | Faza-B B4 sweep |
| 5 | Crashlytics yo'q | LOW | OPEN | Faza-B B6 |
| 6 | Yandex Metrika yo'q | LOW | OPEN | Faza-B B7 |
| 7 | Unit testlar 0 | LOW | OPEN | Faza-C |
| 8 | APK signature scheme faqat V2 | LOW | OPEN | Polish |
| 9 | App Check / Play Integrity yo'q | LOW | OPEN | Faza-C |

---

## 🎯 STANDART ISH JARAYONI

Yangi vazifa kelganda Claude Code ushbu qadamlarni bajaradi:

1. **CLAUDE.md o'qi** (avtomatik) — joriy holatni tushunish
2. **Vazifani aniqla** — bu kichikmi (autonomous), o'rta (proposal kerak), yoki kattami (multi-stage)?
3. **Tavakkalni baholash** — destruktivmi (production fayl, DB, deploy)? Agar ha — backup + diff + tasdiq.
4. **TaskCreate** — agar 3+ qadam yoki uzoq vazifa bo'lsa
5. **Bajarish** — har destruktiv qadamdan oldin foydalanuvchiga ko'rsat
6. **Verify** — qaytarish testi (curl, lint, build)
7. **CLAUDE.md ni yangila** — RECENT ACTIVITY LOG va status
8. **Foydalanuvchiga summary** — qisqa, faqat asosiy

**Auto mode'da ham:** destruktiv qadamlar (DB drop, force push, production rewrite) tasdiqsiz bajarilmaydi.

---

## 💬 MULOQOT STILI

- **Til:** Uzbek (Latin) — javoblar Uzbekcha
- **Tone:** Tezkor, aniq, professional. Ortiqcha summary'siz.
- **Format:** Tablitsa va ro'yxat (bullet) yaxshi; uzun paragraflar emas
- **Code samples:** Kod blocklarida til ko'rsat (` ```bash `, ` ```python `)
- **Emoji:** Ehtiyotkorlik bilan ishlat — bo'lim sarlavhalarida (📌, ⚠️) OK; har qatorda yo'q
- **Texnik terminlar:** Inglizcha qoldiriladi (deploy, build, lint) — tarjima qilish chalkashtiradi
- **Qisqartmalar:** "VPS", "AAB", "APK", "TLS" — tushuntirilmasdan ishlatish OK
- **Markdown:** rendered to'liq (jadval, code, link)

---

## 🆘 ACILDA — KO'P UCHRAYDIGAN BUYRUQLAR

### Server bilan ishlash

```bash
# Server holati
ssh root@45.138.159.36 'systemctl status soqit nginx'
ssh root@45.138.159.36 'journalctl -u soqit -n 100 --no-pager'

# Restart soqit (~1-2s downtime — soqit.service'da ExecReload YO'Q, `reload` ISHLAMAYDI)
ssh root@45.138.159.36 'systemctl restart soqit'

# Nginx config test + reload
ssh root@45.138.159.36 'nginx -t && systemctl reload nginx'

# Disk + RAM
ssh root@45.138.159.36 'df -h / ; free -h'

# Live log tail
ssh root@45.138.159.36 'tail -f /var/log/nginx/access.log'

# Last 401 errors (auth issues)
ssh root@45.138.159.36 'tail -2000 /var/log/nginx/access.log | awk "\$9==401"'
```

### Build va deploy

```bash
# Android release build (~7 daqiqa)
ssh root@45.138.159.36 'cd /opt/soqit-app && /opt/gradle-8.2/bin/gradle clean bundleRelease assembleRelease --no-daemon'

# Outputs
ssh root@45.138.159.36 'ls -la /opt/soqit-app/app/build/outputs/{bundle/release,apk/release,mapping/release}/'

# Universal APK from AAB
ssh root@45.138.159.36 'java -jar /opt/bundletool/bundletool.jar build-apks \
  --bundle=/opt/soqit-app/app/build/outputs/bundle/release/app-release.aab \
  --output=/tmp/app.apks --mode=universal \
  --ks=/opt/soqit-app/keystore/soqit-release.jks \
  --ks-pass=pass:"$(grep storePassword /opt/soqit-app/keystore.properties | cut -d= -f2-)" \
  --ks-key-alias="$(grep keyAlias /opt/soqit-app/keystore.properties | cut -d= -f2-)" \
  --key-pass=pass:"$(grep keyPassword /opt/soqit-app/keystore.properties | cut -d= -f2-)"'

# APK signature verify
ssh root@45.138.159.36 '/opt/android-sdk/build-tools/34.0.0/apksigner verify --print-certs /opt/soqit-app/app/build/outputs/apk/release/app-release.apk'

# Server backend deploy (HTML / Python)
# 1. backup, 2. upload, 3. systemctl reload (only for .py)
```

### Database

```bash
# Manual backup
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db ".backup /opt/soqit/_backups/manual_$(date +%Y%m%d-%H%M%S).db"'

# Row counts
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db "SELECT (SELECT COUNT(*) FROM users) AS users, (SELECT COUNT(*) FROM items WHERE status=\"active\") AS active_items, (SELECT COUNT(*) FROM messages) AS msgs;"'

# Schema dump
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db ".schema"'

# Restore from backup (DESTRUCTIVE — confirm!)
# ssh root@45.138.159.36 'systemctl stop soqit && cp /opt/soqit/backups/savob_<ts>.db /opt/soqit/savob.db && systemctl start soqit'

# Top 5 most-active users
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db "SELECT u.name, COUNT(i.id) AS items FROM users u LEFT JOIN items i ON u.id=i.user_id GROUP BY u.id ORDER BY items DESC LIMIT 5;"'
```

### Debugging

```bash
# Live API smoke test
curl -sS https://soqit.uz/api/items?limit=2 | python -m json.tool

# Login test (replace phone+pass)
curl -sS -X POST -H 'Content-Type: application/json' -d '{"phone":"998XXXXXXXXX","password":"..."}' https://soqit.uz/api/login

# CDN test
curl -I https://img.soqit.uz/og-image.png

# Find a user's recent activity
ssh root@45.138.159.36 'sqlite3 /opt/soqit/savob.db "SELECT * FROM messages WHERE from_id=4 OR to_id=4 ORDER BY id DESC LIMIT 10;"'

# Service errors in last hour
ssh root@45.138.159.36 'journalctl -u soqit --since "1 hour ago" -p err --no-pager'
```

---

## 📈 SESSIYA TARIXI (oxirgi 5 ta)

| Sana | Sessiya davomida nima qilindi | Natija |
|------|-------------------------------|--------|
| 2026-04-29 | Faza-A: production v1.0.0 build chain (lint, sign, bundletool); Faza-B B1 (splash) + B2 (SSL pinning); CLAUDE.md system yaratildi | AAB+APK ready, 7 SPKI pins active, docs sistema yoqildi |
| 2026-04-30 → 05-02 | **Sessiya 2 — Play Store launch readiness:** auth redesign (yashil OLX, Google btn UI), forgot password, simplified register, UserProfileActivity, kamera chooser, vaqt UTC bug fix, terms/privacy 3 til, `/delete-account`, target SDK 35, UGC (report+block sayt+Android+admin), bloklangan user to'liq cheklov, Google Play test bypass, Android Developer Verification (ADI token) — paket nomi tasdiqlandi | v1.2.6 (versionCode 17) AAB tayyor; sayt jonli; admin paneli kengaytirildi; reviewer test creds `+998900000001`/`Test1234!`/`123456` |
| 2026-05-04 | **Sessiya 3 — Investor pages deploy:** 5 URL static via nginx (`/investors`, `/investors/deck-{en,uz}{,\.pdf}`); landing PDF linklari sed; nginx `^~ /investors` block; clean URL try_files; security headerlar inherit; CF edge cached. Discovered + fixed: `sites-enabled/soqit` regular file (not symlink) — `available` drift edi; ikkalasi sync qilindi. | 5/5 URL 200; CF HIT; backups olindi; memory yozildi (`project_nginx_config_drift.md`, `project_investor_pages.md`) |
| 2026-05-07 | **Sessiya 4 — iOS MVP scaffolding:** alohida loyiha `Desktop\soqit-ios\` yaratildi. Stack: Swift 5.9 + SwiftUI + iOS 16+ + URLSession async/await + Keychain. 28 fayl: API layer (Endpoints/Models/APIClient — Android Api.java mirror), Auth (Keychain+AuthManager, HMAC bearer), Theme/Categories/Cities/L10n/Validators/DateFormatting helpers, Auth screens (Login + 3-step Register + ForgotPassword), Home (search + 12 chips + 2-col grid), ItemDetail (image pager + seller card + Report/Block menu), PostItem (PhotosPicker + camera + base64), Chat (5s polling + bubbles), Profile (guest hero + authed). Backend hech qanday o'zgartirilmadi — bundle ID `uz.soqit.app` Android bilan parity. Build Mac'da kechiktirildi (user'da Mac yo'q). | 28 .swift fayl + CLAUDE.md + README; memory yozildi (`project_soqit_ios.md`) |
| 2026-05-22 | **Sessiya 5 — Loyiha auditi + 6 muammo fix:** CTO/PM/dasturchi nuqtai nazaridan to'liq audit. Backend 10 ta tuzatish deploy: Bug A (routelar `app.run()` ortida → oxiriga ko'chirildi), Bug B (`delete_account` blocks+reports cascade), Bug C (blok bo'lsa xabar/so'rov 403), Bug D (`request.json or {}`), Bug E (view increment dedup), SQLite WAL, **yangi `POST /api/items/<id>/status`** (done — North Star), `/api/stats` `donated`. Web: `makeCard` da 🎁 "Topshirdim" tugmasi + 3 til i18n. Offsite backup va uptime monitor — user Desktop'ida Windows Scheduled Task sifatida (R2 OAuth ishlamadi). Topildi: `soqit.service` da ExecReload yo'q (`reload` ishlamaydi → `restart`). | 6/6 task; 2 prod deploy (savob_server.py, SAVOB_sayt.html); 2 Scheduled Task; North Star o'lchanadigan bo'ldi; memory `project_desktop_ops.md` |

---

## 🧠 DECISION LOG

| Sana | Qaror | Sabab |
|------|-------|-------|
| 2026-04-27 | HMAC bearer tokens (audit #4 fix) | Auth bypass — server `user_id` ga ishonardi; tokensiz scaling xavfli |
| 2026-04-28 | Production keystore (PKCS12, 2048 RSA, valid to 2051) | Play Store talabi; har APK signed bo'lishi shart; bir marta yaratilgan keystore'ni qayta yaratib bo'lmaydi |
| 2026-04-29 | versionName 1.0.0 (production debyut) | 0.x ichki test edi; rasmiy Play Store launch — semantic version reset |
| 2026-04-29 | SSL pinning 7 pin (LE + ISRG + DigiCert) | Single pin LE rotates har 90 kun → ilova buziladi; ko'p pin yondashuv shu bilan oldini oladi |
| 2026-04-29 | Lazy password migration (kelajakda) | Force-reset UX yomon; lazy approach 60 kun ichida 90% migrate qiladi |
| 2026-04-30 | Auth ekranlarini OLX uslubida (#0F2818 dark green) qayta dizayn + Google tugma UI tayyor | OLX/Yandex Go pattern bozorga moslashish; Google Sign-In keyingi sprint, lekin UI hozirdan tayyor (placeholder + "TEZ ORADA") |
| 2026-04-30 | Registration 5 → 3 maydon (viloyat + shahar + parol2 olib tashlandi) | Modern UX (parol2 ortiqcha, shahar e'lon yaratganda tanlanadi) |
| 2026-05-01 | Target SDK 34 → 35, AGP 8.1.4 saqlandi (Variant A) | Sep 2025 Play Store talabi; AGP upgrade alohida sprint, soft warning OK |
| 2026-05-01 | Android Developer Verification (ADI token, March 2026 rollout) qabul qilindi | Initial pushback (harness suspected phishing); web search bilan tasdiqlandi rasmiy Google flow; raw token format + trailing newline (NOT key=value) |
| 2026-05-01 | Google Play test bypass (phone+code+password hardcoded) | Reviewer'lar Hindistondan +998 SMS ololmaydilar; test creds source code'da |
| 2026-05-01 | UGC (report+block) — server-side filtering + admin tab + 3 platforma UI | Google Play UGC siyosati majburiyati; e'lon va profil aktivlikni darhol kesish |
| 2026-05-02 | `/delete-account` web sahifa (Data Safety MAJBURIY) | Email/Telegram bot infrastruktura yo'q → DB jadval + journal log; admin SQL bilan ko'radi |
| 2026-05-04 | Investor pages — pure static via nginx (Flask bypass) | Tezroq, server yuki kam, mavjud Flask app'ga ta'sir yo'q; clean URL `try_files`, `expires` (add_header'siz) parent CSP/HSTS inherit |
| 2026-05-04 | `sites-enabled/soqit` ni `sites-available` ga sync qildim, lekin symlink'ga aylantirmadim | Birinchi reload 404 berdi sabab: ikki fayl drift; sync xavfsiz, lekin symlink qilish keyingi sessiya'da alohida tasdiq bilan |
| 2026-05-07 | iOS uchun **native Swift + SwiftUI** tanlandi (NOT React Native, NOT Capacitor) | App Store rad etish xavfi past; SwiftUI iOS 16+ da kuchli; native tezroq; Capacitor "web view-only" sifatida ko'p hollarda rad etiladi; React Native qo'shimcha qatlam (yangi stack o'rganish, debug murakkabligi) — faqat 1 ilova uchun ortiqcha |
| 2026-05-07 | iOS — **alohida loyiha papkasi** (`soqit-ios/`), Android source bilan birlashtirilmadi | Android Java + iOS Swift turli stack; bir papkada saqlash chalkashlik keltiradi; backend (`https://soqit.uz/api/*`) baribir bir xil — kontrakt orqali sinxron qoladi |
| 2026-05-07 | iOS bundle ID = Android'niki: `uz.soqit.app` | Cross-platform shared brand; Apple va Google ekosistemada bir xil paket nomi (App Store + Play Store turli ID'lar talab qilmaydi); bir foydalanuvchi ikki platforma orasida ko'chsa, kontekst yagona |
| 2026-05-07 | iOS minimum **iOS 16.0** | iOS 16 da SwiftUI'ning eng yaxshi API'lari (`NavigationStack`, `.refreshable`, `PhotosPicker`, `.scrollDismissesKeyboard`); 95%+ qurilmalarni qoplaydi; 14/15'ni qo'llab-quvvatlash UX'ga 30%+ kod cost qo'shardi |

---

## 📝 META — BU FAYL HAQIDA

Bu fayl **Claude Code tomonidan har sessiyada o'qilib, yangilanib turadi.**

### Auto-update qoidalari (Claude uchun ko'rsatma)

1. **Sessiya boshida** (foydalanuvchi "claude" deb yozsa yoki yangi suhbat boshlasa):
   - Bu faylni o'qi (avtomatik bajariladi)
   - "Update count" va "Last auto-update" ni ko'r
   - Quyidagi formatda salom yoz:
     ```
     👋 Salom! Soqit.uz loyihasiga xush kelibsiz!

     📊 LOYIHA HOLATI:
     - Versiya: v1.0.0 (versionCode 9)
     - Oxirgi yangilanish: <oxirgi auto-update sanasi>
     - Active focus: <ACTIVE FOCUS bo'limidan>

     ✅ Bugun tayyor:
     - <TUGATILDI bo'limidan oxirgi 3 ta>

     🔄 Davom etayotgan:
     - <JARAYONDA bo'limidan>

     🐛 Diqqat kerak:
     - <MA'LUM MUAMMOLAR'dan HIGH severity 1-2 ta>

     Nima qilamiz?
     ```

2. **Sessiya davomida** — mental note ol:
   - Tugatilgan ish → TUGATILDI ga
   - Yangi muammo → MA'LUM MUAMMOLAR ga
   - Muhim qaror → DECISION LOG ga
   - Yangi fakt (arxitektura, ma'lumot) → tegishli bo'limga

3. **Sessiya oxirida** (foydalanuvchi "rahmat", "tugatdik", "exit", yoki uzoq vaqt javob bermasa):
   - "Update count" ni +1 oshir
   - "Last auto-update" ni hozirgi vaqtga yangila
   - "ACTIVE FOCUS" ni keyingi sessiya uchun moslab yoz
   - "SESSIYA TARIXI" jadvaliga yangi qator qo'sh
   - Tegishli bo'limlarni yangila (TUGATILDI, JARAYONDA, MUAMMOLAR, DECISION LOG)
   - Foydalanuvchiga ko'rsat:
     ```
     📝 CLAUDE.md yangilandi:

     Yangi qo'shilgan:
     + <yangi item>

     O'zgartirildi:
     ~ <update qilingan item>

     Yopilgan:
     - <yopilgan item>

     Keyingi sessiyada hammasi bilib turadi.
     ```

### Maxsus auto-update triggerlari

| Trigger | Yangilanadigan qism |
|---------|---------------------|
| "Build qilindi" | Versiya raqamlari + TUGATILDI |
| "Bug tuzatildi" | MUAMMOLAR'dan o'chirish + TUGATILDI |
| "Deploy qilindi" | TUGATILDI + STATUS |
| "Yangi feature" | TUGATILDI yoki JARAYONDA |
| "Yangi muammo" | MUAMMOLAR'ga qo'shish |
| "Muhim qaror" | DECISION LOG ga qo'shish |

### Auto-update qoidalari (limitlar)

- **Asosiy strukturani O'ZGARTIRMA** — faqat mazmun yangilanadi
- **Sensitive ma'lumot YOZMA** — parol, API key, token
- **Katta o'zgarish** (qoidalar, struktura) — foydalanuvchi tasdiqi kerak
- **Kichik o'zgarish** (status update, log entry) — avtomatik
- **Timestamp comment** har yangilashga: `<!-- Auto-updated: <date+time> by Claude Code -->`
- **Git commit** — bu papka git repo emas, shuning uchun commit qilinmaydi (reference: `Is a git repository: false`)
- **1000+ qator** bo'lsa — `CLAUDE.md.archive-YYYY-MM-DD` ga ko'chir va yangi yaratilgan
- **Eski versiyalarni o'chirma** — kerak bo'lsa qaytarib qo'yish uchun

### Bog'liq fayllar

- `~/.claude/CLAUDE.md` — Global user preferences (har loyihada amal qiladi)
- `.claude/commands/status.md` — `/status` slash command
- `.claude/commands/deploy.md` — `/deploy` slash command
- `.claude/commands/backup.md` — `/backup` slash command
- `README_AUTO_UPDATE.md` — bu tizim qanday ishlaydi (foydalanuvchi uchun)
- `~/.claude/projects/.../memory/` — auto-memory (faktlar, foydalanuvchi profili)

### Ko'lam

Bu CLAUDE.md **6 oy keyin yangi developer kelganida** loyihaning HAR JIHATI ni 30 daqiqada tushunishi uchun mo'ljallangan. Agar nimadir tushunarsiz bo'lsa — bu xato; tuzating.
