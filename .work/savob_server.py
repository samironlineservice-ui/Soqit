"""
Soqit Backend — savob_server.py
pip install flask flask-cors
python savob_server.py
"""
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import sqlite3, os, json, hashlib, hmac, datetime, secrets, random, time, logging
import base64, uuid, io, re
from PIL import Image
import sms_service

# Logging — INFO to stdout (captured by systemd journal). Never include secrets.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
)
log = logging.getLogger('soqit.app')

app = Flask(__name__)
# CORS — only own domains. Mobile app sends no Origin so it's unaffected.
_ALLOWED_ORIGINS = [
    'https://soqit.uz',
    'https://www.soqit.uz',
    'https://img.soqit.uz',
]
CORS(app, resources={r"/api/*": {
    "origins": _ALLOWED_ORIGINS,
    "allow_headers": ["Content-Type", "Authorization"],
    "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    "supports_credentials": False,
}})

BASE = os.path.dirname(os.path.abspath(__file__))
DB   = os.path.join(BASE, 'savob.db')
MAIN = os.path.join(BASE, 'SAVOB_sayt.html')
ADMN = os.path.join(BASE, 'SAVOB_admin.html')
# Secrets — loaded from /opt/soqit/.env via systemd EnvironmentFile.
# If empty, admin login is disabled (safe default).
ADM_PW = os.environ.get('ADMIN_PW', '')
AUTH_SECRET = os.environ.get('SOQIT_AUTH_SECRET', '')

# ════════════════════════════════════════════════════════════
# GOOGLE PLAY REVIEW TEST BYPASS
# Bu telefon raqami va kod faqat Google Play reviewer'lar
# ilovani test qilishi uchun. SMS yuborilmaydi, kod qattiq belgilangan.
# Real foydalanuvchilar buni ishlatmaydi.
# ════════════════════════════════════════════════════════════
GOOGLE_TEST_PHONE    = '998900000001'   # norm_phone format (no +)
GOOGLE_TEST_CODE     = '123456'
GOOGLE_TEST_NAME     = 'Test Reviewer'
GOOGLE_TEST_PASSWORD = 'Test1234!'      # /api/login bypass uchun

# ── IMAGE STORAGE (file-based, served via https://img.soqit.uz) ──
UPLOAD_DIR      = os.path.join(BASE, 'uploads')
ITEMS_DIR       = os.path.join(UPLOAD_DIR, 'items')
IMG_BASE_URL    = 'https://img.soqit.uz'
MAX_IMAGE_SIZE  = 1200   # max width/height (px)
JPEG_QUALITY    = 82
os.makedirs(ITEMS_DIR, exist_ok=True)

def is_image_url(s):
    return isinstance(s, str) and (s.startswith('http://') or s.startswith('https://'))

# ── INPUT VALIDATION HELPERS ──────────────────────────────
ALLOWED_CATEGORIES = {
    'Mebel','Kiyim','Texnika','Kitob','Bolalar','Uy jihozi',
    "O'simlik",'Sport','Oshxona','Asbob',"San'at",'Boshqa',
}
MAX_IMAGES_PER_ITEM = 6
MAX_TITLE          = 200
MAX_DESCRIPTION    = 5000
MAX_NAME           = 80
MAX_BIO            = 1000
MAX_JOB_TITLE      = 100
MAX_CITY           = 80
MAX_DISTRICT       = 120
MAX_MSG_TEXT       = 2000

def clip_str(v, n):
    if v is None: return ''
    if not isinstance(v, str): v = str(v)
    return v.strip()[:n]

def safe_int(v, lo=None, hi=None):
    try: x = int(v)
    except (TypeError, ValueError): return None
    if lo is not None and x < lo: return None
    if hi is not None and x > hi: return None
    return x

def save_image_from_base64(b64_string):
    """Decode base64 → JPEG faylga saqla → URL qaytar. Xato bo'lsa None."""
    try:
        if not isinstance(b64_string, str) or not b64_string:
            return None
        if ',' in b64_string and b64_string.lstrip().startswith('data:'):
            b64_string = b64_string.split(',', 1)[1]
        img_bytes = base64.b64decode(b64_string)
        img = Image.open(io.BytesIO(img_bytes))
        if img.mode in ('RGBA', 'LA', 'P'):
            bg = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            bg.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
            img = bg
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        if max(img.size) > MAX_IMAGE_SIZE:
            img.thumbnail((MAX_IMAGE_SIZE, MAX_IMAGE_SIZE), Image.LANCZOS)
        uid = uuid.uuid4().hex
        filename = uid + '.jpg'
        filepath = os.path.join(ITEMS_DIR, filename)
        img.save(filepath, 'JPEG', quality=JPEG_QUALITY, optimize=True, progressive=True)
        # Also write .webp variant — nginx will auto-serve it to browsers that accept it
        try:
            img.save(os.path.join(ITEMS_DIR, uid + '.webp'),
                     'WEBP', quality=JPEG_QUALITY, method=6)
        except Exception as e:
            log.warning('webp save failed: %s', e)
        try:
            os.chmod(filepath, 0o644)
            os.chmod(os.path.join(ITEMS_DIR, uid + '.webp'), 0o644)
        except OSError as e:
            log.warning('chmod failed on %s: %s', filepath, e)
        return IMG_BASE_URL + '/items/' + filename
    except Exception:
        log.exception('image save error')
        return None

def normalize_image_input(item):
    """Frontend dan kelgan rasm: URL bo'lsa qoldir, base64 bo'lsa saqla va URL qaytar."""
    if not item:
        return None
    if is_image_url(item):
        return item
    return save_image_from_base64(item)

def delete_image_file(url):
    """Faqat bizning img.soqit.uz domenidagi rasmni (.jpg + .webp) xavfsiz o'chir."""
    try:
        if not is_image_url(url) or not url.startswith(IMG_BASE_URL + '/items/'):
            return False
        fname = url.rsplit('/', 1)[-1]
        if not re.match(r'^[a-f0-9]{32}\.jpg$', fname):
            return False
        for ext in ('.jpg', '.webp'):
            fp = os.path.join(ITEMS_DIR, fname[:-4] + ext)
            if os.path.exists(fp):
                os.unlink(fp)
        return True
    except Exception:
        log.exception('image unlink error')
    return False

def parse_db_images(raw):
    """DB'dagi images TEXT'ni list ga aylantir."""
    try:
        v = json.loads(raw or '[]')
        return v if isinstance(v, list) else []
    except (ValueError, TypeError):
        return []

def cleanup_orphan_images(old_list, new_list):
    """Eski URL'lar yangida bo'lmasa, fayllarni o'chir."""
    new_set = set(x for x in new_list if is_image_url(x))
    for u in old_list:
        if is_image_url(u) and u not in new_set:
            delete_image_file(u)

def get_db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

# ── AUTH TOKENS (HMAC-signed, stateless) ──────────────────
TOKEN_TTL = 60 * 86400  # 60 days

def make_token(user_id, ttl=TOKEN_TTL):
    """Return base64url-encoded `<uid>.<exp>.<hmac>` token."""
    if not AUTH_SECRET:
        return ''
    exp = int(time.time()) + int(ttl)
    payload = f"{int(user_id)}.{exp}"
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    raw = f"{payload}.{sig}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip('=')

