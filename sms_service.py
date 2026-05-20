"""
Eskiz SMS Service for Soqit
Secrets are loaded from environment (see /opt/soqit/.env on production).
"""
import os, requests, random, time, threading

ESKIZ_EMAIL = os.environ.get('ESKIZ_EMAIL', '')
ESKIZ_PASSWORD = os.environ.get('ESKIZ_PASSWORD', '')
ESKIZ_API = "https://notify.eskiz.uz/api"

_token = None
_token_time = 0
_otp_store = {}  # {phone: {code, expires, attempts}}
_lock = threading.Lock()

def get_token():
    global _token, _token_time
    if _token and time.time() - _token_time < 86400:
        return _token
    try:
        r = requests.post(f"{ESKIZ_API}/auth/login",
            data={"email": ESKIZ_EMAIL, "password": ESKIZ_PASSWORD}, timeout=10)
        d = r.json()
        if d.get("data", {}).get("token"):
            _token = d["data"]["token"]
            _token_time = time.time()
            return _token
    except Exception as e:
        print(f"Eskiz token error: {e}")
    return None

def send_sms(phone, message):
    token = get_token()
    if not token:
        return False
    try:
        r = requests.post(f"{ESKIZ_API}/message/sms/send",
            headers={"Authorization": f"Bearer {token}"},
            data={
                "mobile_phone": phone,
                "message": message,
                "from": "4546"
            }, timeout=10)
        d = r.json()
        return d.get("status") == "waiting" or d.get("id")
    except Exception as e:
        print(f"SMS send error: {e}")
        return False

def generate_otp(phone):
    code = str(random.randint(100000, 999999))
    with _lock:
        _otp_store[phone] = {
            "code": code,
            "expires": time.time() + 180,  # 3 daqiqa
            "attempts": 0
        }
    return code

def verify_otp(phone, code):
    with _lock:
        otp = _otp_store.get(phone)
        if not otp:
            return False, "Kod topilmadi. Qayta yuboring."
        if time.time() > otp["expires"]:
            del _otp_store[phone]
            return False, "Kod eskirdi. Qayta yuboring."
        if otp["attempts"] >= 5:
            del _otp_store[phone]
            return False, "Juda ko'p urinish. Qayta yuboring."
        otp["attempts"] += 1
        if otp["code"] == code:
            del _otp_store[phone]
            return True, "OK"
        return False, "Kod noto'g'ri"

def send_otp(phone):
    code = generate_otp(phone)
    full_phone = phone if phone.startswith("998") else "998" + phone
    message = f"Soqit.uz saytiga ro'yxatdan o'tish uchun tasdiqlash kodi: {code}"
    ok = send_sms(full_phone, message)
    return ok, code
