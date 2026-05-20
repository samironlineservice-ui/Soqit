# 🤖 CLAUDE.md AUTO-UPDATE SYSTEM — How It Works

> Bu hujjat — Soqit.uz loyihasidagi **"tirik" CLAUDE.md tizimi** qanday ishlashini tushuntiradi.
> Foydalanuvchi va Claude Code o'rtasidagi kelishuv (convention-based system).

---

## 🎯 Maqsad

CLAUDE.md — har sessiyada Claude Code'ning loyihaga oid xotirasi. Lekin xotira **statik emas** — har sessiyada qaytadan o'qiladi va sessiya tugashida yangilanadi. Shu sababli "tirik" hujjat.

**Foyda:**
- Yangi developer (yoki keyingi sessiya) loyihaning to'liq holatini 30 daqiqada tushunadi
- Hech qanday "men sizdan o'tgan safar nimani so'raganman?" momentlari bo'lmaydi
- Memory'dan tashqari joriy holat (in-progress, recently completed) ham saqlanadi

---

## 📁 Fayllar tizimi

```
C:\Users\User\
├── .claude\
│   └── CLAUDE.md                   ← GLOBAL — har loyihada amal qiladi
└── Desktop\soqit-mobile\
    ├── CLAUDE.md                   ← LOYIHA — Soqit.uz uchun maxsus
    ├── README_AUTO_UPDATE.md       ← BU FAYL — tizim hujjati
    └── .claude\
        └── commands\               ← Custom slash commands
            ├── status.md           ← /status — joriy holat
            ├── deploy.md           ← /deploy — production deploy
            └── backup.md           ← /backup — to'liq zaxira
```

### Global vs Local farq

| Soha | Global (`~/.claude/CLAUDE.md`) | Loyiha (`<root>/CLAUDE.md`) |
|------|--------------------------------|------------------------------|
| User profile | ✓ | --- |
| Til preference | ✓ | --- |
| Workflow umumiy | ✓ | --- |
| Loyiha tarixi | --- | ✓ |
| Code structure | --- | ✓ |
| Active focus | --- | ✓ |
| Coding standards | --- | ✓ (project-specific) |
| Commands cheat sheet | --- | ✓ |
| Session log | --- | ✓ |

---

## 🔄 Yangilash davri (lifecycle)

### 1. Sessiya BOSHIDA

Foydalanuvchi `claude` ishga tushirsa yoki yangi suhbat boshlasa:

```
Claude Code → o'qiydi:
  ├── ~/.claude/CLAUDE.md           (global preferences)
  ├── ./CLAUDE.md                   (project state)
  └── ./.claude/commands/*.md       (slash commands ro'yxati)
```

