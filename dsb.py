import asyncio
import aiohttp
import json
import time
import random
import sqlite3
import sys
import os
import signal
import base64
import re
from itertools import cycle
from fake_useragent import UserAgent

# ═══════════════════════════════════════════════
#             CONFIGURATION
# ═══════════════════════════════════════════════
TOKEN = "MTU1MzMxMzA2MzEyMDQwNDUxNw.G60lBZ.sYrHI6YvjghjKMQ4u8j9QKaDO1YARPgrwB2H4c"
OWNER_ID = "1553313063120404517"
PREFIX = "x"
DB_FILE = "dc_tasks.db"

STOP_LEAVE_GC_NAME = "𝘅𝗥𝗘𝗫𝗜 𝗪𝗔𝗦 𝗛𝗘𝗥𝗘 ️⃟𓆪"
GAMEOVER_GC_NAME = "ɾεXί Ƙίʆʆεδ ΨΩU"
GC_MAKER_RENAME = "яєχι'ѕ ∂σмє"
STREAMING_ACTIVITY_NAME = "𝘅𝗥𝗘𝗫𝗜 𝗗𝗘𝗦𝗧𝗥𝗢𝗬𝗜𝗡𝗚 𝗚𝗢𝗗𝗦"

EMOJIS = ["💀", "🔥", "😈", "⚠️", "☠️", "🩸", "⚡", "🕷️", "💢", "🌀", "💣", "🪓", "❄️", "🤬", "👹", "👺", "😡", "🤡", "👿", "🖤", "❤️‍🔥", "💔", "🗡️", "🔪", "⛓️", "🕸️", "🌑", "🌪️", "🌋", "💥", "☄️", "🌩️", "🦂", "🐍", "🦇", "🐺", "🦈", "🐉", "👁️", "🫀", "🧿", "🔱"]

AUTO_REPLY_TEXTS = ["Really lame bud?", "kuch v rndyce 😂", "Bawla tatta h cya bhadwe 😭", "Chup reh rndy putra 🥶", "Kya kehra h haqle 💪🏻🗿", "Rexi ko baap banale fir 🎗️", "Banau tujhe spammer? 🤡", "Chal cudke dikha 🫶🏻", "तेरी माँ को रेक्सी पेलेगा 😁", "Ab lund v chusle fir 😞", "Kitna codu tuje tatte? 🐮", "Cudai mubarak 🥳"]

RUNNING_TASKS = {}  
GC_MAKER_RUNNING = False
GC_MAKER_STOP = False
AUTO_NC_TARGET = None
AUTO_SPAM_TARGET = None
AUTO_REPLY_TARGETS = {} 

# ═══════════════════════════════════════════════
#             ANTI-BAN / SPOOFING (FIXED)
# ═══════════════════════════════════════════════
ua = UserAgent()
UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15"
]

def get_super_props(ua_str=None):
    if not ua_str:
        ua_str = random.choice(UA_POOL)
    build_num = random.choice([348921, 349012, 349100, 350204, 350500])
    
    return {
        "os": "Windows" if "Windows" in ua_str else "Mac OS X",
        "browser": "Chrome" if "Chrome" in ua_str else ("Firefox" if "Firefox" in ua_str else "Safari"),
        "device": "",
        "system_locale": "en-US",
        "browser_user_agent": ua_str,
        "browser_version": "131.0.0.0",
        "os_version": "10",
        "referrer": "",
        "referring_domain": "",
        "referrer_current": "",
        "referring_domain_current": "",
        "release_channel": "stable",
        "client_build_number": build_num,
        "client_event_source": None
    }

def get_headers(ua_str=None):
    if not ua_str:
        ua_str = random.choice(UA_POOL)
    
    super_props = get_super_props(ua_str)
    x_super = base64.b64encode(json.dumps(super_props, separators=(",", ":")).encode()).decode()

    return {
        "Authorization": TOKEN, 
        "User-Agent": ua_str, 
        "X-Super-Properties": x_super,
        "X-Discord-Locale": "en-US", 
        "X-Discord-Timezone": "Asia/Calcutta", 
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9", 
        "Origin": "https://discord.com",
        "Referer": "https://discord.com/channels/@me", 
        "Content-Type": "application/json"
    }

def generate_nonce():
    return str(((int(time.time() * 1000) - 1420070400000) << 22) + random.randint(0, 4194303))

def build_presence_payload():
    return {"status": "online", "since": 0, "activities": [{"name": STREAMING_ACTIVITY_NAME, "type": 1, "url": "https://twitch.tv/rexi"}], "afk": False}

