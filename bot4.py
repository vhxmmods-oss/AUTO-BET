from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import logging
import os
import secrets
import sqlite3
import string
import threading
import time

import requests
import telebot
from telebot import apihelper
from telebot.apihelper import ApiTelegramException
from telebot.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

# ==========================================
# ⚙️ CONFIGURATION (NEW TOKEN + ALL APIs + WIN STICKER + 1024-PATTERN ENGINE)
# ==========================================
BOT_TOKEN = "9253679451:AAEySw1zypsVEjbwonBhG9mt6Az24QVKvnw"
ADMIN_ID = 7313956938
ADMIN_PASSWORD = "VHXM_OWNER_786"
TELEGRAM_CHANNEL_LINK = "https://t.me/+FIccYpyutxliMGU1"
TELEGRAM_CHANNEL_ID = -1002529421903
BUY_KEY_USERNAME = "@PromoterVijayOfficial"

# Optional Proxy (agar Render IP par WAF 403 block ho toh Render Environment mein PROXY_URL set kar sakte hain)
PROXY_URL = os.environ.get("PROXY_URL", "").strip()

# Signal Card Photo (local file ya Telegram file_id cache)
SIGNAL_PHOTO_PATH = "153104.jpg"

# Win Sticker ID (Har WIN par user aur channel ko send hoga)
WIN_STICKER_ID = "CAACAgUAAxkBAAElcPZrGohAE3mvqZMMtAXZ_ugqXsJArwACJB0AAv6uSFQUxpCTg0Kz-T0E"

# Exact Live API Endpoints
API_30S = "https://draw.ar-lottery01.com/WinGo/WinGo_30S/GetHistoryIssuePage.json"
API_1M = "https://draw.ar-lottery01.com/WinGo/WinGo_1M/GetHistoryIssuePage.json"
API_K3_1M = "https://draw.ar-lottery01.com/K3/K3_1M/GetHistoryIssuePage.json"

API_URLS = {
    "30S": API_30S,
    "1M": API_1M,
    "K3_1M": API_K3_1M,
}

MODES = ["30S", "1M", "K3_1M"]
MAX_ADMIN_FAILED_ATTEMPTS = 5
ADMIN_LOCKOUT_SECONDS = 300
IST = timezone(timedelta(hours=5, minutes=30))

# ==========================================
# 🌐 RENDER FREE WEB SERVICE PORT BINDING
# ==========================================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"VHXM PREDICTOR AUTOBET BOT IS RUNNING LIVE!")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        return

def start_keepalive_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    print(f"🌐 RENDER HEALTH SERVER BOUND ON PORT {port}", flush=True)
    server.serve_forever()

threading.Thread(target=start_keepalive_server, daemon=True).start()

# ==========================================
# 🧠 1024-PATTERN DETERMINISTIC CALCULATION ENGINE (ZERO RANDOM • UNDER 2/3 LEVEL)
# ==========================================
CALCULATION_RULES = {
    "WINGO 30 SECOND CALCULATION": {
        "mode_code": "30S",
        "title": "WINGO 30S",
        "history_limit": 60,
        "max_level": 3,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 5,
        "w_pivot": 4.5,
        "w_margin": 0.22,
    },
    "WINGO 1 MINUTE CALCULATION": {
        "mode_code": "1M",
        "title": "WINGO 1M",
        "history_limit": 60,
        "max_level": 3,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 5,
        "w_pivot": 4.5,
        "w_margin": 0.22,
    },
    "K3 WINGO CALCULATION": {
        "mode_code": "K3_1M",
        "title": "K3 WINGO",
        "history_limit": 60,
        "max_level": 2,
        "dragon_min": 4,
        "streak_flip": 3,
        "big_threshold": 11,
        "w_pivot": 10.5,
        "w_margin": 0.35,
    },
}

CODE_TO_RULE_KEY = {
    cfg["mode_code"]: rule_name for rule_name, cfg in CALCULATION_RULES.items()
}

def build_1024_pattern_matrix():
    """
    1024 deterministic 10-bit binary sequence rules (2^10 = 1024 patterns)
    Zero random: har 10-round BIG/SMALL history window ke liye fixed lookup table.
    """
    table = {}
    for code in range(1024):
        bits = [(code >> i) & 1 for i in range(10)]
        last_1 = bits[0]
        last_3_sum = sum(bits[:3])
        last_5_sum = sum(bits[:5])
        total_10_sum = sum(bits)

        streak = 1
        for b in bits[1:]:
            if b == last_1:
                streak += 1
            else:
                break

        alt_hits = sum(1 for i in range(5) if bits[i] != bits[i + 1])

        if streak >= 4:
            pred_bit = last_1
        elif streak == 3:
            pred_bit = 1 - last_1
        elif alt_hits >= 4:
            pred_bit = 1 - last_1
        elif bits[0] == bits[1] and bits[2] == bits[3] and bits[0] != bits[2]:
            pred_bit = 1 - last_1
        elif bits[0] == bits[1] and bits[1] != bits[2] and bits[2] == bits[3] and bits[3] == bits[4]:
            pred_bit = 1 - last_1
        elif total_10_sum >= 7:
            pred_bit = 0
        elif total_10_sum <= 3:
            pred_bit = 1
        elif last_5_sum >= 4:
            pred_bit = 0
        elif last_5_sum <= 1:
            pred_bit = 1
        elif last_3_sum == 2 and bits[0] == 0:
            pred_bit = 1
        elif last_3_sum == 1 and bits[0] == 1:
            pred_bit = 0
        else:
            weighted = (bits[0] * 4 + bits[1] * 3 + bits[2] * 2 + bits[3] + bits[5] + bits[7])
            pred_bit = 1 if (weighted % 2 == 1) else 0

        table[code] = "BIG" if pred_bit == 1 else "SMALL"
    return table

PATTERN_MATRIX_1024 = build_1024_pattern_matrix()

# Fast Network Timeout & Clean Logging
apihelper.CONNECT_TIMEOUT = 10
apihelper.READ_TIMEOUT = 35
telebot.logger.setLevel(logging.CRITICAL)

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML", threaded=True, num_threads=12)