Keyin Claude Code quyidagi formatda **salom yozadi** (CLAUDE.md ichidagi META qoidalari bo'yicha):

```
👋 Salom! Soqit.uz loyihasiga xush kelibsiz!

📊 LOYIHA HOLATI:
- Versiya: v1.0.0 (versionCode 9)
- Oxirgi yangilanish: 2026-04-29 21:55
- Active focus: Faza-B B2 (SSL pinning) tugadi, real-device test kutilmoqda

✅ Bugun tayyor:
- HMAC bearer-token auth
- SSL pinning (7 SPKI pin)
- Production AAB+APK delivery

🔄 Davom etayotgan:
- Real-device test SSL pinning verification

🐛 Diqqat kerak:
- Parol hashing SHA-256 → argon2id (Faza-B B3)

Nima qilamiz?
```

### 2. Sessiya DAVOMIDA

Claude Code mental notes oladi:
- ✅ Tugatilgan vazifalar
- 🐛 Yangi topilgan muammolar
- 🧠 Muhim arxitektura qarorlari
- 📌 Yangi faktlar

Bu xotira hozirgi suhbatga tegishli — agar fayl yangilanmaganda yo'qoladi.

### 3. Sessiya OXIRIDA

Foydalanuvchi quyidagi so'zlardan birini yozsa:
- "rahmat", "tugatdik", "exit"
- "hammasi yaxshi", "yetadi"

Yoki uzoq vaqt javob bermasa (5+ daqiqa silence) — Claude Code:

1. Mental note'larni CLAUDE.md ga ko'chiradi
2. Update count +1 qiladi
3. Last auto-update timestamp yangilaydi
4. SESSIYA TARIXI jadvaliga yozuv qo'shadi
5. Tegishli bo'limlarni yangilaydi (TUGATILDI, MUAMMOLAR, DECISION LOG)
6. Yakunda foydalanuvchiga ko'rsatadi:

```
📝 CLAUDE.md yangilandi:

Yangi qo'shilgan:
+ Faza-B B2 SSL pinning to'liq qo'llandi
+ DECISION LOG ga "lazy password migration" qo'shildi

O'zgartirildi:
~ Active focus → "Real-device SSL test"
~ Update count: 1 → 2

Yopilgan:
- (yo'q)

Keyingi sessiyada hammasi bilib turadi.
```

---

## 🎬 Maxsus Triggerlar

Foydalanuvchi o'rtacha sessiyada quyidagi so'zlarni yozsa, Claude darhol mental note oladi:

| Foydalanuvchi gapi | CLAUDE.md harakati |
|-------------------|---------------------|
| "Build qilindi" | TUGATILDI ga + versionCode/Name yangilanadi |
| "Bug tuzatildi" | MUAMMOLAR'dan o'chir + TUGATILDI ga |
| "Deploy qilindi" | TUGATILDI ga + versiya status |
| "Yangi feature" | TUGATILDI yoki JARAYONDA |
| "Yangi muammo" | MUAMMOLAR ga qo'shiladi |
| "Muhim qaror" | DECISION LOG ga (sana, qaror, sabab) |

Sessiya oxirida hammasi bir vaqtda fayl yangilashga olib keladi.

---

## ⚙️ Slash Commands

### `/status`

Loyihaning joriy holatini real-time tekshirish — server, DB, API, CDN, SSL, build.

**Kogda kerak:** har sessiya boshida tezkor "hammasi joyidami?" sanity check.

### `/deploy`

Production'ga xavfsiz deploy. Backup → diff/preview → tasdiq → apply → health check.

**Qachon kerak:** server kodi yoki HTML o'zgarganda. Android Play upload manualligicha qoladi.

### `/backup`

To'liq backup yaratish — DB + uploads + config + keystore. Hash bilan, lokal nusxa.

**Qachon kerak:** katta o'zgarishdan oldin, har oy bir marta, server migratsiyasidan oldin.

---

## 🚦 Etika va xavfsizlik

### NEVER

1. **Plain text parol** CLAUDE.md ga yozma — faqat "qayerda saqlanadi" ko'rsat
2. **API key yoki token** sensitive ma'lumotlar — `~/.claude/projects/.../memory/` da ham yozma
3. **Foydalanuvchi tasdiqsiz** struktura o'zgartirmaydi (faqat content update)

### ALWAYS

1. **Timestamp comment** har yangilashda: `<!-- Auto-updated: 2026-04-29 21:55 by Claude Code -->`
2. **History saqla** — eski qatorlarni o'chirma; arxiv kerak bo'lsa `CLAUDE.md.archive-<sana>` ga ko'chir
3. **Public-only data** — faqat publik ma'lumotlar (ToS, dovon manzillar, foydalanuvchi soni umumiy)
4. **Versiya nazorati** — bu papka git emas, lekin VPS'da `/root/*.bak.<ts>` orqali backup qilinadi

### Kattalik chegarasi

- **CLAUDE.md > 1000 qator** bo'lsa → `CLAUDE.md.archive-YYYY-MM-DD` ga ko'chir + yangi yaratin
- **Eski versiyalar** — har 6 oyda ko'chiriladi, hech qachon o'chirilmaydi

---

## 🧪 Test va tasdiqlash

### Test 1 — sessiya boshi salomlashish

1. Yangi terminal oching
2. `claude` deb yozing (Claude Code Desktop'dan)
3. **Kutiladigan natija:** loyiha holati avtomatik chiqishi
4. Agar "Salom! Soqit.uz..." formatida chiqsa → ✅ ishlayapti

### Test 2 — slash command

1. Suhbatda `/status` deb yozing
2. **Kutiladigan natija:** server + DB + API holati table

### Test 3 — sessiya tugash

1. "rahmat" deb yozing
2. **Kutiladigan natija:**
   - Claude CLAUDE.md ga yangi yozuv qo'shadi
   - Update count +1 ko'rinadi
   - "Yangi qo'shilgan / O'zgartirildi / Yopilgan" formatida ko'rsatadi

### Test 4 — keyingi sessiyada

1. Yangi suhbat boshlang
2. **Kutiladigan natija:** salom xabarda keyingi update'lar ko'rinadi

---

## 🐛 Muammolar

### "Claude CLAUDE.md ni o'qimaganga o'xshaydi"

Sabablar:
- Fayl noto'g'ri joyda (`./CLAUDE.md` shart, kichik harf bilan)
- Claude Code Desktop loyiha papkasi to'g'ri o'rnatilmagan
- `~/.claude/settings.json` da muammo bor

Yechim: `claude --debug` orqali tekshiring.

### "Update count yangilanmadi"

Sabablar:
- Sessiya "rahmat/tugatdik" so'zlarisiz tugadi
- Claude task'ni tugatdi deb hisoblamadi

Yechim: aniq "rahmat, sessiyani tugat va CLAUDE.md ni yangila" deb ayting.

### "Sensitive ma'lumot fayllarda paydo bo'ldi"

Yechim: darhol `git history` (agar repo bo'lsa) tekshiring va fayl o'chiring. Memory'dan ham olib tashlang. Agar prod token oshkor bo'lgan bo'lsa — rotate qiling.

---

## 🔮 Kelajak yo'nalishlar

- **Hook integration:** sessiya start/stop'da CLAUDE.md ni avtomatik o'qish/yozish (settings.json hooks bo'yicha)
- **Shared team CLAUDE.md:** team sharoitida shared file via git
- **Versioning:** `CLAUDE.md` ning git history'sini yuritish (agar repo qilinsa)
- **Auto-archive:** 1000+ qator bo'lganda avtomatik arxivlash

---

**Hujjat versiyasi:** 1.0
**Yaratilgan:** 2026-04-29
**Oxirgi yangilanish:** 2026-04-29
**Maintainer:** Claude Code (foydalanuvchi tomondan tasdiqlangan struktura)