# ═══════════════════════════════════════════════
#         GLOBAL ANTI-BAN RATE LIMITER
# ═══════════════════════════════════════════════
class RateLimiter:
    def __init__(self, max_per_sec=45):
        self.max_per_sec = max_per_sec
        self.tokens = max_per_sec
        self.last_refill = time.monotonic()
        self.global_pause_until = 0.0
        self.route_pauses = {}  
        self._lock = asyncio.Lock()
        self.semaphore = asyncio.Semaphore(10000) # Infinite connections

    async def acquire(self, route_type, channel_id):
        async with self.semaphore: 
            while True:
                now = time.monotonic()
                if now < self.global_pause_until:
                    await asyncio.sleep(min(self.global_pause_until - now, 2.0))
                    continue

                key = (route_type, channel_id)
                route_wait = self.route_pauses.get(key, 0.0)
                if now < route_wait:
                    await asyncio.sleep(min(route_wait - now, 2.0))
                    continue

                async with self._lock:
                    now = time.monotonic()
                    elapsed = now - self.last_refill
                    if elapsed > 0:
                        self.tokens = min(self.max_per_sec, self.tokens + elapsed * self.max_per_sec)
                        self.last_refill = now

                    if self.tokens >= 1.0:
                        self.tokens -= 1.0
                        return

                await asyncio.sleep(0.015)

    def update_from_headers(self, route_type, channel_id, headers):
        rem = headers.get("X-RateLimit-Remaining")
        reset_after = headers.get("X-RateLimit-Reset-After")
        if rem is not None and reset_after is not None:
            try:
                if int(rem) <= 0:
                    wait = float(reset_after) + random.uniform(0.2, 0.6)
                    self.route_pauses[(route_type, channel_id)] = time.monotonic() + wait
            except ValueError:
                pass

    def trigger_429(self, route_type, channel_id, retry_after, is_global=False):
        wait = float(retry_after) + random.uniform(0.5, 1.0)
        resume_at = time.monotonic() + wait
        if is_global:
            self.global_pause_until = max(self.global_pause_until, resume_at)
        else:
            key = (route_type, channel_id)
            self.route_pauses[key] = max(self.route_pauses.get(key, 0.0), resume_at)

limiter = RateLimiter(max_per_sec=45)