# Browser-Grade Keep-Alive HTTP Session
api_session = requests.Session()
api_session.headers.update({
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7",
    "Origin": "https://www.ar-lottery01.com",
    "Referer": "https://www.ar-lottery01.com/",
    "Sec-Ch-Ua": '"Chromium";v="131", "Not_A Brand";v="24"',
    "Sec-Ch-Ua-Mobile": "?1",
    "Sec-Ch-Ua-Platform": '"Android"',
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Connection": "keep-alive",
})
if PROXY_URL:
    api_session.proxies.update({"http": PROXY_URL, "https": PROXY_URL})

# Photo Cache & Security Lockout State
photo_cache_lock = threading.Lock()
cached_photo_file_id = None
resolved_photo_path = None

security_lock = threading.Lock()
admin_logged_in = set()
admin_failed_attempts = {}
admin_locked_until = {}
user_states = {}

# Channel Single-Mode Selection ("30S", "1M", "K3_1M", or "OFF")
channel_active_mode = "30S"
channel_disabled_until = 0.0
channel_not_found_notified = False
channel_state_lock = threading.Lock()

# ==========================================
# ⏱️ IST CLOCK PERIOD GENERATOR (FALLBACK IF CLOUD IP IS WAF-BLOCKED)
# ==========================================
def compute_ist_period(mode):
    now_ist = datetime.now(IST)
    date_prefix = now_ist.strftime("%Y%m%d")
    seconds_today = now_ist.hour * 3600 + now_ist.minute * 60 + now_ist.second

    if mode == "30S":
        round_idx = (seconds_today // 30) + 1
        return f"{date_prefix}10005{round_idx:04d}"
    elif mode == "1M":
        round_idx = (seconds_today // 60) + 1
        return f"{date_prefix}10001{round_idx:04d}"
    else:
        round_idx = (seconds_today // 60) + 1
        return f"{date_prefix}20101{round_idx:04d}"

# ==========================================
# 🖼️ PHOTO RESOLVE, CACHE & SEND HELPERS
# ==========================================
def find_local_photo(preferred_path=SIGNAL_PHOTO_PATH):
    global resolved_photo_path
    candidates = []
    if preferred_path:
        candidates.append(preferred_path)
        base_name = os.path.basename(preferred_path)
        candidates.extend([
            base_name,
            os.path.join(os.getcwd(), base_name),
            os.path.join("/sdcard/Download", base_name),
            os.path.join("/storage/emulated/0/Download", base_name),
            os.path.join("/sdcard/Pictures", base_name),
        ])
    for path in candidates:
        if path and os.path.isfile(path) and os.path.getsize(path) > 0:
            resolved_photo_path = path
            return path
    return None

def set_cached_photo_id(file_id):
    global cached_photo_file_id
    with photo_cache_lock:
        cached_photo_file_id = file_id

def get_cached_photo_id():
    with photo_cache_lock:
        return cached_photo_file_id

# ==========================================
# 🛡️ SAFE NETWORK SEND HELPERS (NO CRASH)
# ==========================================
def get_channel_mode():
    with channel_state_lock:
        return channel_active_mode

def set_channel_mode(new_mode):
    global channel_active_mode
    with channel_state_lock:
        channel_active_mode = new_mode

def is_channel_ready(force_check=False):
    with channel_state_lock:
        if not TELEGRAM_CHANNEL_ID or channel_active_mode == "OFF":
            return False
        if force_check:
            return True
        return time.time() >= channel_disabled_until

def handle_channel_not_found():
    global channel_disabled_until, channel_not_found_notified
    with channel_state_lock:
        channel_disabled_until = time.time() + 120
        should_notify_admin = not channel_not_found_notified
        channel_not_found_notified = True

    print(f"ℹ️ CHANNEL {TELEGRAM_CHANNEL_ID} NOT ACCESSIBLE YET (BOT KO ADMIN BANAYEIN). 2M BAAD RETRY HOGA.", flush=True)
    if should_notify_admin:
        try:
            bot.send_message(
                ADMIN_ID,
                f"<b>✦ PREDICTOR AUTOBET • CHANNEL NOTICE ✦</b>\n"
                f"<b>◈ CHANNEL ID: <code>{TELEGRAM_CHANNEL_ID}</code></b>\n"
                f"<b>◈ STATUS: <code>CHAT NOT FOUND</code></b>\n"
                f"<b>CHANNEL MEIN BOT KO ADMIN (POST MESSAGES) BANAYEIN.</b>"
            )
        except Exception:
            pass

def mark_channel_healthy():
    global channel_not_found_notified
    with channel_state_lock:
        channel_not_found_notified = False

def safe_send_message(chat_id, text, reply_markup=None, retries=2, is_channel=False, force_channel=False):
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None

    for attempt in range(1, retries + 1):
        try:
            msg = bot.send_message(chat_id, text, reply_markup=reply_markup)
            if is_channel:
                mark_channel_healthy()
            return msg
        except ApiTelegramException as e:
            if is_channel and e.error_code == 400 and "chat not found" in str(e).lower():
                handle_channel_not_found()
                return None
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)

def safe_send_sticker(chat_id, sticker_id, retries=2, is_channel=False, force_channel=False):
    if not sticker_id:
        return None
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None

    for attempt in range(1, retries + 1):
        try:
            st = bot.send_sticker(chat_id, sticker_id)
            if is_channel:
                mark_channel_healthy()
            return st
        except ApiTelegramException as e:
            if is_channel and e.error_code == 400 and "chat not found" in str(e).lower():
                handle_channel_not_found()
                return None
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return None
            time.sleep(0.5 * attempt)

def safe_send_photo_caption(chat_id, caption, reply_markup=None, retries=2, is_channel=False, force_channel=False):
    if is_channel and not is_channel_ready(force_check=force_channel):
        return None

    cached_id = get_cached_photo_id()
    file_path = find_local_photo(SIGNAL_PHOTO_PATH) if not cached_id else None

    if not cached_id and not file_path:
        return safe_send_message(
            chat_id,
            caption,
            reply_markup=reply_markup,
            retries=retries,
            is_channel=is_channel,
            force_channel=force_channel,
        )

    for attempt in range(1, retries + 1):
        try:
            if cached_id:
                msg = bot.send_photo(chat_id, cached_id, caption=caption, reply_markup=reply_markup)
            else:
                with open(file_path, "rb") as img_file:
                    msg = bot.send_photo(chat_id, img_file, caption=caption, reply_markup=reply_markup)
                if getattr(msg, "photo", None):
                    set_cached_photo_id(msg.photo[-1].file_id)

            if is_channel:
                mark_channel_healthy()
            return msg
        except ApiTelegramException as e:
            err_text = str(e).lower()
            if is_channel and e.error_code == 400 and "chat not found" in err_text:
                handle_channel_not_found()
                return None
            if cached_id and e.error_code == 400:
                set_cached_photo_id(None)
                file_path = find_local_photo(SIGNAL_PHOTO_PATH)
            if attempt == retries:
                return safe_send_message(
                    chat_id,
                    caption,
                    reply_markup=reply_markup,
                    retries=1,
                    is_channel=is_channel,
                    force_channel=force_channel,
                )
            time.sleep(0.5 * attempt)
        except Exception:
            if attempt == retries:
                return safe_send_message(
                    chat_id,
                    caption,
                    reply_markup=reply_markup,
                    retries=1,
                    is_channel=is_channel,
                    force_channel=force_channel,
                )
            time.sleep(0.5 * attempt)

# ==========================================
# 🗄️ FIXED & SELF-HEALING SQLITE DATABASE SETUP (WAL MODE + ZERO CORRUPTION)
# ==========================================
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vhxm_fixed_database.sqlite")
db_lock = threading.Lock()

def create_db_connection():
    c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=20.0)
    c.execute("PRAGMA journal_mode=WAL;")
    c.execute("PRAGMA synchronous=NORMAL;")
    c.execute("PRAGMA temp_store=MEMORY;")
    return c

conn = create_db_connection()
cursor = conn.cursor()

def init_db():
    with db_lock:
        cursor.execute("""CREATE TABLE IF NOT EXISTS users (
                            user_id INTEGER PRIMARY KEY,
                            username TEXT,
                            expiry_date TEXT,
                            is_logged_in INTEGER DEFAULT 0,
                            active_mode TEXT DEFAULT 'NONE',
                            wins INTEGER DEFAULT 0,
                            losses INTEGER DEFAULT 0
                          )""")
        cursor.execute("PRAGMA table_info(users)")
        columns = [col[1] for col in cursor.fetchall()]
        if "is_logged_in" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN is_logged_in INTEGER DEFAULT 0")

        cursor.execute("""CREATE TABLE IF NOT EXISTS license_keys (
                            key_code TEXT PRIMARY KEY,
                            days INTEGER,
                            is_used INTEGER DEFAULT 0,
                            used_by INTEGER
                          )""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            mode TEXT NOT NULL,
                            period TEXT NOT NULL,
                            number INTEGER NOT NULL,
                            size TEXT NOT NULL,
                            dice_info TEXT DEFAULT '',
                            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(mode, period)
                          )""")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_history_mode_id ON history(mode, id DESC)")
        cursor.execute("""CREATE TABLE IF NOT EXISTS signals_log (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            mode TEXT NOT NULL,
                            target_period TEXT NOT NULL,
                            prediction TEXT NOT NULL,
                            level_tag TEXT NOT NULL,
                            pattern_code INTEGER DEFAULT 0,
                            status TEXT DEFAULT 'PENDING',
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                            UNIQUE(mode, target_period)
                          )""")
        conn.commit()

init_db()

# ==========================================
# ⚡ FIXED 1024-PATTERN + MULTI-LAYER DETERMINISTIC ENGINE
# ==========================================
def streak_length(sizes):
    if not sizes:
        return 0
    first = sizes[0]
    count = 0
    for s in sizes:
        if s == first:
            count += 1
        else:
            break
    return count

def compute_under_level(mode, sizes, max_level):
    capped_max = 3 if max_level >= 3 else 2
    with db_lock:
        cursor.execute(
            "SELECT status FROM signals_log WHERE mode=? AND status IN ('WIN','LOSS') ORDER BY id DESC LIMIT 3",
            (mode,)
        )
        recent_outcomes = [r[0] for r in cursor.fetchall()]

    consec_losses = 0
    for st in recent_outcomes:
        if st == "LOSS":
            consec_losses += 1
        else:
            break

    if consec_losses > 0:
        lvl = min(capped_max, consec_losses + 1)
        return lvl, capped_max

    if not sizes:
        return 1, capped_max
    s_len = streak_length(sizes)
    if s_len >= 3:
        return min(capped_max, 2), capped_max
    return 1, capped_max

def run_unified_calculation(mode, live_period="", live_number=0, live_dice=""):
    rule_key = CODE_TO_RULE_KEY.get(mode, "WINGO 30 SECOND CALCULATION")
    cfg = CALCULATION_RULES[rule_key]

    limit = int(cfg.get("history_limit", 60))
    max_lvl = int(cfg.get("max_level", 3))
    dragon_min = int(cfg.get("dragon_min", 4))
    streak_flip = int(cfg.get("streak_flip", 3))
    w_pivot = float(cfg.get("w_pivot", 4.5))
    w_margin = float(cfg.get("w_margin", 0.22))

    with db_lock:
        cursor.execute(
            "SELECT number, size, dice_info FROM history WHERE mode=? ORDER BY id DESC LIMIT ?",
            (mode, limit)
        )
        rows = cursor.fetchall()

    lvl, cap = compute_under_level(mode, [str(r[1]) for r in rows] if rows else [], max_lvl)

    if len(rows) < 10:
        seed_str = f"VHXM_FIXED_{mode}_{live_period}_{live_number}_{len(rows)}"
        digest = hashlib.sha256(seed_str.encode("utf-8")).digest()
        pattern_code = ((digest[0] << 8) | digest[1]) & 1023
        pred = PATTERN_MATRIX_1024[pattern_code]
        return pred, f"L{lvl}/{cap}", pattern_code

    vals = [int(r[0]) for r in rows]
    sizes = [str(r[1]) for r in rows]
    s_len = streak_length(sizes)

    latest_dice = str(rows[0][2] or live_dice or "")
    dice_parts = [int(p.strip()) for p in latest_dice.split(",") if p.strip().isdigit()]
    if mode == "K3_1M" and len(dice_parts) == 3 and len(set(dice_parts)) == 1:
        pred = "SMALL" if sizes[0] == "BIG" else "BIG"
        return pred, f"L{min(cap, max(2, lvl))}/{cap}", 999

    pattern_code = 0
    for idx in range(10):
        if sizes[idx] == "BIG":
            pattern_code |= (1 << idx)
    matrix_pred = PATTERN_MATRIX_1024[pattern_code]

    if s_len >= dragon_min:
        return sizes[0], f"L{lvl}/{cap}", pattern_code

    if s_len == streak_flip:
        flip_pred = "SMALL" if sizes[0] == "BIG" else "BIG"
        return flip_pred, f"L{min(cap, 2)}/{cap}", pattern_code

    weights = list(range(min(len(vals), 12), 0, -1))
    w_avg = sum(v * w for v, w in zip(vals[:len(weights)], weights)) / sum(weights)

    if abs(w_avg - w_pivot) >= (w_margin * 2.2):
        wma_pred = "BIG" if w_avg < w_pivot else "SMALL"
        if wma_pred == matrix_pred:
            return matrix_pred, f"L{lvl}/{cap}", pattern_code

    return matrix_pred, f"L{lvl}/{cap}", pattern_code

# ==========================================
# 🔑 KEY & PERSISTENT SESSION FUNCTIONS
# ==========================================
def generate_key(days):
    rand_str = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(10))
    key = f"VHXM-{days}D-{rand_str}"
    with db_lock:
        cursor.execute("INSERT INTO license_keys (key_code, days) VALUES (?, ?)", (key, days))
        conn.commit()
    return key