def verify_token(token):
    """Return user_id (int) if token valid, None otherwise."""
    if not token or not AUTH_SECRET:
        return None
    try:
        pad = '=' * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad).decode()
        uid_s, exp_s, sig = raw.split('.')
        if int(exp_s) < int(time.time()):
            return None
        expected = hmac.new(AUTH_SECRET.encode(), f"{uid_s}.{exp_s}".encode(),
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        return int(uid_s)
    except Exception:
        return None

def authed_uid():
    """Extract authenticated user_id from request, or None.
    Looks at Authorization: Bearer <token>, then JSON body `_token`, then query `?_token=`."""
    auth = request.headers.get('Authorization', '') or ''
    token = ''
    if auth.startswith('Bearer '):
        token = auth[7:].strip()
    if not token:
        body = request.get_json(silent=True) or {}
        token = body.get('_token') or body.get('token') or ''
    if not token:
        token = request.args.get('_token', '')
    return verify_token(token)

def require_auth():
    """Helper: return (uid, None) on success or (None, jsonify_response) on failure.
    Bloklangan foydalanuvchilarning mavjud tokenlari ham rad etiladi (admin block immediate effect)."""
    uid = authed_uid()
    if not uid:
        return None, (jsonify({'ok': False, 'error': 'auth_required'}), 401)
    con = get_db()
    bl = con.execute("SELECT blocked FROM users WHERE id=?", (uid,)).fetchone()
    con.close()
    if not bl:
        return None, (jsonify({'ok': False, 'error': 'user_not_found'}), 401)
    if bl[0]:
        return None, (jsonify({'ok': False, 'error': 'Hisob bloklangan'}), 403)
    return uid, None

try:
    import bcrypt
    _BCRYPT_OK = True
except ImportError:
    _BCRYPT_OK = False

def _legacy_sha256(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def hash_pw(pw):
    """Bcrypt-hash a new password (cost=12)."""
    if not _BCRYPT_OK:
        return _legacy_sha256(pw)
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()

def verify_pw(pw, stored):
    """Verify a plaintext password against stored hash. Accepts bcrypt OR legacy sha256.
    Returns True if match. If True AND stored was legacy, caller may want to upgrade in-place."""
    if not stored:
        return False
    if stored.startswith('$2a$') or stored.startswith('$2b$') or stored.startswith('$2y$'):
        if not _BCRYPT_OK: return False
        try:
            return bcrypt.checkpw(pw.encode(), stored.encode())
        except Exception:
            return False
    # legacy sha256 — constant-time compare
    return hmac.compare_digest(stored, _legacy_sha256(pw))

def is_legacy_hash(stored):
    return bool(stored) and not (stored.startswith('$2a$') or stored.startswith('$2b$') or stored.startswith('$2y$'))

def r2d(row):
    return dict(row) if row else None

def rows(rs):
    return [dict(r) for r in rs]

def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

def norm_phone(s):
    """Telefon raqamni '998XXXXXXXXX' formatga keltiradi (faqat raqamlar)."""
    digits = ''.join(c for c in (s or '') if c.isdigit())
    if digits.startswith('998'):
        digits = digits[3:]
    return ('998' + digits) if digits else ''

def notification_create(user_id, type_, title, body=None, item_id=None, from_user_id=None, con=None):
    """Bildirishnoma yaratish. Mavjud con bilan yoki yangisi ochib."""
    if not user_id: return
    own_con = con is None
    if own_con:
        con = get_db()
    con.execute("""INSERT INTO notifications
                   (user_id, type, title, body, item_id, from_user_id, created)
                   VALUES (?,?,?,?,?,?,?)""",
                (user_id, type_, title, body, item_id, from_user_id, time.time()))
    if own_con:
        con.commit()
        con.close()

def init_db():
    con = get_db()
    # WAL: yozuvchi o'quvchini bloklamaydi — concurrency yaxshilanadi
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, phone TEXT UNIQUE NOT NULL,
            city TEXT, password TEXT NOT NULL,
            age INTEGER, gender TEXT, job TEXT, bio TEXT,
            rating REAL DEFAULT 5.0, blocked INTEGER DEFAULT 0,
            created TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, description TEXT, category TEXT,
            city TEXT, district TEXT, user_id INTEGER, user_name TEXT,
            images TEXT DEFAULT '[]', views INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            created TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id INTEGER NOT NULL, to_id INTEGER NOT NULL,
            from_name TEXT, to_name TEXT,
            item_id INTEGER, text TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id INTEGER, from_name TEXT,
            to_id INTEGER, item_id INTEGER,
            message TEXT, status TEXT DEFAULT 'new',
            created TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE TABLE IF NOT EXISTS otp_codes (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            phone        TEXT NOT NULL,
            code         TEXT NOT NULL,
            verify_token TEXT,
            created      REAL NOT NULL,
            expires      REAL NOT NULL,
            attempts     INTEGER DEFAULT 0,
            verified     INTEGER DEFAULT 0,
            used         INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_otp_phone ON otp_codes(phone, created DESC);
        CREATE INDEX IF NOT EXISTS idx_otp_token ON otp_codes(verify_token);
        CREATE TABLE IF NOT EXISTS notifications (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            type         TEXT NOT NULL,
            title        TEXT NOT NULL,
            body         TEXT,
            item_id      INTEGER,
            from_user_id INTEGER,
            read         INTEGER DEFAULT 0,
            created      REAL NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, created DESC);
        CREATE INDEX IF NOT EXISTS idx_notif_unread ON notifications(user_id, read);
        -- Performance indexes for items + messages
        CREATE INDEX IF NOT EXISTS idx_items_user_id   ON items(user_id);
        CREATE INDEX IF NOT EXISTS idx_items_category  ON items(category);
        CREATE INDEX IF NOT EXISTS idx_items_status    ON items(status, id DESC);
        CREATE INDEX IF NOT EXISTS idx_msg_pair        ON messages(from_id, to_id);
        CREATE INDEX IF NOT EXISTS idx_msg_to_unread   ON messages(to_id, is_read);
        CREATE INDEX IF NOT EXISTS idx_req_to          ON requests(to_id, id DESC);
        -- UGC: reports + blocks (Google Play talabi)
        CREATE TABLE IF NOT EXISTS reports (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id  INTEGER NOT NULL,
            target_type  TEXT NOT NULL,           -- 'listing' yoki 'user'
            target_id    INTEGER NOT NULL,
            reason       TEXT NOT NULL,           -- 'spam','fraud','inappropriate','fake','other'
            description  TEXT,
            created_at   REAL NOT NULL,
            status       TEXT DEFAULT 'pending'   -- 'pending','reviewed','resolved'
        );
        CREATE INDEX IF NOT EXISTS idx_reports_status  ON reports(status, id DESC);
        CREATE INDEX IF NOT EXISTS idx_reports_target  ON reports(target_type, target_id);
        CREATE INDEX IF NOT EXISTS idx_reports_reporter ON reports(reporter_id);
        CREATE TABLE IF NOT EXISTS blocks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            blocker_id  INTEGER NOT NULL,
            blocked_id  INTEGER NOT NULL,
            created_at  REAL NOT NULL,
            UNIQUE(blocker_id, blocked_id)
        );
        CREATE INDEX IF NOT EXISTS idx_blocks_blocker ON blocks(blocker_id);
        CREATE INDEX IF NOT EXISTS idx_blocks_blocked ON blocks(blocked_id);
        -- Play Store Data Safety: web orqali akkaunt o'chirish so'rovlari
        CREATE TABLE IF NOT EXISTS deletion_requests (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            phone       TEXT NOT NULL,
            reason      TEXT,
            language    TEXT,
            ip          TEXT,
            user_agent  TEXT,
            created_at  REAL NOT NULL,
            status      TEXT DEFAULT 'pending'
        );
        CREATE INDEX IF NOT EXISTS idx_deletion_status ON deletion_requests(status, id DESC);
    """)
    # Migrate: add new columns if missing.
    # SAFETY: column name + type must come from this fixed whitelist — never from user input.
    cols = [r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()]
    _ALLOWED_COLS = {'age': 'INTEGER', 'gender': 'TEXT', 'job': 'TEXT', 'bio': 'TEXT'}
    _ALLOWED_TYPES = {'INTEGER', 'TEXT', 'REAL'}
    for col, typ in _ALLOWED_COLS.items():
        if col in cols:
            continue
        if not col.isidentifier() or typ not in _ALLOWED_TYPES:
            continue  # defence-in-depth
        con.execute(f"ALTER TABLE users ADD COLUMN {col} {typ}")
    con.commit()
    # Default settings
    defaults = {
        'hero_tag': "O'zbekistondagi birinchi bepul almashish platformasi",
        'hero_h1a': "Kerak bo'lsa oling, keraksiz bo'lsa bering",
        'hero_h1b': "savobga ega bo'ling!",
        'hero_sub': "Uyingizda yig'ilib qolgan narsalarni ehtiyoji bor insonga bering. Bepul. Oson. Hayrli.",
        'mis_badge': 'MISSIYAMIZ',
        'mis_h': "Bir narsa berish orqali dunyoni o'zgartirish",
        'mis_p1': "Soqit — O'zbekistonda keraksiz narsalarni bepul boshqalarga berish orqali chiqindilarni kamaytiradigan platforma.",
        'mis_p2': "Har bir berilgan narsa — bir oilaga yordam, bir qalbning savobga erishishi.",
        'how_title': 'Qanday ishlaydi?',
        's1_title': "Ro'yxatdan o'ting", 's1_desc': 'Telefon raqamingiz bilan tezda',
        's2_title': "E'lon joylashtiring", 's2_desc': 'Rasm va tavsif bilan 2 daqiqada',
        's3_title': 'Topshiring', 's3_desc': "Muhtoj odam so'rov yuboradi",
        'cta_h': "Bugun birinchi qadamni qo'ying",
        'cta_p': "Ro'yxatdan o'ting va birinchi narsangizni bering.",
        'footer_about': "Berganingiz sizniki!\nO'zbekiston, 2026",
        'contact_email': 'info@soqit.uz',
        'contact_tg': '@soqit_uz',
        'site_name': 'Soqit',
        'site_slogan': 'Berganingiz sizniki!',
    }
    for k, v in defaults.items():
        con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    con.commit()
    con.close()
    print("\033[92m✅ Database tayyor:\033[0m", DB)

init_db()

@app.after_request
def common_headers(r):
    # CORS for /api/* is handled by Flask-CORS above. Echo back origin only if allowed.
    origin = request.headers.get('Origin', '')
    if origin in _ALLOWED_ORIGINS:
        r.headers["Access-Control-Allow-Origin"] = origin
        r.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
        r.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        r.headers["Vary"] = "Origin"
    r.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return r

@app.route('/') 
def index(): return send_file(MAIN)

@app.route('/admin')
def admin_page():
    return send_file(ADMN) if os.path.exists(ADMN) else ('Admin fayl topilmadi', 404)

# ── Legal pages — Play Store talabi: public Privacy + ToS URL ──
@app.route('/privacy')
def privacy_page():
    p = os.path.join(BASE, 'privacy.html')
    return send_file(p) if os.path.exists(p) else ('not found', 404)

@app.route('/terms')
def terms_page():
    p = os.path.join(BASE, 'terms.html')
    return send_file(p) if os.path.exists(p) else ('not found', 404)

@app.route('/delete-account')
def delete_account_page():
    """Play Store Data Safety talabi — foydalanuvchi web orqali akkaunt o'chirish yo'rig'ini ko'radi."""
    p = os.path.join(BASE, 'delete-account.html')
    return send_file(p) if os.path.exists(p) else ('not found', 404)

@app.route('/api/account/delete-request', methods=['POST'])
def account_delete_request():
    """Web forma orqali akkaunt o'chirish so'rovi. Admin 24 soat ichida ko'rib chiqadi."""
    d = request.json or {}
    phone_raw = (d.get('phone') or '').strip()
    reason = clip_str(d.get('reason'), 1000)
    lang = clip_str(d.get('language'), 4) or 'uz'
    phone_998 = norm_phone(phone_raw)
    if len(phone_998) < 12:
        return jsonify({'ok': False, 'error': "Raqam noto'g'ri"}), 400
    # Soft rate limit: bir soat ichida bir xil raqamdan ko'p so'rov yo'q
    now_ts = time.time()
    con = get_db()
    last = con.execute(
        "SELECT created_at FROM deletion_requests WHERE phone=? ORDER BY id DESC LIMIT 1",
        (phone_998,)).fetchone()
    if last and (now_ts - last[0]) < 3600:
        con.close()
        return jsonify({'ok': False, 'error': 'Yaqinda so\'rov yuborilgan. 1 soat keyin qayta urinib ko\'ring.'}), 429
    ip = request.headers.get('CF-Connecting-IP') or request.headers.get('X-Forwarded-For', '').split(',')[0].strip() or request.remote_addr or ''
    ua = clip_str(request.headers.get('User-Agent', ''), 300)
    con.execute(
        "INSERT INTO deletion_requests(phone, reason, language, ip, user_agent, created_at) "
        "VALUES(?,?,?,?,?,?)",
        (phone_998, reason, lang, ip, ua, now_ts))
    con.commit(); con.close()
    log.warning('ACCOUNT DELETE REQUEST — phone=%s lang=%s ip=%s reason=%r',
                phone_998, lang, ip, reason[:80] if reason else '')
    return jsonify({'ok': True})

# ── SEO: robots.txt + sitemap.xml ─────────────────────────
@app.route('/robots.txt')
def robots_txt():
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Disallow: /investors\n"
        "Disallow: /investors/\n"
        "\n"
        "User-agent: GPTBot\n"
        "Disallow: /\n"
        "\n"
        "User-agent: ChatGPT-User\n"
        "Disallow: /\n"
        "\n"
        "User-agent: CCBot\n"
        "Disallow: /\n"
        "\n"
        "Sitemap: https://soqit.uz/sitemap.xml\n"
    )
    from flask import Response
    return Response(body, mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap_xml():
    today = datetime.date.today().isoformat()
    urls = [
        ('https://soqit.uz/',               '1.0', 'daily'),
        ('https://soqit.uz/privacy',        '0.3', 'monthly'),
        ('https://soqit.uz/terms',          '0.3', 'monthly'),
        ('https://soqit.uz/delete-account', '0.3', 'monthly'),
    ]
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, prio, freq in urls:
        parts.append(f'  <url><loc>{loc}</loc><lastmod>{today}</lastmod>'
                     f'<changefreq>{freq}</changefreq><priority>{prio}</priority></url>')
    parts.append('</urlset>')
    from flask import Response
    return Response('\n'.join(parts), mimetype='application/xml')

# ── SETTINGS ──────────────────────────────────────────────
@app.route('/api/settings', methods=['GET'])
def get_settings():
    con = get_db()
    rows_data = con.execute("SELECT key,value FROM settings").fetchall()
    con.close()
    return jsonify({'ok': True, 'settings': {r['key']:r['value'] for r in rows_data}})

@app.route('/api/settings', methods=['POST'])
def save_settings():
    if not check_pw():
        return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    data = request.json or {}
    con = get_db()
    for k, v in data.items():
        con.execute("INSERT OR REPLACE INTO settings(key,value,updated) VALUES(?,?,?)", (k, str(v), now()))
    con.commit(); con.close()
    return jsonify({'ok': True})

# ── OTP (real SMS) ────────────────────────────────────────
@app.route('/api/send-otp', methods=['POST'])
def send_otp_real():
    d = request.json or {}
    phone = norm_phone(d.get('phone',''))
    if len(phone) < 12:
        return jsonify({'ok': False, 'error': "Raqam noto'g'ri"}), 400

    # Google Play test bypass — SMS yubormaymiz, verify-otp da kod qattiq tekshiriladi
    if phone == GOOGLE_TEST_PHONE:
        log.info('Google Play test bypass — SMS skipped for %s', phone)
        return jsonify({'ok': True, 'expires_in': 180})

    now_ts = time.time()
    con = get_db()
    last = con.execute(
        "SELECT created FROM otp_codes WHERE phone=? ORDER BY id DESC LIMIT 1",
        (phone,)).fetchone()
    if last and (now_ts - last['created']) < 60:
        wait = int(60 - (now_ts - last['created']))
        con.close()
        return jsonify({'ok': False, 'error': f'Iltimos, {wait} sek kuting'}), 429

    code = str(secrets.randbelow(900000) + 100000)
    cur = con.execute(
        "INSERT INTO otp_codes(phone,code,created,expires) VALUES(?,?,?,?)",
        (phone, code, now_ts, now_ts + 180))
    con.commit()
    new_id = cur.lastrowid
    con.close()

    msg = f"Soqit.uz saytiga ro'yxatdan o'tish uchun tasdiqlash kodi: {code}"
    ok = sms_service.send_sms(phone, msg)
    if not ok:
        con = get_db()
        con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (new_id,))
        con.commit(); con.close()
        return jsonify({'ok': False, 'error': 'SMS yuborilmadi. Qayta urining'}), 500

    return jsonify({'ok': True, 'expires_in': 180})

@app.route('/api/verify-otp', methods=['POST'])
def verify_otp_real():
    d = request.json or {}
    phone = norm_phone(d.get('phone',''))
    code = clip_str(d.get('code'), 6)
    if not phone or not code or not code.isdigit():
        return jsonify({'ok': False, 'error': "Telefon yoki kod yo'q"}), 400

    # Google Play test bypass — qattiq belgilangan kod, DB OTP qatorisiz
    # /api/register va /api/login uchun haqiqiy verify_token yaratamiz
    # (otp_codes da verified=1 qator bilan, register endpoint topa olishi uchun)
    if phone == GOOGLE_TEST_PHONE and hmac.compare_digest(GOOGLE_TEST_CODE, code):
        now_ts = time.time()
        token = secrets.token_urlsafe(32)
        con = get_db()
        try:
            con.execute(
                "INSERT INTO otp_codes(phone,code,created,expires,verified,verify_token) "
                "VALUES(?,?,?,?,1,?)",
                (phone, GOOGLE_TEST_CODE, now_ts, now_ts + 600, token))
            con.commit()
        finally:
            con.close()
        log.info('Google Play test bypass — verify-otp accepted')
        return jsonify({'ok': True, 'verify_token': token})

    now_ts = time.time()
    con = get_db()
    try:
        # IMMEDIATE lock: serializes concurrent verify-otp requests for the same record.
        con.execute("BEGIN IMMEDIATE")
        rec = con.execute(
            "SELECT * FROM otp_codes WHERE phone=? AND verified=0 AND used=0 ORDER BY id DESC LIMIT 1",
            (phone,)).fetchone()
        if not rec:
            con.commit(); con.close()
            return jsonify({'ok': False, 'error': 'Kod topilmadi. Qayta yuboring'}), 400

        if now_ts > rec['expires']:
            con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (rec['id'],))
            con.commit(); con.close()
            return jsonify({'ok': False, 'error': 'Kod muddati tugadi'}), 400

        if rec['attempts'] >= 5:
            con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (rec['id'],))
            con.commit(); con.close()
            return jsonify({'ok': False, 'error': "Juda ko'p urinish. Qayta yuboring"}), 429

        con.execute("UPDATE otp_codes SET attempts=attempts+1 WHERE id=?", (rec['id'],))

        if not hmac.compare_digest(rec['code'] or '', code):
            con.commit(); con.close()
            return jsonify({'ok': False, 'error': "Kod noto'g'ri"}), 400

        token = secrets.token_urlsafe(32)
        con.execute("UPDATE otp_codes SET verified=1, verify_token=? WHERE id=?",
                    (token, rec['id']))
        con.commit()
    except Exception:
        con.rollback()
        log.exception('verify_otp failed')
        con.close()
        return jsonify({'ok': False, 'error': 'server_error'}), 500
    con.close()
    return jsonify({'ok': True, 'verify_token': token})