# ═══════════════════════════════════════════════
#             DATABASE (PERSISTENCE)
# ═══════════════════════════════════════════════
def init_db():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("PRAGMA journal_mode=WAL;")
    c.execute('''CREATE TABLE IF NOT EXISTS tasks (channel_id TEXT, task_type TEXT, target TEXT, PRIMARY KEY (channel_id, task_type))''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS autoreply (channel_id TEXT PRIMARY KEY, user_id TEXT, idx INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

def set_setting(key, value):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    if value is None:
        c.execute("DELETE FROM settings WHERE key = ?", (str(key),))
    else:
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (str(key), str(value)))
    conn.commit()
    conn.close()

def get_setting(key, default=None):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = ?", (str(key),))
    row = c.fetchone()
    conn.close()
    return row[0] if row else default

def save_task(channel_id, task_type, target):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO tasks (channel_id, task_type, target) VALUES (?, ?, ?)", (str(channel_id), task_type, target))
    conn.commit()
    conn.close()

def save_tasks_bulk(rows):
    if not rows: return
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.executemany("INSERT OR REPLACE INTO tasks (channel_id, task_type, target) VALUES (?, ?, ?)", rows)
    conn.commit()
    conn.close()

def remove_task(channel_id, task_type=None):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    if task_type:
        c.execute("DELETE FROM tasks WHERE channel_id = ? AND task_type = ?", (str(channel_id), task_type))
    else:
        c.execute("DELETE FROM tasks WHERE channel_id = ?", (str(channel_id),))
    conn.commit()
    conn.close()

def clear_all_tasks():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("DELETE FROM tasks")
    conn.commit()
    conn.close()

def get_all_tasks():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("SELECT channel_id, task_type, target FROM tasks")
    rows = c.fetchall()
    conn.close()
    return rows

def save_autoreply(channel_id, user_id, idx=0):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO autoreply (channel_id, user_id, idx) VALUES (?, ?, ?)", (str(channel_id), str(user_id), int(idx)))
    conn.commit()
    conn.close()

def update_autoreply_idx(channel_id, idx):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("UPDATE autoreply SET idx = ? WHERE channel_id = ?", (int(idx), str(channel_id)))
    conn.commit()
    conn.close()

def remove_autoreply(channel_id):
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("DELETE FROM autoreply WHERE channel_id = ?", (str(channel_id),))
    conn.commit()
    conn.close()

def clear_all_autoreply():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("DELETE FROM autoreply")
    conn.commit()
    conn.close()

def get_all_autoreply():
    conn = sqlite3.connect(DB_FILE, timeout=15)
    c = conn.cursor()
    c.execute("SELECT channel_id, user_id, idx FROM autoreply")
    rows = c.fetchall()
    conn.close()
    return rows

# ═══════════════════════════════════════════════
#             WORKERS (SPAM & NC)
# ═══════════════════════════════════════════════
def build_spam_text(target, emoji):
    line = f"{target} 𝗔𝗔𝗡𝗗 𝗞𝗔 𝗡𝗔 𝗚𝗔𝗔𝗡𝗗 𝗞𝗔 𝗚𝗬𝗔𝗡 𝗖𝗛𝗢𝗗𝗘 𝗕𝗥𝗠𝗛𝗔𝗡𝗗 𝗞𝗔 ({emoji})\n"
    return line * 9

def build_nc_text(target, emoji):
    text = f" 々 ~ 𝙭𝗥𝗘𝗫𝗜 𝗥𝗨𝗟𝗘𝗦 [ {target} ᴄʜᴇᴀᴩ ꜱʟᴀᴠᴇ ]  𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫𒐫//- {emoji}"
    return text[:100]

async def rename_gc_once(http_session, channel_id, new_name=STOP_LEAVE_GC_NAME):
    url = f"https://discord.com/api/v9/channels/{channel_id}"
    try:
        await limiter.acquire("nc", channel_id)
        async with http_session.patch(url, json={"name": new_name}) as r:
            limiter.update_from_headers("nc", channel_id, r.headers)
            if r.status == 429:
                body = await r.json(content_type=None)
                limiter.trigger_429("nc", channel_id, body.get("retry_after", 2.0), body.get("global", False))
    except Exception:
        pass

async def nc_worker(http_session, channel_id, target):
    url = f"https://discord.com/api/v9/channels/{channel_id}"
    while True: 
        try:
            await limiter.acquire("nc", channel_id)
            emoji = random.choice(EMOJIS)
            payload = {"name": build_nc_text(target, emoji)}
            async with http_session.patch(url, json=payload) as r:
                limiter.update_from_headers("nc", channel_id, r.headers)
                if r.status == 429:
                    body = await r.json(content_type=None)
                    limiter.trigger_429("nc", channel_id, body.get("retry_after", 1.5), body.get("global", False))
                elif r.status in (401, 404, 403):
                    await asyncio.sleep(10.0) 
                else:
                    await asyncio.sleep(random.uniform(0.10, 0.25))
        except asyncio.CancelledError:
            break 
        except (aiohttp.ClientError, asyncio.TimeoutError):
            await asyncio.sleep(0.35)
        except Exception:
            await asyncio.sleep(1.0)
            
    if channel_id in RUNNING_TASKS:
        RUNNING_TASKS[channel_id]["nc"] = None

async def spam_worker(http_session, channel_id, target):
    url = f"https://discord.com/api/v9/channels/{channel_id}/messages"
    while True:
        try:
            await limiter.acquire("spam", channel_id)
            emoji = random.choice(EMOJIS)
            payload = {"content": build_spam_text(target, emoji), "nonce": generate_nonce(), "tts": False}
            async with http_session.post(url, json=payload) as r:
                limiter.update_from_headers("spam", channel_id, r.headers)
                if r.status == 429:
                    body = await r.json(content_type=None)
                    limiter.trigger_429("spam", channel_id, body.get("retry_after", 2.0), body.get("global", False))
                elif r.status in (401, 404, 403):
                    await asyncio.sleep(10.0) 
                else:
                    await asyncio.sleep(random.uniform(0.04, 0.12))
        except asyncio.CancelledError:
            break
        except (aiohttp.ClientError, asyncio.TimeoutError):
            await asyncio.sleep(0.4)
        except Exception:
            await asyncio.sleep(1.0)

    if channel_id in RUNNING_TASKS:
        RUNNING_TASKS[channel_id]["spam"] = None

def start_worker(http_session, channel_id, task_type, target):
    cid = str(channel_id)
    if cid not in RUNNING_TASKS:
        RUNNING_TASKS[cid] = {"spam": None, "nc": None}

    existing = RUNNING_TASKS[cid][task_type]
    if existing and not existing.done():
        return

    if task_type == "spam":
        RUNNING_TASKS[cid]["spam"] = asyncio.create_task(spam_worker(http_session, cid, target))
    elif task_type == "nc":
        RUNNING_TASKS[cid]["nc"] = asyncio.create_task(nc_worker(http_session, cid, target))

def stop_channel_workers(channel_id):
    cid = str(channel_id)
    if cid in RUNNING_TASKS:
        for t in ("spam", "nc"):
            task = RUNNING_TASKS[cid].get(t)
            if task and not task.done():
                task.cancel()
        del RUNNING_TASKS[cid]

def stop_all_workers():
    for cid in list(RUNNING_TASKS.keys()):
        stop_channel_workers(cid)

async def apply_nc_to_all_gcs(http_session, target, persist=True):
    gcs = await get_all_gcs(http_session)
    if persist and gcs:
        chunk_size = 1000
        for i in range(0, len(gcs), chunk_size):
            chunk = gcs[i:i+chunk_size]
            save_tasks_bulk([(cid, "nc", target) for cid in chunk])
            await asyncio.sleep(0.1)
            
    for cid in gcs:
        start_worker(http_session, cid, "nc", target)
    return gcs

async def auto_coverage_watcher(http_session):
    while True:
        try:
            if AUTO_NC_TARGET or AUTO_SPAM_TARGET:
                gcs = await get_all_gcs(http_session)
                for cid in gcs:
                    if AUTO_NC_TARGET:
                        task = RUNNING_TASKS.get(cid, {}).get("nc")
                        if not task or task.done():
                            start_worker(http_session, cid, "nc", AUTO_NC_TARGET)
                    if AUTO_SPAM_TARGET:
                        task = RUNNING_TASKS.get(cid, {}).get("spam")
                        if not task or task.done():
                            start_worker(http_session, cid, "spam", AUTO_SPAM_TARGET)
        except Exception:
            pass
        await asyncio.sleep(4)

# ═══════════════════════════════════════════════
#             DISCORD COMMANDS & HELPERS
# ═══════════════════════════════════════════════
async def get_all_gcs(http_session):
    try:
        async with http_session.get("https://discord.com/api/v9/users/@me/channels") as r:
            if r.status == 200:
                channels = await r.json()
                return [str(c["id"]) for c in channels if c.get("type") == 3]
    except Exception:
        pass
    return []

async def send_reply(http_session, channel_id, text, reply_to_message_id=None):
    try:
        await limiter.acquire("reply", channel_id)
        payload = {"content": text, "nonce": generate_nonce(), "tts": False}
        if reply_to_message_id:
            payload["message_reference"] = {"message_id": str(reply_to_message_id), "fail_if_not_exists": False}
        async with http_session.post(f"https://discord.com/api/v9/channels/{channel_id}/messages", json=payload) as r:
            limiter.update_from_headers("reply", channel_id, r.headers)
            if r.status in (200, 201):
                data = await r.json()
                return str(data.get("id", ""))
    except Exception:
        pass
    return None

async def edit_message(http_session, channel_id, message_id, text):
    try:
        await limiter.acquire("reply", channel_id)
        payload = {"content": text}
        async with http_session.patch(f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}", json=payload) as r:
            limiter.update_from_headers("reply", channel_id, r.headers)
            return r.status in (200, 201)
    except Exception:
        pass
    return False

def extract_user_ids(args_text, msg):
    ids = []
    seen = set()
    for m in msg.get("mentions", []) or []:
        uid = str(m.get("id", "")).strip()
        if uid.isdigit() and uid != OWNER_ID and uid not in seen:
            seen.add(uid)
            ids.append(uid)
    for raw_id in re.findall(r"\b\d{15,22}\b", args_text):
        if raw_id != OWNER_ID and raw_id not in seen:
            seen.add(raw_id)
            ids.append(raw_id)
    return ids

def register_autoreply(channel_id, user_id, start_idx=0):
    cid = str(channel_id)
    uid = str(user_id)
    idx = start_idx % len(AUTO_REPLY_TEXTS)
    rotated = AUTO_REPLY_TEXTS[idx:] + AUTO_REPLY_TEXTS[:idx]
    AUTO_REPLY_TARGETS[cid] = {"user_id": uid, "cycle": cycle(rotated), "idx": idx}
    save_autoreply(cid, uid, idx)

async def handle_autoreply_message(http_session, msg):
    channel_id = str(msg.get("channel_id", ""))
    author_id = str(msg.get("author", {}).get("id", ""))
    msg_id = str(msg.get("id", ""))

    if author_id == OWNER_ID: return

    entry = AUTO_REPLY_TARGETS.get(channel_id)
    if not entry or entry["user_id"] != author_id: return

    text_to_send = next(entry["cycle"])
    next_idx = (entry["idx"] + 1) % len(AUTO_REPLY_TEXTS)
    entry["idx"] = next_idx
    update_autoreply_idx(channel_id, next_idx)
    await send_reply(http_session, channel_id, text_to_send, reply_to_message_id=msg_id)

async def create_single_gc(http_session, recipients):
    url = "https://discord.com/api/v9/users/@me/channels"
    try:
        await limiter.acquire("gc_create", "global")
        async with http_session.post(url, json={"recipients": recipients}) as r:
            limiter.update_from_headers("gc_create", "global", r.headers)
            if r.status == 429:
                body = await r.json(content_type=None)
                limiter.trigger_429("gc_create", "global", body.get("retry_after", 2.0), body.get("global", False))
                return None
            if r.status in (200, 201):
                data = await r.json()
                return str(data.get("id", ""))
    except Exception:
        pass
    return None

def build_gcmaker_status(recipients_display, created, total, gc_msg):
    msg_line = f"Gc send msg - `{gc_msg}`" if gc_msg else "Gc send msg - (none set)"
    return f"🌪️ **Gc maker started** with {recipients_display}\n\n**Total number of gc created** - `{created}/{total}`\n{msg_line}"

async def process_command(http_session, msg):
    global GC_MAKER_RUNNING, GC_MAKER_STOP, AUTO_NC_TARGET, AUTO_SPAM_TARGET

    content = msg.get("content", "").strip()
    author_id = str(msg.get("author", {}).get("id", ""))
    channel_id = str(msg.get("channel_id", ""))
    msg_id = str(msg.get("id", ""))

    await handle_autoreply_message(http_session, msg)

    if author_id != OWNER_ID:
        first_token = content.split()[0].lower() if content else ""
        if first_token.startswith(PREFIX.lower()):
            await send_reply(http_session, channel_id, "stfu nga u cant control the god r͎e͎x͎i͎", reply_to_message_id=msg_id)
        return

    if not content.startswith(PREFIX): return

    parts = content[len(PREFIX):].strip().split(maxsplit=1)
    if not parts: return
    cmd = parts[0].lower()
    args = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "help":
        help_txt = (
            "⚡ **REXI SELFBOT** ⚡\n\n"
            "`xspam <target>` — Spams here.\n"
            "`xspam <target> all` — Spams all GCs.\n"
            "`xspam <target> auto` — Auto-spam every GC continuously.\n"
            "`xnc <target>` — NC here.\n"
            "`xnc <target> all` — NC all GCs.\n"
            "`xnc <target> auto` — Auto-NC every GC continuously.\n"
            "`xautoreply <@user>` / `xautoreply stop` — Auto-replies.\n"
            "`xgcmaker <num> [@users]` — Creates GCs.\n"
            "`xstopgc` — Stops GC maker.\n"
            "`xgcmsg <msg>` — Sets GC maker message.\n"
            "`xstop` — Stops this GC.\n"
            "`xstopall` — Stops everything.\n"
            "`xping` — Latency.\n"
            "`xleave` / `xleave all` — Leaves GC(s).\n"
            "`xgameover` — Gameover to all GCs."
        )
        await send_reply(http_session, channel_id, help_txt)

    elif cmd == "autoreply":
        if not args:
            return await send_reply(http_session, channel_id, "❌ Usage: `xautoreply <@user>` or `xautoreply stop`")
        if args.lower() == "stop":
            AUTO_REPLY_TARGETS.pop(channel_id, None)
            remove_autoreply(channel_id)
            return await send_reply(http_session, channel_id, "🛑 Auto-reply stopped.")
        target_ids = extract_user_ids(args, msg)
        if not target_ids:
            return await send_reply(http_session, channel_id, "❌ Mention or pass a valid user ID.")
        target_uid = target_ids[0]
        register_autoreply(channel_id, target_uid, start_idx=0)
        await send_reply(http_session, channel_id, f"🔁 Auto-reply enabled for <@{target_uid}>.")

    elif cmd == "ping":
        start = time.monotonic()
        async with http_session.get("https://discord.com/api/v9/users/@me"): pass
        ms = int((time.monotonic() - start) * 1000)
        await send_reply(http_session, channel_id, f"⚡ **Pong!** `{ms}ms`")

    elif cmd == "gcmsg":
        if not args:
            current_msg = get_setting("gc_msg")
            if current_msg: await send_reply(http_session, channel_id, f"💌 Current GC message: `{current_msg}`")
            else: await send_reply(http_session, channel_id, "❌ Usage: `xgcmsg <msg>`")
            return
        set_setting("gc_msg", args)
        await send_reply(http_session, channel_id, f"✅ GC maker message set: `{args}`")

    elif cmd == "stopgc":
        if not GC_MAKER_RUNNING: return await send_reply(http_session, channel_id, "❌ No GC maker running.")
        GC_MAKER_STOP = True
        await send_reply(http_session, channel_id, "🛑 **GC maker stopping...**")

    elif cmd == "gcmaker":
        subparts = args.split(maxsplit=1)
        if not subparts or not subparts[0].isdigit():
            return await send_reply(http_session, channel_id, "❌ Usage: `xgcmaker <num> (@users)`")
        count = int(subparts[0])
        rest = subparts[1] if len(subparts) > 1 else ""
        recipients = extract_user_ids(rest, msg)
        if count <= 0: return await send_reply(http_session, channel_id, "❌ Minimum 1 GC.")
        if not recipients: return await send_reply(http_session, channel_id, "❌ Mention at least 1 user.")
        if GC_MAKER_RUNNING: return await send_reply(http_session, channel_id, "❌ GC maker already running.")

        GC_MAKER_RUNNING = True
        GC_MAKER_STOP = False
        gc_msg = get_setting("gc_msg")
        created_count = 0
        recip_display = " ".join(f"<@{uid}>" for uid in recipients)
        status_text = build_gcmaker_status(recip_display, 0, count, gc_msg)
        status_msg_id = await send_reply(http_session, channel_id, status_text)

        for _ in range(count):
            if GC_MAKER_STOP: break
            new_cid = await create_single_gc(http_session, recipients)
            if not new_cid:
                await asyncio.sleep(random.uniform(0.6, 1.2))
                new_cid = await create_single_gc(http_session, recipients)
                if not new_cid: continue

            created_count += 1
            await rename_gc_once(http_session, new_cid, GC_MAKER_RENAME)
            if gc_msg: await send_reply(http_session, new_cid, gc_msg)
            if status_msg_id:
                await edit_message(http_session, channel_id, status_msg_id, build_gcmaker_status(recip_display, created_count, count, gc_msg))

            if AUTO_NC_TARGET:
                save_task(new_cid, "nc", AUTO_NC_TARGET)
                start_worker(http_session, new_cid, "nc", AUTO_NC_TARGET)
            if AUTO_SPAM_TARGET:
                save_task(new_cid, "spam", AUTO_SPAM_TARGET)
                start_worker(http_session, new_cid, "spam", AUTO_SPAM_TARGET)

            await asyncio.sleep(random.uniform(0.18, 0.38))

        GC_MAKER_RUNNING = False
        was_stopped = GC_MAKER_STOP
        GC_MAKER_STOP = False
        final_text = build_gcmaker_status(recip_display, created_count, count, gc_msg)
        final_text += "\n\n🛑 **Stopped early.**" if was_stopped else f"\n\n✅ **Finished** — `{created_count}/{count}`."
        if status_msg_id: await edit_message(http_session, channel_id, status_msg_id, final_text)
        else: await send_reply(http_session, channel_id, final_text)

    elif cmd == "spam":
        is_all = args.lower().endswith(" all")
        is_auto = args.lower().endswith(" auto")
        target = args[:-4].strip() if is_all else (args[:-5].strip() if is_auto else args)
        if not target: return await send_reply(http_session, channel_id, "❌ Usage: `xspam <target> [all|auto]`")

        if is_auto:
            AUTO_SPAM_TARGET = target
            set_setting("auto_spam_target", target)
            gcs = await get_all_gcs(http_session)
            save_tasks_bulk([(cid, "spam", target) for cid in gcs])
            for cid in gcs: start_worker(http_session, cid, "spam", target)
            return await send_reply(http_session, channel_id, f"🔥 **Auto-spam ON** — `{target}` on {len(gcs)} GCs continuously.")

        if is_all:
            gcs = await get_all_gcs(http_session)
            save_tasks_bulk([(cid, "spam", target) for cid in gcs])
            for cid in gcs: start_worker(http_session, cid, "spam", target)
            await send_reply(http_session, channel_id, f"🔥 Spamming `{target}` in ALL {len(gcs)} GCs.")
        else:
            save_task(channel_id, "spam", target)
            start_worker(http_session, channel_id, "spam", target)
            await send_reply(http_session, channel_id, f"🔥 Spamming `{target}` here.")

    elif cmd == "nc":
        is_all = args.lower().endswith(" all")
        is_auto = args.lower().endswith(" auto")
        target = args[:-4].strip() if is_all else (args[:-5].strip() if is_auto else args)
        if not target: return await send_reply(http_session, channel_id, "❌ Usage: `xnc <target> [all|auto]`")

        if is_auto:
            AUTO_NC_TARGET = target
            set_setting("auto_nc_target", target)
            gcs = await apply_nc_to_all_gcs(http_session, target, persist=True)
            return await send_reply(http_session, channel_id, f"🔄 **Auto-NC ON** — `{target}` on ALL {len(gcs)} GCs continuously.")

        if is_all:
            gcs = await apply_nc_to_all_gcs(http_session, target, persist=True)
            await send_reply(http_session, channel_id, f"🔄 NC `{target}` in ALL {len(gcs)} GCs.")
        else:
            save_task(channel_id, "nc", target)
            start_worker(http_session, channel_id, "nc", target)
            await send_reply(http_session, channel_id, f"🔄 NC `{target}` here.")

    elif cmd == "stop":
        remove_task(channel_id)
        stop_channel_workers(channel_id)
        AUTO_REPLY_TARGETS.pop(channel_id, None)
        remove_autoreply(channel_id)
        await rename_gc_once(http_session, channel_id)
        await send_reply(http_session, channel_id, "🛑 Stopped all tasks in this GC.")

    elif cmd == "stopall":
        AUTO_NC_TARGET = None
        AUTO_SPAM_TARGET = None
        set_setting("auto_nc_target", None)
        set_setting("auto_spam_target", None)
        GC_MAKER_STOP = True
        AUTO_REPLY_TARGETS.clear()
        clear_all_autoreply()
        active_cids = set(cid for cid, _, _ in get_all_tasks()) | set(RUNNING_TASKS.keys())
        clear_all_tasks()
        stop_all_workers()
        for cid in active_cids: await rename_gc_once(http_session, cid)
        await send_reply(http_session, channel_id, "🛑 **GLOBAL STOP** — Everything stopped.")

    elif cmd == "leave":
        msg_txt = "khel khatam 💀 https://klipy.com/gifs/game-over-79"
        if args.lower() == "all":
            gcs = await get_all_gcs(http_session)
            await send_reply(http_session, channel_id, f"👋 Leaving all {len(gcs)} GCs...")
            clear_all_tasks()
            stop_all_workers()
            AUTO_REPLY_TARGETS.clear()
            clear_all_autoreply()
            AUTO_NC_TARGET = None
            AUTO_SPAM_TARGET = None
            set_setting("auto_nc_target", None)
            set_setting("auto_spam_target", None)
            for cid in gcs:
                await rename_gc_once(http_session, cid)
                await send_reply(http_session, cid, msg_txt)
                await asyncio.sleep(0.35)
                await limiter.acquire("leave", cid)
                async with http_session.delete(f"https://discord.com/api/v9/channels/{cid}"): pass
        else:
            remove_task(channel_id)
            stop_channel_workers(channel_id)
            AUTO_REPLY_TARGETS.pop(channel_id, None)
            remove_autoreply(channel_id)
            await rename_gc_once(http_session, channel_id)
            await send_reply(http_session, channel_id, msg_txt)
            await asyncio.sleep(0.35)
            await limiter.acquire("leave", channel_id)
            async with http_session.delete(f"https://discord.com/api/v9/channels/{channel_id}"): pass

    elif cmd == "gameover":
        gif_url = "https://klipy.com/gifs/kirby-kirby-64-2"
        gcs = await get_all_gcs(http_session)
        await send_reply(http_session, channel_id, f"💀 Game Over → Sending to ALL {len(gcs)} GCs...")
        
        async def go_one(cid):
            try:
                await rename_gc_once(http_session, cid, GAMEOVER_GC_NAME)
                await send_reply(http_session, cid, gif_url)
            except Exception:
                pass

        for cid in gcs:
            asyncio.create_task(go_one(cid))

# ═══════════════════════════════════════════════
#        GATEWAY LOOP (24/7 AUTO-RESUME)
# ═══════════════════════════════════════════════
async def gateway_loop(http_session):
    global AUTO_NC_TARGET, AUTO_SPAM_TARGET
    session_id = None
    resume_gateway_url = "wss://gateway.discord.gg/?v=9&encoding=json"
    seq = None
    resumed_tasks = False

    while True:
        hb_task = None
        try:
            async with http_session.ws_connect(resume_gateway_url, heartbeat=None, max_msg_size=0) as ws:
                async for raw_msg in ws:
                    if raw_msg.type != aiohttp.WSMsgType.TEXT: continue
                    data = json.loads(raw_msg.data)
                    op = data.get("op")
                    s = data.get("s")
                    if s is not None: seq = s

                    if op == 10:
                        interval = data["d"]["heartbeat_interval"] / 1000.0
                        async def heartbeat():
                            await asyncio.sleep(interval * random.uniform(0.1, 0.9))
                            while True:
                                await ws.send_json({"op": 1, "d": seq})
                                await asyncio.sleep(interval)
                        if hb_task: hb_task.cancel()
                        hb_task = asyncio.create_task(heartbeat())

                        if session_id and seq is not None:
                            await ws.send_json({"op": 6, "d": {"token": TOKEN, "session_id": session_id, "seq": seq}})
                        else:
                            # FIXED: Using get_super_props() instead of _SUPER_PROPS_DICT
                            await ws.send_json({
                                "op": 2,
                                "d": {"token": TOKEN, "capabilities": 30717, "properties": get_super_props(), "presence": build_presence_payload(), "compress": False}
                            })

                    elif op == 7: break

                    elif op == 9:
                        if not bool(data.get("d")):
                            session_id = None
                            seq = None
                            resume_gateway_url = "wss://gateway.discord.gg/?v=9&encoding=json"
                        await asyncio.sleep(random.uniform(1.5, 4.0))
                        break

                    elif op == 0:
                        event = data.get("t")
                        d = data.get("d", {})

                        if event == "READY":
                            session_id = d.get("session_id")
                            resume_gateway_url = d.get("resume_gateway_url", resume_gateway_url)
                            if "?" not in resume_gateway_url: resume_gateway_url += "/?v=9&encoding=json"
                            await ws.send_json({"op": 3, "d": build_presence_payload()})
                            print("[+] Connected to Discord Gateway.")

                            if not resumed_tasks:
                                resumed_tasks = True
                                AUTO_NC_TARGET = get_setting("auto_nc_target")
                                AUTO_SPAM_TARGET = get_setting("auto_spam_target")
                                tasks = get_all_tasks()
                                if tasks:
                                    print(f"[+] Resuming {len(tasks)} tasks...")
                                    for cid, task_type, target in tasks:
                                        start_worker(http_session, cid, task_type, target)
                                autoreply_rows = get_all_autoreply()
                                for cid, uid, idx in autoreply_rows:
                                    register_autoreply(cid, uid, start_idx=idx)
                                if AUTO_NC_TARGET:
                                    await apply_nc_to_all_gcs(http_session, AUTO_NC_TARGET, persist=True)

                        elif event == "RESUMED":
                            await ws.send_json({"op": 3, "d": build_presence_payload()})
                            print("[+] Gateway session resumed.")

                        elif event == "MESSAGE_CREATE":
                            asyncio.create_task(process_command(http_session, d))

                        elif event in ("CHANNEL_CREATE", "CHANNEL_UPDATE"):
                            if d.get("type") == 3:
                                new_cid = str(d.get("id", ""))
                                if new_cid:
                                    if AUTO_NC_TARGET:
                                        save_task(new_cid, "nc", AUTO_NC_TARGET)
                                        start_worker(http_session, new_cid, "nc", AUTO_NC_TARGET)
                                    if AUTO_SPAM_TARGET:
                                        save_task(new_cid, "spam", AUTO_SPAM_TARGET)
                                        start_worker(http_session, new_cid, "spam", AUTO_SPAM_TARGET)

        except Exception as e:
            print(f"[!] Gateway dropped: {e}. Reconnecting in 3s...")
        finally:
            if hb_task: hb_task.cancel()

        await asyncio.sleep(3)

# ═══════════════════════════════════════════════
#             STARTUP & SIGNAL HANDLING
# ═══════════════════════════════════════════════
def signal_handler(sig, frame):
    print("\n[!] Ctrl+C Detected. Forcefully shutting down...")
    os._exit(0)

signal.signal(signal.SIGINT, signal_handler)

async def main():
    print("[+] REXI DC SELFBOT BOOTING...")
    init_db()
    connector = aiohttp.TCPConnector(limit=0, ttl_dns_cache=300, enable_cleanup_closed=True, force_close=False)
    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(headers=get_headers(), connector=connector, timeout=timeout) as http_session:
        # Token Checker
        print("[+] Validating Token...")
        async with http_session.get("https://discord.com/api/v9/users/@me") as r:
            if r.status == 401:
                print("❌ ERROR: Token is invalid or expired. Please provide a fresh token.")
                return
            elif r.status == 200:
                print("[+] Token is valid. Starting Gateway...")
            else:
                print(f"⚠️ Unknown status: {r.status}. Proceeding anyway...")

        asyncio.create_task(auto_coverage_watcher(http_session))
        await gateway_loop(http_session)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        signal_handler(None, None)