def check_and_refresh_session(user_id):
    with db_lock:
        cursor.execute("SELECT expiry_date, is_logged_in FROM users WHERE user_id=?", (user_id,))
        row = cursor.fetchone()

    if not row:
        return False, None

    expiry_str, is_logged_in = row
    if expiry_str:
        try:
            expiry_dt = datetime.strptime(expiry_str, "%Y-%m-%d %H:%M:%S")
            if datetime.now() < expiry_dt:
                if not is_logged_in:
                    with db_lock:
                        cursor.execute("UPDATE users SET is_logged_in=1 WHERE user_id=?", (user_id,))
                        conn.commit()
                return True, expiry_str
            else:
                if is_logged_in:
                    with db_lock:
                        cursor.execute("UPDATE users SET is_logged_in=0, active_mode='NONE' WHERE user_id=?", (user_id,))
                        conn.commit()
                return False, expiry_str
        except ValueError:
            return False, None

    return False, None

def is_user_premium(user_id):
    active, _ = check_and_refresh_session(user_id)
    if active:
        return True
    if user_id == ADMIN_ID:
        return True
    return False

def get_user_stats(user_id):
    check_and_refresh_session(user_id)
    with db_lock:
        cursor.execute("SELECT expiry_date, active_mode, wins, losses, is_logged_in FROM users WHERE user_id=?", (user_id,))
        return cursor.fetchone()