# ── AUTH ──────────────────────────────────────────────────
@app.route('/api/register', methods=['POST'])
def register():
    d = request.json or {}
    nm = d.get('name','').strip()
    ph_raw = d.get('phone','').strip()
    ct = (d.get('city','') or '').strip()  # ixtiyoriy
    pw = d.get('password','')
    token = (d.get('verify_token','') or '').strip()
    if not nm or not ph_raw or not pw:
        return jsonify({'ok': False, 'error': "Maydonlarni to'ldiring"}), 400
    if len(nm) < 2 or len(nm) > 60:
        return jsonify({'ok': False, 'error': "Ism 2-60 belgi bo'lishi kerak"}), 400
    if len(pw) < 6 or len(pw) > 128:
        return jsonify({'ok': False, 'error': "Parol 6-128 belgi bo'lishi kerak"}), 400
    if not token:
        return jsonify({'ok': False, 'error': 'Telefon tasdiqlanmagan'}), 400

    phone_998 = norm_phone(ph_raw)
    if len(phone_998) < 12:
        return jsonify({'ok': False, 'error': "Raqam noto'g'ri"}), 400

    now_ts = time.time()
    con = get_db()
    otp = con.execute(
        "SELECT id FROM otp_codes WHERE verify_token=? AND phone=? AND verified=1 AND used=0 AND created > ?",
        (token, phone_998, now_ts - 600)).fetchone()
    if not otp:
        con.close()
        return jsonify({'ok': False, 'error': 'Tasdiqlash xato yoki muddati tugagan'}), 400

    # Mavjud konvensiya: users.phone — 998 prefikssiz saqlanadi
    user_phone = phone_998[3:]
    try:
        con.execute("INSERT INTO users(name,phone,city,password,created) VALUES(?,?,?,?,?)",
                    (nm, user_phone, ct, hash_pw(pw), now()))
        con.commit()
    except sqlite3.IntegrityError:
        # Google Play test bypass — duplicate test phone holatida mavjud user'ni qaytaramiz
        if phone_998 == GOOGLE_TEST_PHONE:
            existing = r2d(con.execute("SELECT * FROM users WHERE phone=?", (user_phone,)).fetchone())
            if existing and not existing.get('blocked'):
                con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (otp['id'],))
                con.commit(); con.close()
                existing.pop('password', None)
                log.info('Google Play test bypass — register returned existing uid=%s', existing['id'])
                return jsonify({'ok': True, 'user': existing, 'token': make_token(existing['id'])})
        con.close()
        return jsonify({'ok': False, 'error': "Bu telefon allaqachon ro'yxatdan o'tgan"}), 400
    except Exception as e:
        con.close()
        return jsonify({'ok': False, 'error': str(e)}), 500

    con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (otp['id'],))
    con.commit()
    u = r2d(con.execute("SELECT * FROM users WHERE phone=?", (user_phone,)).fetchone())
    con.close()
    if u:
        u.pop('password', None)
    tok = make_token(u['id']) if u else ''
    return jsonify({'ok': True, 'user': u, 'token': tok})

