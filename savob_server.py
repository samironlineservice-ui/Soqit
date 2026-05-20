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

# ── IMAGE STORAGE (file-based, served via https://img.soqit.uz) ──
UPLOAD_DIR      = os.path.join(BASE, 'uploads')
ITEMS_DIR       = os.path.join(UPLOAD_DIR, 'items')
IMG_BASE_URL    = 'https://img.soqit.uz'
MAX_IMAGE_SIZE  = 1200   # max width/height (px)
JPEG_QUALITY    = 82
os.makedirs(ITEMS_DIR, exist_ok=True)

def is_image_url(s):
    return isinstance(s, str) and (s.startswith('http://') or s.startswith('https://'))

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
        filename = uuid.uuid4().hex + '.jpg'
        filepath = os.path.join(ITEMS_DIR, filename)
        img.save(filepath, 'JPEG', quality=JPEG_QUALITY, optimize=True, progressive=True)
        try: os.chmod(filepath, 0o644)
        except: pass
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
    """Faqat bizning img.soqit.uz domenidagi rasmni xavfsiz o'chir."""
    try:
        if not is_image_url(url) or not url.startswith(IMG_BASE_URL + '/items/'):
            return False
        fname = url.rsplit('/', 1)[-1]
        if not re.match(r'^[a-f0-9]{32}\.jpg$', fname):
            return False
        fpath = os.path.join(ITEMS_DIR, fname)
        if os.path.exists(fpath):
            os.unlink(fpath)
            return True
    except Exception:
        log.exception('image unlink error')
    return False

def parse_db_images(raw):
    """DB'dagi images TEXT'ni list ga aylantir."""
    try:
        v = json.loads(raw or '[]')
        return v if isinstance(v, list) else []
    except:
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
    """Helper: return (uid, None) on success or (None, jsonify_response) on failure."""
    uid = authed_uid()
    if not uid:
        return None, (jsonify({'ok': False, 'error': 'auth_required'}), 401)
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