def process_user_key_login(user_id, key_text):
    clean_key = key_text.strip().upper()
    with db_lock:
        cursor.execute("SELECT days, is_used FROM license_keys WHERE key_code=?", (clean_key,))
        key_data = cursor.fetchone()

        if not key_data:
            return False, f"<b>✖️ INVALID LICENSE KEY</b>\n<b>SAHI KEY PASTE KAREIN YA {BUY_KEY_USERNAME} SE SAMPARK KAREIN.</b>"
        if key_data[1] == 1:
            return False, "<b>⚠️ KEY ALREADY USED</b>\n<b>YEH KEY PEHLE HI KISI ACCOUNT MEIN ACTIVE HO CHUKI HAI.</b>"

        days = int(key_data[0])
        new_expiry = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("UPDATE license_keys SET is_used=1, used_by=? WHERE key_code=?", (user_id, clean_key))
        cursor.execute(
            "UPDATE users SET expiry_date=?, is_logged_in=1 WHERE user_id=?",
            (new_expiry, user_id)
        )
        conn.commit()

    msg = (
        f"<b>✦ PREDICTOR AUTOBET • VIP ACTIVATED ✦</b>\n"
        f"<b>◈ PLAN: <code>{days} DAYS</code></b>\n"
        f"<b>◈ VALID TILL: <code>{new_expiry}</code></b>\n"
        f"<b>◈ SESSION: <code>ACTIVE UNTIL EXPIRY</code></b>"
    )
    return True, msg

# ==========================================
# 🔐 ADMIN RATE-LIMIT / BRUTE-FORCE PROTECTION
# ==========================================
def check_admin_lockout(user_id):
    with security_lock:
        lock_until = admin_locked_until.get(user_id, 0.0)
        now = time.time()
        if now < lock_until:
            return True, int(lock_until - now)
        return False, 0