@app.route('/api/login', methods=['POST'])
def login():
    d = request.json or {}
    ph, pw = d.get('phone','').strip(), d.get('password','')

    # Google Play test bypass — qattiq belgilangan parol; user yo'q bo'lsa avto-yaratiladi
    phone_998 = norm_phone(ph)
    if phone_998 == GOOGLE_TEST_PHONE and pw == GOOGLE_TEST_PASSWORD:
        test_phone_local = GOOGLE_TEST_PHONE[3:]  # '900000001'
        con = get_db()
        u = r2d(con.execute("SELECT * FROM users WHERE phone=?", (test_phone_local,)).fetchone())
        if not u:
            con.execute(
                "INSERT INTO users(name, phone, city, password, created) VALUES(?,?,?,?,?)",
                (GOOGLE_TEST_NAME, test_phone_local, '', hash_pw(GOOGLE_TEST_PASSWORD), now()))
            con.commit()
            u = r2d(con.execute("SELECT * FROM users WHERE phone=?", (test_phone_local,)).fetchone())
            log.info('Google Play test bypass — auto-created test user uid=%s', u['id'])
        elif not verify_pw(GOOGLE_TEST_PASSWORD, u.get('password','')):
            # Mavjud test user'ning parolini sync qilish
            con.execute("UPDATE users SET password=? WHERE id=?",
                        (hash_pw(GOOGLE_TEST_PASSWORD), u['id']))
            con.commit()
            u = r2d(con.execute("SELECT * FROM users WHERE id=?", (u['id'],)).fetchone())
            log.info('Google Play test bypass — synced password for uid=%s', u['id'])
        if u.get('blocked'):
            con.close()
            return jsonify({'ok': False, 'error': 'Hisob bloklangan'}), 403
        con.close()
        u.pop('password', None)
        log.info('Google Play test bypass — login accepted uid=%s', u['id'])
        return jsonify({'ok': True, 'user': u, 'token': make_token(u['id'])})

    con = get_db()
    u = r2d(con.execute("SELECT * FROM users WHERE phone=?", (ph,)).fetchone())
    if not u or not verify_pw(pw, u.get('password','')):
        con.close()
        return jsonify({'ok': False, 'error': "Telefon yoki parol noto'g'ri"}), 401
    if u.get('blocked'):
        con.close()
        return jsonify({'ok': False, 'error': 'Hisob bloklangan'}), 403
    # Opportunistic upgrade legacy SHA256 → bcrypt on successful login
    if is_legacy_hash(u.get('password','')):
        try:
            con.execute("UPDATE users SET password=? WHERE id=?", (hash_pw(pw), u['id']))
            con.commit()
        except Exception:
            pass
    con.close()
    u.pop('password', None)
    return jsonify({'ok': True, 'user': u, 'token': make_token(u['id'])})

@app.route('/api/password/reset', methods=['POST'])
def password_reset():
    """Parol qaytarish — verify_token (mavjud OTP infrastrukturasi) bilan."""
    d = request.json or {}
    ph_raw = (d.get('phone','') or '').strip()
    pw = d.get('password','')
    token = (d.get('verify_token','') or '').strip()
    if not ph_raw or not pw:
        return jsonify({'ok': False, 'error': "Maydonlarni to'ldiring"}), 400
    if len(pw) < 6 or len(pw) > 128:
        return jsonify({'ok': False, 'error': "Parol 6-128 belgi bo'lishi kerak"}), 400
    if not token:
        return jsonify({'ok': False, 'error': 'Telefon tasdiqlanmagan'}), 400

    phone_998 = norm_phone(ph_raw)
    if len(phone_998) < 12:
        return jsonify({'ok': False, 'error': "Raqam noto'g'ri"}), 400
    user_phone = phone_998[3:]  # users.phone — 998 prefikssiz

    now_ts = time.time()
    con = get_db()
    otp = con.execute(
        "SELECT id FROM otp_codes WHERE verify_token=? AND phone=? AND verified=1 AND used=0 AND created > ?",
        (token, phone_998, now_ts - 600)).fetchone()
    if not otp:
        con.close()
        return jsonify({'ok': False, 'error': 'Tasdiqlash xato yoki muddati tugagan'}), 400

    u = r2d(con.execute("SELECT * FROM users WHERE phone=?", (user_phone,)).fetchone())
    if not u:
        con.close()
        return jsonify({'ok': False, 'error': "Bu telefon bilan ro'yxatdan o'tilmagan"}), 404
    if u.get('blocked'):
        con.close()
        return jsonify({'ok': False, 'error': 'Hisob bloklangan'}), 403

    try:
        con.execute("UPDATE users SET password=? WHERE id=?", (hash_pw(pw), u['id']))
        con.execute("UPDATE otp_codes SET used=1 WHERE id=?", (otp['id'],))
        con.commit()
    except Exception as e:
        con.close()
        return jsonify({'ok': False, 'error': str(e)}), 500
    con.close()

    u.pop('password', None)
    return jsonify({'ok': True, 'user': u, 'token': make_token(u['id'])})