# ── SEO: robots.txt + sitemap.xml ─────────────────────────
@app.route('/robots.txt')
def robots_txt():
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /api/\n"
        "\n"
        "Sitemap: https://soqit.uz/sitemap.xml\n"
    )
    from flask import Response
    return Response(body, mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap_xml():
    today = datetime.date.today().isoformat()
    urls = [
        ('https://soqit.uz/',          '1.0', 'daily'),
        ('https://soqit.uz/?p=items',  '0.9', 'daily'),
        ('https://soqit.uz/?p=about',  '0.6', 'monthly'),
        ('https://soqit.uz/?p=team',   '0.5', 'monthly'),
        ('https://soqit.uz/?p=news',   '0.7', 'weekly'),
        ('https://soqit.uz/?p=rules',  '0.5', 'monthly'),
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
    code = (d.get('code','') or '').strip()
    if not phone or not code:
        return jsonify({'ok': False, 'error': "Telefon yoki kod yo'q"}), 400

    now_ts = time.time()
    con = get_db()
    rec = con.execute(
        "SELECT * FROM otp_codes WHERE phone=? AND verified=0 AND used=0 ORDER BY id DESC LIMIT 1",
        (phone,)).fetchone()
    if not rec:
        con.close()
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
    con.commit()

    if rec['code'] != code:
        con.close()
        return jsonify({'ok': False, 'error': "Kod noto'g'ri"}), 400

    token = secrets.token_urlsafe(32)
    con.execute("UPDATE otp_codes SET verified=1, verify_token=? WHERE id=?",
                (token, rec['id']))
    con.commit(); con.close()
    return jsonify({'ok': True, 'verify_token': token})

# ── AUTH ──────────────────────────────────────────────────
@app.route('/api/register', methods=['POST'])
def register():
    d = request.json or {}
    nm = d.get('name','').strip()
    ph_raw = d.get('phone','').strip()
    ct = d.get('city','')
    pw = d.get('password','')
    token = (d.get('verify_token','') or '').strip()
    if not nm or not ph_raw or not pw:
        return jsonify({'ok': False, 'error': "Maydonlarni to'ldiring"}), 400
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
        con.execute("INSERT INTO users(name,phone,city,password) VALUES(?,?,?,?)",
                    (nm, user_phone, ct, hash_pw(pw)))
        con.commit()
    except sqlite3.IntegrityError:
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
    d = request.json
    ph, pw = d.get('phone','').strip(), d.get('password','')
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

@app.route('/api/user/<int:uid>')
def get_user(uid):
    con = get_db()
    u = r2d(con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone())
    con.close()
    if not u: return jsonify({'ok': False}), 404
    u.pop('password', None)
    return jsonify({'ok': True, 'user': u})

@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    uid = auth_uid  # always trust the token, ignore body's user_id
    con = get_db()
    u = con.execute("SELECT id FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        con.close(); return jsonify({'ok': False, 'error': 'Topilmadi'}), 404
    age = d.get('age')
    gender = d.get('gender', '')
    job = d.get('job', '')
    bio = d.get('bio', '')
    con.execute("UPDATE users SET age=?, gender=?, job=?, bio=? WHERE id=?",
        (int(age) if age else None, gender, job, bio, uid))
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
    sql = "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.status='active'"
    params = []
    if cat: sql += " AND i.category=?"; params.append(cat)
    if q:   sql += " AND (i.title LIKE ? OR i.description LIKE ?)"; params += ['%'+q+'%','%'+q+'%']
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
    con.execute("UPDATE items SET views=views+1 WHERE id=?", (iid,))
    con.commit()
    sql = "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id WHERE i.id=?"
    item = r2d(con.execute(sql, (iid,)).fetchone())
    con.close()
    if not item: return jsonify({'ok': False}), 404
    try: item['images'] = json.loads(item.get('images') or '[]')
    except: item['images'] = []
    if not uid: item.pop('user_phone', None)
    return jsonify({'ok': True, 'item': item})

@app.route('/api/items', methods=['POST'])
def post_item():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    raw_imgs = d.get('images', []) or []
    norm = [normalize_image_input(x) for x in raw_imgs]
    norm = [x for x in norm if x]
    images = json.dumps(norm)
    con = get_db()
    # user_name from DB to prevent spoofing
    u = con.execute("SELECT name FROM users WHERE id=?", (auth_uid,)).fetchone()
    user_name = u['name'] if u else (d.get('user_name','') or '')
    cur = con.execute(
        "INSERT INTO items(title,description,category,city,district,user_id,user_name,images) VALUES(?,?,?,?,?,?,?,?)",
        (d.get('title',''), d.get('description',''), d.get('category',''),
         d.get('city',''), d.get('district',''), auth_uid, user_name, images))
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
    con = get_db()
    cur = con.execute("SELECT user_id, images FROM items WHERE id=?", (iid,)).fetchone()
    if not cur or cur[0] != auth_uid:
        con.close(); return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    old_imgs = parse_db_images(cur[1])
    raw_imgs = d.get('images', []) or []
    norm = [normalize_image_input(x) for x in raw_imgs]
    norm = [x for x in norm if x]
    cleanup_orphan_images(old_imgs, norm)
    images = json.dumps(norm)
    con.execute("UPDATE items SET title=?,description=?,category=?,city=?,district=?,images=? WHERE id=?",
        (d.get('title',''), d.get('description',''), d.get('category',''),
         d.get('city',''), d.get('district',''), images, iid))
    con.commit()
    item = r2d(con.execute("SELECT * FROM items WHERE id=?", (iid,)).fetchone())
    con.close()
    item['images'] = parse_db_images(item.get('images'))
    return jsonify({'ok': True, 'item': item})

@app.route('/api/items/user/<int:uid>')
def user_items(uid):
    con = get_db()
    items_data = rows(con.execute("SELECT * FROM items WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall())
    con.close()
    for item in items_data:
        try: item['images'] = json.loads(item.get('images') or '[]')
        except: item['images'] = []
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

# ── MESSAGES ──────────────────────────────────────────────
@app.route('/api/messages/send', methods=['POST'])
def send_msg():
    auth_uid, err = require_auth()
    if err: return err
    d = request.json or {}
    fi, ti, txt = auth_uid, d.get('to_id'), d.get('text','').strip()
    if not fi or not ti or not txt: return jsonify({'ok': False}), 400
    con = get_db()
    fu = r2d(con.execute("SELECT name FROM users WHERE id=?", (fi,)).fetchone())
    tu = r2d(con.execute("SELECT name FROM users WHERE id=?", (ti,)).fetchone())
    con.execute("INSERT INTO messages(from_id,to_id,from_name,to_name,text) VALUES(?,?,?,?,?)",
        (fi, ti, fu['name'] if fu else '', tu['name'] if tu else '', txt))
    # Notification — qabul qiluvchi uchun
    notification_create(
        user_id=ti, type_='message',
        title=(fu['name'] if fu else "Yangi xabar"),
        body=txt[:120],
        item_id=d.get('item_id'),
        from_user_id=fi,
        con=con)
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/messages/conversation')
def conversation():
    auth_uid, err = require_auth()
    if err: return err
    u1 = auth_uid  # always read as authenticated user
    u2 = request.args.get('user2', type=int) or request.args.get('partner', type=int)
    if not u2: return jsonify({'ok': False, 'error': 'partner kerak'}), 400
    con = get_db()
    msgs = rows(con.execute(
        "SELECT * FROM messages WHERE (from_id=? AND to_id=?) OR (from_id=? AND to_id=?) ORDER BY id",
        (u1,u2,u2,u1)).fetchall())
    con.execute("UPDATE messages SET is_read=1 WHERE from_id=? AND to_id=?", (u2,u1))
    con.commit(); con.close()
    return jsonify({'ok': True, 'messages': msgs})

@app.route('/api/messages/chats/<int:uid>')
def chats(uid):
    auth_uid, err = require_auth()
    if err: return err
    if int(auth_uid) != int(uid):
        return jsonify({'ok': False, 'error': 'Ruxsat yoq'}), 403
    con = get_db()
    msgs = rows(con.execute(
        "SELECT * FROM messages WHERE from_id=? OR to_id=? ORDER BY id DESC", (uid,uid)).fetchall())
    con.close()
    seen = {}
    for m in msgs:
        pid = m['to_id'] if m['from_id']==uid else m['from_id']
        pnm = m['to_name'] if m['from_id']==uid else m['from_name']
        if pid not in seen:
            unread = sum(1 for x in msgs if x['from_id']==pid and x['to_id']==uid and not x['is_read'])
            seen[pid] = {'partner_id':pid,'partner_name':pnm,'last_msg':m['text'],'unread':unread}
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
    fi = auth_uid; ti = d.get('to_id')
    con = get_db()
    fu = r2d(con.execute("SELECT name FROM users WHERE id=?", (fi,)).fetchone())
    con.execute("INSERT INTO requests(from_id,from_name,to_id,item_id,message) VALUES(?,?,?,?,?)",
        (fi, fu['name'] if fu else '', ti, d.get('item_id'), d.get('message','')))
    # Notification — e'lon egasiga
    notification_create(
        user_id=ti, type_='request',
        title="Yangi so'rov",
        body=f"{fu['name'] if fu else 'Foydalanuvchi'} sizning e'loningizga so'rov yubordi",
        item_id=d.get('item_id'),
        from_user_id=fi,
        con=con)
    con.commit()
    txt = d.get('message','')
    con.execute("INSERT INTO messages(from_id,to_id,from_name,text) VALUES(?,?,?,?)",
        (fi, ti, fu['name'] if fu else '', txt))
    con.commit(); con.close()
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
    }
    con.close()
    return jsonify({'ok': True, 'stats': s})

@app.route('/api/admin/items')
def adm_items():
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    items_data = rows(con.execute(
        "SELECT i.*, u.phone as user_phone FROM items i LEFT JOIN users u ON i.user_id=u.id ORDER BY i.id DESC").fetchall())
    con.close()
    for item in items_data:
        try: item['images'] = json.loads(item.get('images') or '[]')
        except: item['images'] = []
    return jsonify({'ok': True, 'items': items_data})

@app.route('/api/admin/users')
def adm_users():
    if not check_pw(): return jsonify({'ok':False}),403
    con = get_db()
    users_data = rows(con.execute("SELECT id,name,phone,city,rating,blocked,created FROM users ORDER BY id DESC").fetchall())
    con.close()
    return jsonify({'ok': True, 'users': users_data})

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
    bl = request.json.get('blocked', 1)
    con = get_db()
    con.execute("UPDATE users SET blocked=? WHERE id=?", (bl, uid))
    con.commit(); con.close()
    return jsonify({'ok': True})

@app.route('/api/admin/item_status/<int:iid>', methods=['POST'])
def adm_status(iid):
    if not check_pw(): return jsonify({'ok':False}),403
    st = request.json.get('status','active')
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
    # Get user's items
    items = rows(con.execute("SELECT id,title,category,city,status,views,created FROM items WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall())
    # Get user's message count
    msg_count = con.execute("SELECT COUNT(*) FROM messages WHERE from_id=? OR to_id=?", (uid,uid)).fetchone()[0]
    # Get user's request count
    req_count = con.execute("SELECT COUNT(*) FROM requests WHERE from_id=?", (uid,)).fetchone()[0]
    con.close()
    u['items'] = items
    u['msg_count'] = msg_count
    u['req_count'] = req_count
    return jsonify({'ok': True, 'user': u})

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




@app.route('/manifest.json')
def manifest():
    return send_file(os.path.join(BASE, 'manifest.json'), mimetype='application/manifest+json')

@app.route('/sw.js')
def sw():
    return send_file(os.path.join(BASE, 'sw.js'), mimetype='application/javascript')

# ── SEO ──────────────────────────────────────────────────
@app.route("/robots.txt")
def robots():
    return send_file(os.path.join(BASE, "robots.txt"), mimetype="text/plain")

@app.route("/sitemap.xml")
def sitemap():
    return send_file(os.path.join(BASE, "sitemap.xml"), mimetype="application/xml")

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