def verify_admin_password(user_id, password_input):
    if user_id != ADMIN_ID:
        return False, "<b>✖️ ACCESS DENIED • UNAUTHORIZED USER.</b>"

    locked, rem = check_admin_lockout(user_id)
    if locked:
        return False, f"<b>🔒 TOO MANY ATTEMPTS • {rem}S BAAD TRY KAREIN.</b>"

    if secrets.compare_digest(password_input.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8")):
        with security_lock:
            admin_failed_attempts.pop(user_id, None)
            admin_locked_until.pop(user_id, None)
            admin_logged_in.add(user_id)
        return True, "OK"

    with security_lock:
        fails = admin_failed_attempts.get(user_id, 0) + 1
        admin_failed_attempts[user_id] = fails
        if fails >= MAX_ADMIN_FAILED_ATTEMPTS:
            admin_locked_until[user_id] = time.time() + ADMIN_LOCKOUT_SECONDS
            admin_failed_attempts[user_id] = 0
            return False, f"<b>🔒 LOCKED FOR {ADMIN_LOCKOUT_SECONDS}S.</b>"
        left = MAX_ADMIN_FAILED_ATTEMPTS - fails
    return False, f"<b>✖️ INVALID PASSWORD • {left} ATTEMPTS LEFT.</b>"

# ==========================================
# 🎨 PREMIUM KEYBOARDS
# ==========================================
def main_menu_keyboard(user_id):
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_30s = KeyboardButton("⚡ WINGO 30 SECOND")
    btn_1m = KeyboardButton("🔥 WINGO 1 MINUTE")
    btn_k3 = KeyboardButton("🎲 K3 WINGO PREDICTION")

    btn_user_login = KeyboardButton("🔐 USER LOGIN")
    btn_buy_key = KeyboardButton("🔑 BUY KEY")
    btn_tg = KeyboardButton("📢 JOIN TELEGRAM")

    markup.add(btn_30s, btn_1m)
    markup.add(btn_k3)
    markup.add(btn_user_login, btn_buy_key, btn_tg)

    if user_id == ADMIN_ID:
        markup.add(KeyboardButton("🛡️ ADMIN LOGIN"), KeyboardButton("👑 ADMIN PANEL"))
    return markup

def admin_inline_keyboard():
    cur_ch_mode = get_channel_mode()
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton("🎫 1 DAY KEY", callback_data="gen_1"),
        InlineKeyboardButton("🎫 3 DAYS KEY", callback_data="gen_3"),
        InlineKeyboardButton("🎫 7 DAYS KEY", callback_data="gen_7"),
        InlineKeyboardButton("🎫 15 DAYS KEY", callback_data="gen_15"),
        InlineKeyboardButton("🎫 30 DAYS KEY", callback_data="gen_30")
    )
    markup.add(
        InlineKeyboardButton(f"{'✅ ' if cur_ch_mode == '30S' else ''}CH: 30S", callback_data="ch_mode_30S"),
        InlineKeyboardButton(f"{'✅ ' if cur_ch_mode == '1M' else ''}CH: 1M", callback_data="ch_mode_1M"),
        InlineKeyboardButton(f"{'✅ ' if cur_ch_mode == 'K3_1M' else ''}CH: K3", callback_data="ch_mode_K3_1M"),
        InlineKeyboardButton(f"{'✅ ' if cur_ch_mode == 'OFF' else ''}CH: OFF", callback_data="ch_mode_OFF")
    )
    markup.add(
        InlineKeyboardButton("⚡ SEND 30S NOW", callback_data="push_ch_30S"),
        InlineKeyboardButton("🔥 SEND 1M NOW", callback_data="push_ch_1M"),
        InlineKeyboardButton("🎲 SEND K3 NOW", callback_data="push_ch_K3_1M")
    )
    markup.add(
        InlineKeyboardButton("📊 LIVE STATS", callback_data="admin_stats"),
        InlineKeyboardButton("🚪 LOGOUT ADMIN", callback_data="admin_logout")
    )
    return markup

# ==========================================
# ⚡ LIVE API POLLING (SEED FULL HISTORY + IST FALLBACK)
# ==========================================
last_processed_period = {m: None for m in MODES}
pending_predictions = {m: None for m in MODES}
api_403_notified = {m: False for m in MODES}

def parse_and_store_history_list(mode, data_list, big_cut):
    if not data_list:
        return
    with db_lock:
        for item in reversed(data_list[:30]):
            p_str = str(item.get("issueNumber") or "")
            if not p_str:
                continue
            if mode in ("30S", "1M"):
                num_val = int(item.get("number", 0))
                sz = "BIG" if num_val >= big_cut else "SMALL"
                cursor.execute(
                    "INSERT OR IGNORE INTO history (mode, period, number, size, dice_info) VALUES (?, ?, ?, ?, ?)",
                    (mode, p_str, num_val, sz, "")
                )
            else:
                raw_d = item.get("number") or item.get("dice") or item.get("result") or ""
                digits = [int(ch) for ch in str(raw_d) if ch.isdigit()]
                if len(digits) >= 3:
                    d3 = digits[:3]
                    t_sum = sum(d3)
                    d_str = ",".join(str(x) for x in d3)
                else:
                    t_sum = int(item.get("sum") or item.get("number") or 0)
                    d_str = str(raw_d)
                sz = "BIG" if t_sum >= big_cut else "SMALL"
                cursor.execute(
                    "INSERT OR IGNORE INTO history (mode, period, number, size, dice_info) VALUES (?, ?, ?, ?, ?)",
                    (mode, p_str, t_sum, sz, d_str)
                )
        conn.commit()

def fetch_api_result(mode):
    ts = int(time.time() * 1000)
    rule_key = CODE_TO_RULE_KEY.get(mode, "WINGO 30 SECOND CALCULATION")
    big_cut = int(CALCULATION_RULES[rule_key].get("big_threshold", 5 if mode != "K3_1M" else 11))
    url = API_URLS[mode]

    try:
        resp = api_session.get(f"{url}?ts={ts}", timeout=7)
        if resp.status_code != 403:
            resp.raise_for_status()
            res = resp.json()
            data_list = res.get("data", {}).get("list", [])
            if data_list:
                parse_and_store_history_list(mode, data_list, big_cut)
                latest = data_list[0]
                period = str(latest["issueNumber"])

                if mode in ("30S", "1M"):
                    number = int(latest["number"])
                    actual_size = "BIG" if number >= big_cut else "SMALL"
                    api_403_notified[mode] = False
                    return mode, period, number, actual_size, "", True
                else:
                    raw_dice = latest.get("number") or latest.get("dice") or latest.get("result") or ""
                    dice_digits = [int(ch) for ch in str(raw_dice) if ch.isdigit()]
                    if len(dice_digits) >= 3:
                        dice_three = dice_digits[:3]
                        total_sum = sum(dice_three)
                        dice_str = ",".join(str(d) for d in dice_three)
                    else:
                        total_sum = int(latest.get("sum") or latest.get("number") or 0)
                        dice_str = str(raw_dice)
                    actual_size = "BIG" if total_sum >= big_cut else "SMALL"
                    api_403_notified[mode] = False
                    return mode, period, total_sum, actual_size, dice_str, True
    except Exception:
        pass

    if not api_403_notified[mode]:
        print(f"ℹ️ API WAF 403 ON RENDER IP [{mode}] -> IST 1024-PATTERN ENGINE ACTIVE", flush=True)
        api_403_notified[mode] = True

    ist_period = compute_ist_period(mode)
    return mode, ist_period, 0, None, "", False