@app.route('/api/user/<int:uid>')
def get_user(uid):
    con = get_db()
    u = r2d(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    con.close()
    if not u: return jsonify({'ok': False}), 404
    # Admin tomonidan bloklangan profil yashirin
    if u.get('blocked'):
        return jsonify({'ok': False, 'error': "Foydalanuvchi mavjud emas"}), 404
    u.pop('password', None)
    return jsonify({'ok': True, 'user': u})

@app.route('/api/account/delete', methods=['POST', 'DELETE'])
def delete_account():
    """Play Store talabi (Data deletion): foydalanuvchi o'z hisobini va barcha ma'lumotini o'chirishi mumkin."""
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    try:
        con.execute("BEGIN IMMEDIATE")
        # Collect image URLs to remove from disk
        item_imgs = []
        for row in con.execute("SELECT images FROM items WHERE user_id=?", (auth_uid,)).fetchall():
            item_imgs.extend(parse_db_images(row[0]))
        # Cascade delete: items, messages, requests, notifications, otp, then user
        con.execute("DELETE FROM items WHERE user_id=?", (auth_uid,))
        con.execute("DELETE FROM messages WHERE from_id=? OR to_id=?", (auth_uid, auth_uid))
        con.execute("DELETE FROM requests WHERE from_id=? OR to_id=?", (auth_uid, auth_uid))
        con.execute("DELETE FROM notifications WHERE user_id=? OR from_user_id=?", (auth_uid, auth_uid))
        # UGC: blocks (ikki tomon) + user yaratgan/user haqidagi reports — adm_del_user bilan parity
        con.execute("DELETE FROM blocks WHERE blocker_id=? OR blocked_id=?", (auth_uid, auth_uid))
        con.execute("DELETE FROM reports WHERE reporter_id=? OR (target_type='user' AND target_id=?)", (auth_uid, auth_uid))
        # Get user's phone to also clean OTP codes
        u = con.execute("SELECT phone FROM users WHERE id=?", (auth_uid,)).fetchone()
        if u and u['phone']:
            con.execute("DELETE FROM otp_codes WHERE phone=? OR phone=?",
                        (u['phone'], '998' + u['phone']))
        con.execute("DELETE FROM users WHERE id=?", (auth_uid,))
        con.commit()
    except Exception:
        con.rollback()
        log.exception('account delete failed')
        con.close()
        return jsonify({'ok': False, 'error': 'server_error'}), 500
    con.close()
    # Now scrub image files (best-effort, outside transaction)
    for url in item_imgs:
        delete_image_file(url)
    log.info('account %s deleted (cascade: %d images)', auth_uid, len(item_imgs))
    return jsonify({'ok': True})

# ── UGC: REPORT + BLOCK (Google Play talabi) ─────────────
_REPORT_REASONS = {'spam', 'fraud', 'inappropriate', 'fake', 'other'}
_TARGET_TYPES   = {'listing', 'user'}

@app.route('/api/report', methods=['POST'])
def create_report():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    target_type = (d.get('target_type') or '').strip().lower()
    target_id   = safe_int(d.get('target_id'), lo=1)
    reason      = (d.get('reason') or '').strip().lower()
    desc        = clip_str(d.get('description'), 500)
    if target_type not in _TARGET_TYPES:
        return jsonify({'ok': False, 'error': "Noto'g'ri target_type"}), 400
    if not target_id:
        return jsonify({'ok': False, 'error': "target_id yo'q"}), 400
    if reason not in _REPORT_REASONS:
        return jsonify({'ok': False, 'error': "Noto'g'ri sabab"}), 400
    # O'z e'lonini/o'zini shikoyat qila olmaydi
    con = get_db()
    if target_type == 'user' and int(target_id) == int(auth_uid):
        con.close()
        return jsonify({'ok': False, 'error': "O'zingizni shikoyat qila olmaysiz"}), 400
    if target_type == 'listing':
        owner = con.execute("SELECT user_id FROM items WHERE id=?", (target_id,)).fetchone()
        if not owner:
            con.close()
            return jsonify({'ok': False, 'error': "E'lon topilmadi"}), 404
        if int(owner[0]) == int(auth_uid):
            con.close()
            return jsonify({'ok': False, 'error': "O'z e'loningizni shikoyat qila olmaysiz"}), 400
    con.execute(
        "INSERT INTO reports(reporter_id, target_type, target_id, reason, description, created_at) "
        "VALUES(?,?,?,?,?,?)",
        (auth_uid, target_type, target_id, reason, desc, time.time()))
    con.commit(); con.close()
    log.info('Report: uid=%s -> %s/%s reason=%s', auth_uid, target_type, target_id, reason)
    return jsonify({'ok': True})

@app.route('/api/block', methods=['POST'])
def create_block():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    target_uid = safe_int(d.get('user_id'), lo=1)
    if not target_uid:
        return jsonify({'ok': False, 'error': "user_id yo'q"}), 400
    if int(target_uid) == int(auth_uid):
        return jsonify({'ok': False, 'error': "O'zingizni bloklay olmaysiz"}), 400
    con = get_db()
    exists = con.execute("SELECT id FROM users WHERE id=?", (target_uid,)).fetchone()
    if not exists:
        con.close()
        return jsonify({'ok': False, 'error': "Foydalanuvchi topilmadi"}), 404
    try:
        con.execute("INSERT INTO blocks(blocker_id, blocked_id, created_at) VALUES(?,?,?)",
                    (auth_uid, target_uid, time.time()))
        con.commit()
    except sqlite3.IntegrityError:
        pass  # allaqachon bloklangan — idempotent
    con.close()
    log.info('Block: %s -> %s', auth_uid, target_uid)
    return jsonify({'ok': True})

@app.route('/api/unblock', methods=['POST'])
def remove_block():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    target_uid = safe_int(d.get('user_id'), lo=1)
    if not target_uid:
        return jsonify({'ok': False, 'error': "user_id yo'q"}), 400
    con = get_db()
    con.execute("DELETE FROM blocks WHERE blocker_id=? AND blocked_id=?", (auth_uid, target_uid))
    con.commit(); con.close()
    log.info('Unblock: %s -> %s', auth_uid, target_uid)
    return jsonify({'ok': True})

@app.route('/api/blocked-users')
def list_blocked():
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    blocked = rows(con.execute(
        "SELECT u.id, u.name, u.phone, u.city, b.created_at "
        "FROM blocks b JOIN users u ON b.blocked_id = u.id "
        "WHERE b.blocker_id=? ORDER BY b.id DESC",
        (auth_uid,)).fetchall())
    con.close()
    return jsonify({'ok': True, 'blocked': blocked})

def _blocked_ids_for(auth_uid):
    """Helper: joriy user bloklab qo'ygan + uni bloklab qo'ygan user'lar (ikki tomondan filter)."""
    if not auth_uid:
        return []
    con = get_db()
    rs = con.execute(
        "SELECT blocked_id FROM blocks WHERE blocker_id=? "
        "UNION SELECT blocker_id FROM blocks WHERE blocked_id=?",
        (auth_uid, auth_uid)).fetchall()
    con.close()
    return [r[0] for r in rs]

@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    uid = auth_uid
    con = get_db()
    u = con.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        con.close(); return jsonify({'ok': False, 'error': 'Topilmadi'}), 404
    age = safe_int(d.get('age'), lo=1, hi=120) if d.get('age') not in (None, '', 0) else None
    gender = clip_str(d.get('gender'), 20)
    if gender and gender not in ('male','female','other'): gender = ''
    job = clip_str(d.get('job'), MAX_JOB_TITLE)
    bio = clip_str(d.get('bio'), MAX_BIO)
    con.execute("UPDATE users SET age=?, gender=?, job=?, bio=? WHERE id=?",
        (age, gender, job, bio, uid))
    con.commit()
    updated = r2d(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    con.close()
    updated.pop('password', None)
    return jsonify({'ok': True, 'user': updated})

# ── ITEMS ─────────────────────────────────────────────────
@app.route('/api/items', methods=['GET'])
def get_items():
    cat = request.args.get('cat','')
    q   = request.args.get('q','')
    lim = min(int(request.args.get('limit', 50)), 200)
    # UGC filter: agar auth bo'lsa, bloklangan/bloklayotgan user'lar e'lonini yashir
    auth_uid = authed_uid()
    blocked_ids = _blocked_ids_for(auth_uid) if auth_uid else []
    sql = "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.status='active' AND COALESCE(u.blocked,0)=0"
    params = []
    if cat: sql += " AND i.category=?"; params.append(cat)
    if q:   sql += " AND (i.title LIKE ? OR i.description LIKE ?)"; params += ['%'+q+'%','%'+q+'%']
    if blocked_ids:
        placeholders = ','.join('?' * len(blocked_ids))
        sql += f" AND i.user_id NOT IN ({placeholders})"
        params.extend(blocked_ids)
    sql += " ORDER BY i.id DESC LIMIT ?"
    params.append(lim)
    con = get_db()
    items_data = rows(con.execute(sql, params).fetchall())
    con.close()
    for item in items_data:
        try: item['images'] = json.loads(item.get('images') or '[]')
        except: item['images'] = []
    return jsonify({'ok': True, 'items': items_data})

@app.route('/api/items/<int:iid>', methods=['GET'])
def get_item(iid):
    uid = request.args.get('uid', 0, type=int)
    con = get_db()
    sql = "SELECT i.*, u.phone as user_phone, COALESCE(u.blocked,0) AS owner_blocked FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.id=?"
    item = r2d(con.execute(sql, (iid,)).fetchone())
    if not item:
        con.close()
        return jsonify({'ok': False}), 404
    # View count — faqat egasidan boshqa kishi ko'rganda +1 (refresh inflatsiyasini kamaytiradi)
    viewer = authed_uid()
    if viewer != item.get('user_id'):
        con.execute("UPDATE items SET views=views+1 WHERE id=?", (iid,))
        con.commit()
        item['views'] = (item.get('views') or 0) + 1
    con.close()
    # Admin tomonidan bloklangan user'ning e'loni ko'rinmasin
    if item.get('owner_blocked'):
        return jsonify({'ok': False, 'error': "E'lon mavjud emas"}), 404
    item.pop('owner_blocked', None)
    # UGC filter: agar auth user bu user'ni bloklab qo'ygan bo'lsa — 403
    auth_uid = authed_uid()
    if auth_uid and item.get('user_id') and item['user_id'] in _blocked_ids_for(auth_uid):
        return jsonify({'ok': False, 'error': "Bu foydalanuvchi bloklangan"}), 403
    try: item['images'] = json.loads(item.get('images') or '[]')
    except: item['images'] = []
    if not uid: item.pop('user_phone', None)
    return jsonify({'ok': True, 'item': item})

@app.route('/api/items', methods=['POST'])
def post_item():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    title = clip_str(d.get('title'), MAX_TITLE)
    if len(title) < 3:
        return jsonify({'ok': False, 'error': 'Sarlavha kamida 3 belgi'}), 400
    desc = clip_str(d.get('description'), MAX_DESCRIPTION)
    cat  = clip_str(d.get('category'), 50)
    if cat and cat not in ALLOWED_CATEGORIES:
        return jsonify({'ok': False, 'error': "Notog'ri kategoriya"}), 400
    city = clip_str(d.get('city'), MAX_CITY)
    district = clip_str(d.get('district'), MAX_DISTRICT)
    raw_imgs = d.get('images') or []
    if not isinstance(raw_imgs, list):
        return jsonify({'ok': False, 'error': 'images list bo\'lishi kerak'}), 400
    raw_imgs = raw_imgs[:MAX_IMAGES_PER_ITEM]
    norm = [normalize_image_input(x) for x in raw_imgs]
    norm = [x for x in norm if x]
    images = json.dumps(norm)
    con = get_db()
    u = con.execute("SELECT name FROM users WHERE id=?", (auth_uid,)).fetchone()
    user_name = u['name'] if u else ''
    cur = con.execute(
        "INSERT INTO items(title,description,category,city,district,user_id,user_name,images,created) VALUES(?,?,?,?,?,?,?,?,?)",
        (title, desc, cat, city, district, auth_uid, user_name, images, now()))
    con.commit()
    item = r2d(con.execute("SELECT * FROM items WHERE id=?", (cur.lastrowid,)).fetchone())
    con.close()
    item['images'] = parse_db_images(item.get('images'))
    return jsonify({'ok': True, 'item': item})

@app.route('/api/items/<int:iid>', methods=['PUT'])
def update_item(iid):
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    title = clip_str(d.get('title'), MAX_TITLE)
    if len(title) < 3:
        return jsonify({'ok': False, 'error': 'Sarlavha kamida 3 belgi'}), 400
    desc = clip_str(d.get('description'), MAX_DESCRIPTION)
    cat  = clip_str(d.get('category'), 50)
    if cat and cat not in ALLOWED_CATEGORIES:
        return jsonify({'ok': False, 'error': "Notog'ri kategoriya"}), 400
    city = clip_str(d.get('city'), MAX_CITY)
    district = clip_str(d.get('district'), MAX_DISTRICT)
    raw_imgs = d.get('images') or []
    if not isinstance(raw_imgs, list):
        return jsonify({'ok': False, 'error': "images list bo'lishi kerak"}), 400
    raw_imgs = raw_imgs[:MAX_IMAGES_PER_ITEM]

    con = get_db()
    cur = con.execute("SELECT user_id, images FROM items WHERE id=?", (iid,)).fetchone()
    if not cur or cur[0] != auth_uid:
        con.close(); return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    old_imgs = parse_db_images(cur[1])
    norm = [normalize_image_input(x) for x in raw_imgs]
    norm = [x for x in norm if x]
    cleanup_orphan_images(old_imgs, norm)
    images = json.dumps(norm)
    con.execute("UPDATE items SET title=?,description=?,category=?,city=?,district=?,images=? WHERE id=?",
        (title, desc, cat, city, district, images, iid))
    con.commit()
    item = r2d(con.execute("SELECT * FROM items WHERE id=?", (iid,)).fetchone())
    con.close()
    item['images'] = parse_db_images(item.get('images'))
    return jsonify({'ok': True, 'item': item})

@app.route('/api/items/user/<int:uid>')
def user_items(uid):
    limit  = min(safe_int(request.args.get('limit'), lo=1, hi=200) or 50, 200)
    offset = safe_int(request.args.get('offset'), lo=0) or 0
    con = get_db()
    # Admin tomonidan bloklangan user — empty
    bl = con.execute("SELECT blocked FROM users WHERE id=?", (uid,)).fetchone()
    if bl and bl[0]:
        con.close()
        return jsonify({'ok': True, 'items': []})
    items_data = rows(con.execute(
        "SELECT * FROM items WHERE user_id=? ORDER BY id DESC LIMIT ? OFFSET ?",
        (uid, limit, offset)).fetchall())
    con.close()
    for item in items_data:
        item['images'] = parse_db_images(item.get('images'))
    return jsonify({'ok': True, 'items': items_data})

@app.route('/api/items/<int:iid>', methods=['DELETE'])
def delete_own_item(iid):
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    item = r2d(con.execute("SELECT * FROM items WHERE id=?", (iid,)).fetchone())
    if not item:
        con.close(); return jsonify({'ok':False,'error':'Topilmadi'}),404
    if int(item['user_id']) != int(auth_uid):
        con.close(); return jsonify({'ok':False,'error':'Ruxsat yo\'q'}),403
    for u in parse_db_images(item.get('images')):
        delete_image_file(u)
    con.execute("DELETE FROM items WHERE id=?", (iid,))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/items/<int:iid>/status', methods=['POST'])
def set_item_status(iid):
    """E'lon egasi o'z e'lonini 'done' (topshirildi) yoki 'active' deb belgilaydi.
    North Star metrikasi — haqiqatan topshirilgan e'lonlar shu yerda hisoblanadi."""
    auth_uid, err = require_auth()
    if err: return err
    new_status = ((request.json or {}).get('status') or '').strip().lower()
    if new_status not in ('active', 'done'):
        return jsonify({'ok': False, 'error': "Noto'g'ri status"}), 400
    con = get_db()
    row = con.execute("SELECT user_id FROM items WHERE id=?", (iid,)).fetchone()
    if not row:
        con.close()
        return jsonify({'ok': False, 'error': 'Topilmadi'}), 404
    if int(row[0]) != int(auth_uid):
        con.close()
        return jsonify({'ok': False, 'error': "Ruxsat yo'q"}), 403
    con.execute("UPDATE items SET status=? WHERE id=?", (new_status, iid))
    con.commit(); con.close()
    log.info('Item %s status -> %s by owner %s', iid, new_status, auth_uid)
    return jsonify({'ok': True, 'status': new_status})

# ── MESSAGES ──────────────────────────────────────────────
@app.route('/api/messages/send', methods=['POST'])
def send_msg():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    fi = auth_uid
    ti = safe_int(d.get('to_id'), lo=1)
    txt = clip_str(d.get('text'), MAX_MSG_TEXT)
    if not fi or not ti or not txt:
        return jsonify({'ok': False, 'error': 'invalid_input'}), 400
    # UGC: blok munosabati bo'lsa xabar yuborishni rad et (ikki tomonlama)
    if ti in _blocked_ids_for(fi):
        return jsonify({'ok': False, 'error': 'Bu foydalanuvchi bilan yozisha olmaysiz'}), 403
    con = get_db()
    try:
        con.execute("BEGIN IMMEDIATE")
        fu = r2d(con.execute("SELECT name FROM users WHERE id=?", (fi,)).fetchone())
        tu = r2d(con.execute("SELECT name FROM users WHERE id=?", (ti,)).fetchone())
        con.execute("INSERT INTO messages(from_id,to_id,from_name,to_name,text,created) VALUES(?,?,?,?,?,?)",
            (fi, ti, fu['name'] if fu else '', tu['name'] if tu else '', txt, now()))
        notification_create(
            user_id=ti, type_='message',
            title=(fu['name'] if fu else "Yangi xabar"),
            body=txt[:120],
            item_id=safe_int(d.get('item_id')),
            from_user_id=fi,
            con=con)
        con.commit()
    except Exception:
        con.rollback()
        log.exception('send_msg failed')
        con.close()
        return jsonify({'ok': False, 'error': 'server_error'}), 500
    con.close()
    return jsonify({'ok': True})

@app.route('/api/messages/conversation')
def conversation():
    auth_uid, err = require_auth()
    if err: return err
    u1 = auth_uid
    u2 = request.args.get('user2', type=int) or request.args.get('partner', type=int)
    if not u2: return jsonify({'ok': False, 'error': 'partner kerak'}), 400
    limit = min(safe_int(request.args.get('limit'), lo=1, hi=500) or 200, 500)
    con = get_db()
    # Last N messages (most recent), then reverse for chronological display
    msgs = rows(con.execute(
        "SELECT * FROM messages WHERE (from_id=? AND to_id=?) OR (from_id=? AND to_id=?) "
        "ORDER BY id DESC LIMIT ?",
        (u1, u2, u2, u1, limit)).fetchall())
    msgs = list(reversed(msgs))
    con.execute("UPDATE messages SET is_read=1 WHERE from_id=? AND to_id=?", (u2, u1))
    con.commit(); con.close()
    return jsonify({'ok': True, 'messages': msgs})

@app.route('/api/messages/chats/<int:uid>')
def chats(uid):
    auth_uid, err = require_auth()
    if err: return err
    if int(auth_uid) != int(uid):
        return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    blocked_ids = set(_blocked_ids_for(uid))
    con = get_db()
    # Single SQL: latest msg per partner + last 200 conversations
    msgs = rows(con.execute(
        "SELECT * FROM messages WHERE from_id=? OR to_id=? ORDER BY id DESC LIMIT 1000",
        (uid, uid)).fetchall())
    # Pre-compute unread counts in one query (was O(n^2) Python loop)
    unread_rows = con.execute(
        "SELECT from_id, COUNT(*) AS c FROM messages WHERE to_id=? AND is_read=0 GROUP BY from_id",
        (uid,)).fetchall()
    con.close()
    unread_by_partner = {row[0]: row[1] for row in unread_rows}
    seen = {}
    for m in msgs:
        pid = m['to_id'] if m['from_id']==uid else m['from_id']
        if pid in blocked_ids:
            continue  # UGC: bloklangan partner — chat ro'yxatdan yashiriladi
        pnm = m['to_name'] if m['from_id']==uid else m['from_name']
        if pid not in seen:
            seen[pid] = {
                'partner_id': pid,
                'partner_name': pnm,
                'last_msg': m['text'],
                'unread': unread_by_partner.get(pid, 0),
            }
    return jsonify({'ok': True, 'chats': list(seen.values())})

@app.route('/api/messages/unread/<int:uid>')
def unread(uid):
    auth_uid, err = require_auth()
    if err: return err
    if int(auth_uid) != int(uid):
        return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    con = get_db()
    cnt = con.execute("SELECT COUNT(*) FROM messages WHERE to_id=? AND is_read=0", (uid,)).fetchone()[0]
    con.close()
    return jsonify({'ok': True, 'count': cnt})

# ── REQUESTS ──────────────────────────────────────────────
@app.route('/api/requests', methods=['POST'])
def post_req():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    fi = auth_uid
    ti = safe_int(d.get('to_id'), lo=1)
    item_id = safe_int(d.get('item_id'))
    txt = clip_str(d.get('message'), MAX_MSG_TEXT)
    if not fi or not ti:
        return jsonify({'ok': False, 'error': 'invalid_input'}), 400
    # UGC: blok munosabati bo'lsa so'rov yuborishni rad et
    if ti in _blocked_ids_for(fi):
        return jsonify({'ok': False, 'error': "Bu foydalanuvchi bilan bog'lana olmaysiz"}), 403
    con = get_db()
    try:
        con.execute("BEGIN IMMEDIATE")
        fu = r2d(con.execute("SELECT name FROM users WHERE id=?", (fi,)).fetchone())
        con.execute("INSERT INTO requests(from_id,from_name,to_id,item_id,message,created) VALUES(?,?,?,?,?,?)",
            (fi, fu['name'] if fu else '', ti, item_id, txt, now()))
        notification_create(
            user_id=ti, type_='request',
            title="Yangi so'rov",
            body=f"{fu['name'] if fu else 'Foydalanuvchi'} sizning e'loningizga so'rov yubordi",
            item_id=item_id, from_user_id=fi, con=con)
        if txt:
            con.execute("INSERT INTO messages(from_id,to_id,from_name,text,created) VALUES(?,?,?,?,?)",
                (fi, ti, fu['name'] if fu else '', txt, now()))
        con.commit()
    except Exception:
        con.rollback()
        log.exception('post_req failed')
        con.close()
        return jsonify({'ok': False, 'error': 'server_error'}), 500
    con.close()
    return jsonify({'ok': True})

# ── ADMIN ─────────────────────────────────────────────────
def get_admin_pw_hash():
    """Return stored admin password hash (bcrypt or legacy). Falls back to env ADM_PW (treated as plaintext default)."""
    con = get_db()
    row = con.execute("SELECT value FROM settings WHERE key='admin_pw'").fetchone()
    con.close()
    if row:
        return row['value']
    # Fallback: env-supplied plaintext — hash it on the fly so verify_pw works
    return hash_pw(ADM_PW) if ADM_PW else ''

_ADMIN_TOKEN_PREFIX = 'A:'  # distinguishes admin from user tokens

def make_admin_token(ttl=12*3600):
    """Issue a 12-hour admin session token."""
    if not AUTH_SECRET:
        return ''
    exp = int(time.time()) + int(ttl)
    payload = f"{_ADMIN_TOKEN_PREFIX}{exp}"
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}.{sig}".encode()).decode().rstrip('=')

def verify_admin_token(token):
    if not token or not AUTH_SECRET:
        return False
    try:
        pad = '=' * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad).decode()
        payload, sig = raw.rsplit('.', 1)
        if not payload.startswith(_ADMIN_TOKEN_PREFIX):
            return False
        exp = int(payload[len(_ADMIN_TOKEN_PREFIX):])
        if exp < int(time.time()):
            return False
        expected = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(sig, expected)
    except Exception:
        return False

def _extract_admin_token():
    """Look in Authorization header, then ?_admin= query."""
    auth = request.headers.get('Authorization', '') or ''
    if auth.startswith('Bearer '):
        return auth[7:].strip()
    return request.args.get('_admin', '') or ''

def check_pw():
    """Authenticate admin by token first; fall back to password check (legacy)."""
    tok = _extract_admin_token()
    if tok and verify_admin_token(tok):
        return True
    # Legacy fallback: password (used only by /api/admin/login)
    provided = request.args.get('pw')
    if not provided and request.is_json:
        provided = (request.json or {}).get('pw')
    if not provided:
        return False
    stored = get_admin_pw_hash()
    if not stored:
        return False
    if verify_pw(provided, stored):
        # Opportunistic upgrade legacy → bcrypt
        if is_legacy_hash(stored):
            try:
                con = get_db()
                con.execute("INSERT OR REPLACE INTO settings(key,value,updated) VALUES('admin_pw',?,datetime('now','localtime'))",
                            (hash_pw(provided),))
                con.commit(); con.close()
            except Exception:
                pass
        return True
    return False

@app.route('/api/admin/login', methods=['POST'])
def adm_login():
    """Exchange admin password for a 12h token. Body: {pw: '...'}."""
    pw = (request.json or {}).get('pw', '')
    stored = get_admin_pw_hash()
    if not stored or not verify_pw(pw, stored):
        return jsonify({'ok': False, 'error': "Parol noto'g'ri"}), 401
    if is_legacy_hash(stored):
        try:
            con = get_db()
            con.execute("INSERT OR REPLACE INTO settings(key,value,updated) VALUES('admin_pw',?,datetime('now','localtime'))",
                        (hash_pw(pw),))
            con.commit(); con.close()
        except Exception:
            pass
    return jsonify({'ok': True, 'token': make_admin_token()})