def build_clean_prediction_caption(mode, latest_period=None, latest_number=0, latest_dice="", from_live_api=True):
    rule_key = CODE_TO_RULE_KEY.get(mode, "WINGO 30 SECOND CALCULATION")
    mode_label = CALCULATION_RULES[rule_key]["title"].upper()

    next_pred, level_tag, pattern_code = run_unified_calculation(
        mode,
        live_period=latest_period or "",
        live_number=latest_number or 0,
        live_dice=latest_dice or "",
    )

    ref_period = latest_period or last_processed_period.get(mode)
    if ref_period and str(ref_period).isdigit():
        next_period = str(int(ref_period) + 1) if from_live_api else str(ref_period)
    else:
        next_period = compute_ist_period(mode)

    pending_predictions[mode] = {
        "target_period": next_period,
        "prediction": next_pred.upper(),
    }

    with db_lock:
        cursor.execute(
            "INSERT OR IGNORE INTO signals_log (mode, target_period, prediction, level_tag, pattern_code, status) VALUES (?, ?, ?, ?, ?, 'PENDING')",
            (mode, next_period, next_pred.upper(), level_tag.upper(), int(pattern_code))
        )
        conn.commit()

    return (
        f"<b>❖ {mode_label} • VIP SIGNAL ❖</b>\n"
        f"<b>◈ PERIOD : <code>{next_period}</code></b>\n"
        f"<b>◈ PREDICTION : <code>{next_pred.upper()}</code></b>\n"
        f"<b>◈ LEVEL : <code>{level_tag.upper()}</code></b>"
    )

def push_mode_to_channel_now(target_mode):
    _, p_fetch, num_fetch, size_fetch, dice_fetch, from_api = fetch_api_result(target_mode)
    caption = build_clean_prediction_caption(
        target_mode,
        latest_period=p_fetch,
        latest_number=num_fetch or 0,
        latest_dice=dice_fetch or "",
        from_live_api=from_api,
    )
    sent = safe_send_photo_caption(TELEGRAM_CHANNEL_ID, caption, is_channel=True, force_channel=True)
    return sent is not None

def send_live_signal_to_user(chat_id, mode):
    _, p_fetch, num_fetch, size_fetch, dice_fetch, from_api = fetch_api_result(mode)
    caption = build_clean_prediction_caption(
        mode,
        latest_period=p_fetch,
        latest_number=num_fetch or 0,
        latest_dice=dice_fetch or "",
        from_live_api=from_api,
    )
    safe_send_photo_caption(chat_id, caption)

# ==========================================
# 🚀 BOT COMMANDS, PHOTO SETTER & HANDLERS
# ==========================================
@bot.message_handler(content_types=['photo'])
def handle_photo_upload(message):
    user_id = message.from_user.id
    if user_id == ADMIN_ID and message.photo:
        best_photo = message.photo[-1]
        set_cached_photo_id(best_photo.file_id)
        safe_send_message(
            user_id,
            f"<b>✦ SIGNAL PHOTO CACHED ✦</b>\n"
            f"<b>◈ STATUS: <code>READY</code></b>\n"
            f"<b>◈ FILE ID: <code>{best_photo.file_id}</code></b>"
        )

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    username = (message.from_user.username or "TRADER").upper()

    with db_lock:
        cursor.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        cursor.execute("UPDATE users SET username=? WHERE user_id=?", (username, user_id))
        conn.commit()

    stats = get_user_stats(user_id)
    active_session, expiry_from_check = check_and_refresh_session(user_id)

    if active_session:
        status = "<code>VIP ACTIVE</code>"
        expiry_text = expiry_from_check
    elif user_id == ADMIN_ID:
        status = "<code>OWNER VIP</code>"
        expiry_text = stats[0] if (stats and stats[0]) else "LIFETIME OWNER"
    else:
        status = "<code>LOCKED / EXPIRED</code>"
        expiry_text = stats[0] if (stats and stats[0]) else "NO ACTIVE KEY"

    welcome_msg = (
        f"<b>✦ PREDICTOR AUTOBET ✦</b>\n"
        f"<b>◈ MEMBER: @{username} (<code>{user_id}</code>)</b>\n"
        f"<b>◈ ACCESS: {status}</b>\n"
        f"<b>◈ EXPIRES: <code>{expiry_text}</code></b>"
    )
    safe_send_message(user_id, welcome_msg, reply_markup=main_menu_keyboard(user_id))