@app.route('/api/stats')
def public_stats():
    con = get_db()
    s = {
        'items': con.execute("SELECT COUNT(*) FROM items WHERE status='active'").fetchone()[0],
        'users': con.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        'requests': con.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
        'donated': con.execute("SELECT COUNT(*) FROM items WHERE status='done'").fetchone()[0],
    }
    con.close()
    return jsonify({'ok': True, 'stats': s})

@app.route('/api/admin/stats')
def adm_stats():
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    s = {
        'items':   con.execute("SELECT COUNT(*) FROM items WHERE status='active'").fetchone()[0],
        'users':   con.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        'messages':con.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        'requests':con.execute("SELECT COUNT(*) FROM requests").fetchone()[0],
        'blocked': con.execute("SELECT COUNT(*) FROM users WHERE blocked=1").fetchone()[0],
        'donated': con.execute("SELECT COUNT(*) FROM items WHERE status='done'").fetchone()[0],
    }
    con.close()
    return jsonify({'ok': True, 'stats': s})

@app.route('/api/admin/items')
def adm_items():
    if not check_pw(): return jsonify({'ok':False}),403
    limit  = min(safe_int(request.args.get('limit'), lo=1, hi=500) or 200, 500)
    offset = safe_int(request.args.get('offset'), lo=0) or 0
    con = get_db()
    total = con.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    items_data = rows(con.execute(
        "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id "
        "ORDER BY i.id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall())
    con.close()
    for item in items_data:
        item['images'] = parse_db_images(item.get('images'))
    return jsonify({'ok': True, 'items': items_data, 'total': total, 'limit': limit, 'offset': offset})

@app.route('/api/admin/users')
def adm_users():
    if not check_pw(): return jsonify({'ok':False}),403
    limit  = min(safe_int(request.args.get('limit'), lo=1, hi=500) or 200, 500)
    offset = safe_int(request.args.get('offset'), lo=0) or 0
    con = get_db()
    total = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    users_data = rows(con.execute(
        "SELECT id,name,phone,city,rating,blocked,created FROM users ORDER BY id DESC LIMIT ? OFFSET ?",
        (limit, offset)).fetchall())
    con.close()
    return jsonify({'ok': True, 'users': users_data, 'total': total, 'limit': limit, 'offset': offset})

@app.route('/api/admin/messages')
def adm_messages():
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    msgs = rows(con.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 200").fetchall())
    con.close()
    return jsonify({'ok': True, 'messages': msgs})

@app.route('/api/admin/requests')
def adm_requests():
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    reqs = rows(con.execute("SELECT * FROM requests ORDER BY id DESC LIMIT 200").fetchall())
    con.close()
    return jsonify({'ok': True, 'requests': reqs})

@app.route('/api/admin/delete_item/<int:iid>', methods=['DELETE'])
def adm_del_item(iid):
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    row = con.execute("SELECT images FROM items WHERE id=?", (iid,)).fetchone()
    if row:
        for u in parse_db_images(row[0]):
            delete_image_file(u)
    con.execute("DELETE FROM items WHERE id=?", (iid,))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/block_user/<int:uid>', methods=['POST'])
def adm_block(uid):
    if not check_pw(): return jsonify({'ok':False}),403
    bl = (request.json or {}).get('blocked', 1)
    con = get_db()
    con.execute("UPDATE users SET blocked=? WHERE id=?", (bl, uid))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/reports')
def adm_reports():
    """Reports list — pending bo'limidan boshlab. Filter: status=pending|reviewed|resolved|all"""
    if not check_pw(): return jsonify({'ok':False}),403
    status_filter = (request.args.get('status') or 'pending').strip()
    limit  = min(safe_int(request.args.get('limit'), lo=1, hi=200) or 100, 200)
    offset = safe_int(request.args.get('offset'), lo=0) or 0
    con = get_db()
    if status_filter == 'all':
        sql = ("SELECT r.*, u.name AS reporter_name FROM reports r "
               "LEFT JOIN users u ON r.reporter_id = u.id "
               "ORDER BY r.id DESC LIMIT ? OFFSET ?")
        params = (limit, offset)
    else:
        sql = ("SELECT r.*, u.name AS reporter_name FROM reports r "
               "LEFT JOIN users u ON r.reporter_id = u.id "
               "WHERE r.status=? ORDER BY r.id DESC LIMIT ? OFFSET ?")
        params = (status_filter, limit, offset)
    reports_data = rows(con.execute(sql, params).fetchall())
    # Target ma'lumotlarini boyiting
    for r in reports_data:
        if r['target_type'] == 'listing':
            it = con.execute("SELECT id, title, user_id, user_name FROM items WHERE id=?", (r['target_id'],)).fetchone()
            r['target'] = dict(zip(['id','title','user_id','user_name'], it)) if it else None
        elif r['target_type'] == 'user':
            us = con.execute("SELECT id, name, phone FROM users WHERE id=?", (r['target_id'],)).fetchone()
            r['target'] = dict(zip(['id','name','phone'], us)) if us else None
    total = con.execute(
        "SELECT COUNT(*) FROM reports" + (" WHERE status=?" if status_filter != 'all' else ""),
        () if status_filter == 'all' else (status_filter,)).fetchone()[0]
    con.close()
    return jsonify({'ok': True, 'reports': reports_data, 'total': total, 'limit': limit, 'offset': offset})

@app.route('/api/admin/report/<int:rid>/status', methods=['POST'])
def adm_report_status(rid):
    if not check_pw(): return jsonify({'ok':False}),403
    new_status = ((request.json or {}).get('status') or '').strip()
    if new_status not in ('pending', 'reviewed', 'resolved'):
        return jsonify({'ok': False, 'error': "Noto'g'ri status"}), 400
    con = get_db()
    con.execute("UPDATE reports SET status=? WHERE id=?", (new_status, rid))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/delete_user/<int:uid>', methods=['DELETE'])
def adm_del_user(uid):
    """Foydalanuvchini va uning barcha ma'lumotlarini butunlay o'chirish.
    Cascade: items (+images), messages, requests, notifications, otp_codes."""
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    user = con.execute("SELECT id, phone FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        con.close()
        return jsonify({'ok': False, 'error': 'Foydalanuvchi topilmadi'}), 404
    user_phone_local = user['phone'] or ''
    # Avval rasmlarni file system'dan o'chirish
    items = con.execute("SELECT images FROM items WHERE user_id=?", (uid,)).fetchall()
    img_count = 0
    for it in items:
        for u in parse_db_images(it[0]):
            try:
                delete_image_file(u)
                img_count += 1
            except Exception:
                pass
    # Cascade DELETE
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("DELETE FROM items WHERE user_id=?", (uid,))
        con.execute("DELETE FROM messages WHERE from_id=? OR to_id=?", (uid, uid))
        con.execute("DELETE FROM requests WHERE from_id=? OR to_id=?", (uid, uid))
        con.execute("DELETE FROM notifications WHERE user_id=? OR from_user_id=?", (uid, uid))
        # UGC: blocks (ikki tomon) + user'ga oid reports + user yaratgan reports
        con.execute("DELETE FROM blocks WHERE blocker_id=? OR blocked_id=?", (uid, uid))
        con.execute("DELETE FROM reports WHERE reporter_id=? OR (target_type='user' AND target_id=?)", (uid, uid))
        if user_phone_local:
            phone_998 = user_phone_local if user_phone_local.startswith('998') else ('998' + user_phone_local)
            con.execute("DELETE FROM otp_codes WHERE phone=?", (phone_998,))
        con.execute("DELETE FROM users WHERE id=?", (uid,))
        con.commit()
    except Exception:
        con.rollback()
        log.exception('delete_user failed for uid=%s', uid)
        con.close()
        return jsonify({'ok': False, 'error': 'server_error'}), 500
    con.close()
    log.info('Admin deleted user uid=%s phone=%s images=%d', uid, user_phone_local, img_count)
    return jsonify({'ok': True, 'images_deleted': img_count})

@app.route('/api/admin/item_status/<int:iid>', methods=['POST'])
def adm_status(iid):
    if not check_pw(): return jsonify({'ok':False}),403
    st = (request.json or {}).get('status','active')
    con = get_db()
    con.execute("UPDATE items SET status=? WHERE id=?", (st, iid))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/change_password', methods=['POST'])
def adm_change_pw():
    if not check_pw():
        return jsonify({'ok':False,'error':'Tizimga kirmagansiz'}), 403
    data = request.json or {}
    old_pw = (data.get('old_password') or '').strip()
    new_pw = (data.get('new_password') or '').strip()
    # Re-verify old password from request body (defense-in-depth)
    stored = get_admin_pw_hash()
    if not stored or not verify_pw(old_pw, stored):
        return jsonify({'ok': False, 'error': 'Joriy parol xato'}), 403
    if len(new_pw) < 6:
        return jsonify({'ok':False,'error':'Parol kamida 6 belgi'}), 400
    con = get_db()
    con.execute("INSERT OR REPLACE INTO settings(key,value,updated) VALUES('admin_pw',?,datetime('now','localtime'))",
                (hash_pw(new_pw),))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/user/<int:uid>')
def adm_user_detail(uid):
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    u = r2d(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    if not u:
        con.close()
        return jsonify({'ok':False,'error':'Topilmadi'}),404
    # Remove password hash from response
    u.pop('password', None)
    # Get user's items (full fields including images for admin detail modal)
    items = rows(con.execute(
        "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id "
        "WHERE i.user_id=? ORDER BY i.id DESC", (uid,)).fetchall())
    for it in items:
        it['images'] = parse_db_images(it.get('images'))
    # Get user's message count
    msg_count = con.execute("SELECT COUNT(*) FROM messages WHERE from_id=? OR to_id=?", (uid,uid)).fetchone()[0]
    # Get user's request count
    req_count = con.execute("SELECT COUNT(*) FROM requests WHERE from_id=?", (uid,)).fetchone()[0]
    con.close()
    u['items'] = items
    u['msg_count'] = msg_count
    u['req_count'] = req_count
    return jsonify({'ok': True, 'user': u})


@app.route('/manifest.json')
def manifest():
    return send_file(os.path.join(BASE, 'manifest.json'), mimetype='application/manifest+json')

@app.route('/sw.js')
def sw():
    return send_file(os.path.join(BASE, 'sw.js'), mimetype='application/javascript')

# ── NOTIFICATIONS ─────────────────────────────────────────
@app.route('/api/notifications/list')
def notif_list():
    auth_uid, err = require_auth()
    if err: return err
    limit = min(request.args.get('limit', 50, type=int), 200)
    con = get_db()
    items = rows(con.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT ?",
        (auth_uid, limit)).fetchall())
    con.close()
    return jsonify({'ok': True, 'notifications': items})

@app.route('/api/notifications/read/<int:nid>', methods=['POST'])
def notif_read(nid):
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    con.execute("UPDATE notifications SET read=1 WHERE id=? AND user_id=?", (nid, auth_uid))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/notifications/read-all', methods=['POST'])
def notif_read_all():
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    con.execute("UPDATE notifications SET read=1 WHERE user_id=?", (auth_uid,))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/notifications/unread')
def notif_unread():
    auth_uid, err = require_auth()
    if err: return err
    con = get_db()
    cnt = con.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0",
                       (auth_uid,)).fetchone()[0]
    con.close()
    return jsonify({'ok': True, 'count': cnt})

@app.route('/api/admin/notifications/broadcast', methods=['POST'])
def adm_notif_broadcast():
    if not check_pw(): return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    d = request.json or {}
    title = (d.get('title') or '').strip()
    body = (d.get('body') or '').strip() or None
    target = d.get('target', 'all')
    # Validation: prevent oversized / non-string payloads being injected
    if not isinstance(title, str) or not title or len(title) > 200:
        return jsonify({'ok': False, 'error': 'Sarlavha 1..200 belgi'}), 400
    if body is not None and (not isinstance(body, str) or len(body) > 1000):
        return jsonify({'ok': False, 'error': 'Tavsif 1..1000 belgi'}), 400
    if not isinstance(target, str) or len(target) > 80:
        return jsonify({'ok': False, 'error': "Noto'g'ri target"}), 400
    con = get_db()
    if isinstance(target, str) and target.startswith('city:'):
        city = target[5:]
        users = rows(con.execute("SELECT id FROM users WHERE city=? AND blocked=0", (city,)).fetchall())
    elif target == 'active':
        users = rows(con.execute("SELECT id FROM users WHERE blocked=0").fetchall())
    else:  # 'all'
        users = rows(con.execute("SELECT id FROM users WHERE blocked=0").fetchall())
    now_ts = time.time()
    for u in users:
        con.execute("""INSERT INTO notifications(user_id, type, title, body, created)
                       VALUES (?, 'system', ?, ?, ?)""",
                    (u['id'], title, body, now_ts))
    con.commit()
    sent = len(users)
    con.close()
    return jsonify({'ok': True, 'sent': sent})

@app.route('/api/admin/notifications')
def adm_notif_list():
    if not check_pw(): return jsonify({'ok': False}), 403
    con = get_db()
    items = rows(con.execute("""
        SELECT n.*, u.name as user_name FROM notifications n
        LEFT JOIN users u ON n.user_id=u.id
        ORDER BY n.id DESC LIMIT 200""").fetchall())
    con.close()
    return jsonify({'ok': True, 'notifications': items})

@app.route('/api/admin/notifications/stats')
def adm_notif_stats():
    if not check_pw(): return jsonify({'ok': False}), 403
    con = get_db()
    today_start = time.time() - 86400
    s = {
        'total':  con.execute("SELECT COUNT(*) FROM notifications").fetchone()[0],
        'today':  con.execute("SELECT COUNT(*) FROM notifications WHERE created > ?", (today_start,)).fetchone()[0],
        'unread': con.execute("SELECT COUNT(*) FROM notifications WHERE read=0").fetchone()[0],
    }
    con.close()
    return jsonify({'ok': True, 'stats': s})

# ── DEPRECATED: eski memory-based SMS endpointlari ─────────
# Bu endpointlar gunicorn'ning multi-worker rejimida ishonchsiz edi
# (kod bir worker xotirasiga yozilib, boshqa worker tekshira olmasdi).
# Yangi /api/send-otp va /api/verify-otp DB-tagida ishlaydi.
# Rollback kerak bo'lsa shu blokni qayta yoqing.
#
# from sms_service import send_otp, verify_otp
#
# @app.route('/api/sms/send', methods=['POST'])
# def sms_send():
#     d = request.json or {}
#     phone = d.get('phone', '').replace(' ', '').replace('+', '')
#     if phone.startswith('998'): phone = phone[3:]
#     if len(phone) < 9: return jsonify({'ok': False, 'error': "Raqam xato"})
#     ok, code = send_otp(phone)
#     return jsonify({'ok': ok, 'message': 'SMS yuborildi' if ok else 'SMS yuborilmadi'})
#
# @app.route('/api/sms/verify', methods=['POST'])
# def sms_verify():
#     d = request.json or {}
#     phone = d.get('phone', '').replace(' ', '').replace('+', '')
#     if phone.startswith('998'): phone = phone[3:]
#     ok, msg = verify_otp(phone, d.get('code', ''))
#     return jsonify({'ok': ok, 'message': msg})


# ── Entry point — fayl OXIRIDA turishi SHART: yuqorida e'lon qilingan barcha
# route'lar gunicorn import'da ham, to'g'ridan-to'g'ri run'da ham ro'yxatdan o'tsin ──
if __name__ == '__main__':
    w = 50
    print('\033[92m' + '╔' + '═'*w + '╗')
    print('║' + ' Soqit Server — ishlamoqda! 🚀'.center(w) + '║')
    print('║' + ''.center(w) + '║')
    print('║' + ('  Sayt:    http://localhost:5000').ljust(w) + '║')
    print('║' + ('  Admin:   http://localhost:5000/admin').ljust(w) + '║')
    print('║' + ('  DB:      savob.db').ljust(w) + '║')
    print('╚' + '═'*w + '╝\033[0m')
    app.run(host='0.0.0.0', port=5000, debug=False)