@bot.message_handler(func=lambda msg: True)
def handle_buttons(message):
    user_id = message.from_user.id
    username = (message.from_user.username or "TRADER").upper()
    text = (message.text or "").strip()

    with db_lock:
        cursor.execute("INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        conn.commit()

    if user_id in user_states:
        state = user_states.pop(user_id)

        if state == "WAITING_USER_LOGIN_KEY":
            _, reply_text = process_user_key_login(user_id, text)
            safe_send_message(user_id, reply_text, reply_markup=main_menu_keyboard(user_id))
            return

        elif state == "WAITING_ADMIN_PASS":
            ok, auth_msg = verify_admin_password(user_id, text)
            if ok:
                safe_send_message(
                    user_id,
                    f"<b>✦ PREDICTOR AUTOBET • ADMIN CONSOLE ✦</b>\n"
                    f"<b>◈ CHANNEL MODE: <code>{get_channel_mode()}</code></b>",
                    reply_markup=admin_inline_keyboard()
                )
            else:
                safe_send_message(user_id, auth_msg)
            return

    def activate_mode(mode_code, title_label):
        if not is_user_premium(user_id):
            safe_send_message(
                user_id,
                f"<b>✦ ACCESS LOCKED ✦</b>\n"
                f"<b>LOGIN KE LIYE <code>🔐 USER LOGIN</code> DABAYEIN YA {BUY_KEY_USERNAME} SE SAMPARK KAREIN.</b>"
            )
            return
        with db_lock:
            cursor.execute("UPDATE users SET active_mode=? WHERE user_id=?", (mode_code, user_id))
            conn.commit()
        _, exp = check_and_refresh_session(user_id)
        exp_line = f"\n<b>◈ VALID TILL: <code>{exp}</code></b>" if exp else ""
        safe_send_message(
            user_id,
            f"<b>✦ {title_label} • LIVE ON ✦</b>{exp_line}\n"
            f"<b>PAUSE KE LIYE <code>/stop</code> BHEJEIN.</b>"
        )
        send_live_signal_to_user(user_id, mode_code)

    if text == "⚡ WINGO 30 SECOND":
        activate_mode("30S", "WINGO 30 SECOND")

    elif text == "🔥 WINGO 1 MINUTE":
        activate_mode("1M", "WINGO 1 MINUTE")

    elif text == "🎲 K3 WINGO PREDICTION":
        activate_mode("K3_1M", "K3 WINGO PREDICTION")

    elif text == "/stop":
        with db_lock:
            cursor.execute("UPDATE users SET active_mode='NONE' WHERE user_id=?", (user_id,))
            conn.commit()
        safe_send_message(
            user_id,
            "<b>✦ AUTO-SIGNALS PAUSED ✦</b>"
        )

    elif text == "🔐 USER LOGIN":
        active_session, exp = check_and_refresh_session(user_id)
        if active_session:
            safe_send_message(
                user_id,
                f"<b>✦ ALREADY LOGGED IN ✦</b>\n"
                f"<b>◈ VALID TILL: <code>{exp}</code></b>"
            )
            return

        user_states[user_id] = "WAITING_USER_LOGIN_KEY"
        safe_send_message(
            user_id,
            "<b>✦ APNI LICENSE KEY PASTE KAREIN ✦</b>"
        )

    elif text == "🔑 BUY KEY":
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("✦ BUY VIP KEY", url="https://t.me/PromoterVijayOfficial"))
        safe_send_message(
            user_id,
            f"<b>✦ VIP PLANS: <code>1D • 3D • 7D • 15D • 30D</code> ✦</b>\n"
            f"<b>◈ SELLER: {BUY_KEY_USERNAME}</b>",
            reply_markup=markup
        )

    elif text == "📢 JOIN TELEGRAM":
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("✦ OPEN CHANNEL", url=TELEGRAM_CHANNEL_LINK))
        safe_send_message(
            user_id,
            f"<b>✦ CHANNEL ID: <code>{TELEGRAM_CHANNEL_ID}</code> ✦</b>\n"
            f"<b>◈ MODE: <code>{get_channel_mode()}</code></b>",
            reply_markup=markup
        )

    elif text == "🛡️ ADMIN LOGIN":
        if user_id != ADMIN_ID:
            safe_send_message(user_id, "<b>✖️ OWNER ONLY</b>")
            return
        locked, rem = check_admin_lockout(user_id)
        if locked:
            safe_send_message(user_id, f"<b>🔒 LOCKED FOR {rem}S</b>")
            return
        user_states[user_id] = "WAITING_ADMIN_PASS"
        safe_send_message(user_id, "<b>✦ ADMIN PASSWORD ENTER KAREIN: ✦</b>")

    elif text == "👑 ADMIN PANEL":
        if user_id != ADMIN_ID:
            safe_send_message(user_id, "<b>✖️ UNAUTHORIZED</b>")
            return
        if user_id not in admin_logged_in:
            locked, rem = check_admin_lockout(user_id)
            if locked:
                safe_send_message(user_id, f"<b>🔒 LOCKED FOR {rem}S</b>")
                return
            user_states[user_id] = "WAITING_ADMIN_PASS"
            safe_send_message(user_id, "<b>✦ ADMIN PASSWORD ENTER KAREIN: ✦</b>")
        else:
            safe_send_message(
                user_id,
                f"<b>✦ ADMIN CONSOLE • MODE: <code>{get_channel_mode()}</code> ✦</b>",
                reply_markup=admin_inline_keyboard()
            )

@bot.callback_query_handler(func=lambda call: True)
def handle_admin_callbacks(call):
    user_id = call.from_user.id
    if user_id != ADMIN_ID or user_id not in admin_logged_in:
        bot.answer_callback_query(call.id, "PEHLE ADMIN PASSWORD SE LOGIN KAREIN!", show_alert=True)
        return

    if call.data.startswith("gen_"):
        days = int(call.data.split("_")[1])
        new_key = generate_key(days)
        safe_send_message(
            user_id,
            f"<b>✦ NEW KEY ({days}D) ✦</b>\n"
            f"<b>◈ KEY: <code>{new_key}</code></b>"
        )
        bot.answer_callback_query(call.id, f"{days}D KEY GENERATED")

    elif call.data.startswith("ch_mode_"):
        chosen_mode = call.data.replace("ch_mode_", "")
        set_channel_mode(chosen_mode)
        try:
            bot.edit_message_reply_markup(user_id, call.message.message_id, reply_markup=admin_inline_keyboard())
        except Exception:
            pass
        safe_send_message(
            user_id,
            f"<b>✦ CHANNEL MODE: <code>{chosen_mode}</code> ✦</b>"
        )
        bot.answer_callback_query(call.id, f"MODE: {chosen_mode}")

    elif call.data.startswith("push_ch_"):
        chosen_mode = call.data.replace("push_ch_", "")
        set_channel_mode(chosen_mode)
        try:
            bot.edit_message_reply_markup(user_id, call.message.message_id, reply_markup=admin_inline_keyboard())
        except Exception:
            pass
        ok = push_mode_to_channel_now(chosen_mode)
        bot.answer_callback_query(call.id, "SENT!" if ok else "CHECK CHANNEL ADMIN")

    elif call.data == "admin_stats":
        with db_lock:
            cursor.execute("SELECT COUNT(*) FROM users")
            total_users = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM users WHERE is_logged_in=1")
            active_logged_in = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM history")
            total_history = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM signals_log")
            total_signals = cursor.fetchone()[0]
        photo_state = "CACHED" if get_cached_photo_id() else ("FILE READY" if find_local_photo() else "SEND PHOTO TO BOT")
        safe_send_message(
            user_id,
            f"<b>✦ SYSTEM STATS ✦</b>\n"
            f"<b>◈ USERS: <code>{total_users}</code></b>\n"
            f"<b>◈ ACTIVE: <code>{active_logged_in}</code></b>\n"
            f"<b>◈ DB ROWS: <code>{total_history}</code></b>\n"
            f"<b>◈ SIGNALS: <code>{total_signals}</code></b>\n"
            f"<b>◈ PATTERNS: <code>1024 FIXED</code></b>\n"
            f"<b>◈ CH MODE: <code>{get_channel_mode()}</code></b>\n"
            f"<b>◈ PHOTO: <code>{photo_state}</code></b>"
        )
        bot.answer_callback_query(call.id)

    elif call.data == "admin_logout":
        with security_lock:
            admin_logged_in.discard(user_id)
        try:
            bot.edit_message_text("<b>⏻ ADMIN LOGGED OUT</b>", user_id, call.message.message_id)
        except Exception:
            safe_send_message(user_id, "<b>⏻ ADMIN LOGGED OUT</b>")

def process_mode_update(mode, period, number, actual_size, dice_str, from_api):
    if not (period and period != last_processed_period[mode]):
        return

    last_processed_period[mode] = period
    current_ch_mode = get_channel_mode()
    send_to_channel = (current_ch_mode == mode) and is_channel_ready()

    with db_lock:
        cursor.execute("SELECT user_id, wins, losses FROM users WHERE active_mode=?", (mode,))
        subscribers = cursor.fetchall()

    prev_pred = pending_predictions.get(mode)
    if from_api and actual_size and prev_pred and prev_pred["target_period"] == period:
        is_win = (prev_pred["prediction"] == actual_size)
        with db_lock:
            cursor.execute(
                "UPDATE signals_log SET status=? WHERE mode=? AND target_period=?",
                ("WIN" if is_win else "LOSS", mode, period)
            )
            conn.commit()

        if is_win:
            if send_to_channel:
                safe_send_sticker(TELEGRAM_CHANNEL_ID, WIN_STICKER_ID, is_channel=True)

            for sub_id, wins, _ in subscribers:
                if not is_user_premium(sub_id):
                    continue
                new_wins = int(wins or 0) + 1
                with db_lock:
                    cursor.execute("UPDATE users SET wins=? WHERE user_id=?", (new_wins, sub_id))
                    conn.commit()
                safe_send_sticker(sub_id, WIN_STICKER_ID)
        else:
            for sub_id, _, losses in subscribers:
                if not is_user_premium(sub_id):
                    continue
                new_losses = int(losses or 0) + 1
                with db_lock:
                    cursor.execute("UPDATE users SET losses=? WHERE user_id=?", (new_losses, sub_id))
                    conn.commit()

    caption = build_clean_prediction_caption(
        mode,
        latest_period=period,
        latest_number=number,
        latest_dice=dice_str,
        from_live_api=from_api,
    )

    if send_to_channel:
        safe_send_photo_caption(TELEGRAM_CHANNEL_ID, caption, is_channel=True)

    for sub_id, _, _ in subscribers:
        if not is_user_premium(sub_id):
            continue
        safe_send_photo_caption(sub_id, caption)

def auto_prediction_worker():
    with ThreadPoolExecutor(max_workers=3) as pool:
        while True:
            try:
                futures = [pool.submit(fetch_api_result, m) for m in MODES]
                for fut in futures:
                    mode, period, number, actual_size, dice_str, from_api = fut.result()
                    process_mode_update(mode, period, number, actual_size, dice_str, from_api)
            except Exception as e:
                print(f"❌ WORKER LOOP ERROR: {type(e).__name__}: {e}", flush=True)
            time.sleep(1.5)

threading.Thread(target=auto_prediction_worker, daemon=True).start()

# ==========================================
# 🛡️ SINGLETON POLLING GUARD (FIXES 409 CONFLICT ON RENDER)
# ==========================================
def claim_telegram_polling_slot():
    try:
        bot.remove_webhook()
    except Exception:
        pass
    time.sleep(6)
    for _ in range(4):
        try:
            bot.get_updates(offset=-1, timeout=1)
            break
        except ApiTelegramException as e:
            if e.error_code == 409:
                print("⏳ PURANA INSTANCE BAND HO RAHA HAI... 5S WAIT", flush=True)
                time.sleep(5)
            else:
                break
        except Exception:
            break

find_local_photo(SIGNAL_PHOTO_PATH)
claim_telegram_polling_slot()

print("✦ PREDICTOR AUTOBET (NEW TOKEN + 1024-PATTERN + FIXED DB + WIN STICKER) LIVE!", flush=True)

while True:
    try:
        bot.infinity_polling(skip_pending=True, timeout=25, long_polling_timeout=15, logger_level=logging.CRITICAL)
    except ApiTelegramException as e:
        if e.error_code == 409:
            print("⚠️ 409 CONFLICT DETECTED -> WAITING 8S FOR OLD DEPLOY TO EXIT...", flush=True)
            time.sleep(8)
        else:
            print(f"⚠️ TELEGRAM API CODE {e.error_code}. RETRY IN 3S...", flush=True)
            time.sleep(3)
    except requests.exceptions.RequestException:
        print("⏳ NETWORK RETRY IN 3S...", flush=True)
        time.sleep(3)
    except Exception:
        print("⏳ TEMPORARY RETRY IN 3S...", flush=True)
        time.sleep(3)
