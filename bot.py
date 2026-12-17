#!/usr/bin/env python3
"""
PRIME GOD - Guest Account Generator (Telegram Bot version)

Original GEN.py (Termux/CLI) theke modify kora:
- /start dile BD / IND region button ashe
- Count button ba number likhe select kora jay
- Progress Telegram message-e live update hoy
- Result text + .txt file hishebe pathano hoy
- Sudhu ALLOWED_USER_IDS-e thaka user-ra generate korte parbe (private bot)

Run:
    pip install -r requirements.txt
    # .env file-e BOT_TOKEN ar ALLOWED_USER_IDS boshao (README dekho)
    python bot.py

Note: Bot-ta Telegram-er vitore nije nije chole na. bot.py jekhane run
korba (Termux / PC / VPS) sei jayga online thaklei bot reply dibe.
"""

import hashlib
import hmac
import html
import io
import json
import os
import random
import string
import threading
import time
from datetime import datetime

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
GUEST_JSON_FILE = os.path.join(CURRENT_DIR, "guest_accounts.json")
GUEST_TXT_FILE = os.path.join(CURRENT_DIR, "guest_accounts.txt")

# --- Original GEN.py theke neya settings -----------------------------------
APP_ID = 100067
CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
REGISTER_ENDPOINT = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
TOKEN_ENDPOINT = "https://100067.connect.garena.com/oauth/guest/token/grant"

CLIENT_AGENTS = [
    "GarenaMSDK/4.0.42(KB2003 ;Android 13;en;HK;app 2.130.1 2019118332;)",
    "GarenaMSDK/4.0.42(SM-G998B ;Android 14;en;IN;app 2.131.0 2019118527;)",
    "GarenaMSDK/4.0.42(CPH2095 ;Android 12;en;ID;app 2.129.1 2019118142;)",
    "GarenaMSDK/4.0.42(Redmi 2404ARN45A ;Android 13;en;IN;app 2.132.0 2019118721;)",
]

REGIONS = {"BD": "🇧🇩 Bangladesh (BD)", "IND": "🇮🇳 India (IND)"}


# --- Config (.env file ba environment variable theke) ----------------------
def load_dotenv(path=os.path.join(CURRENT_DIR, ".env")):
    """Chhoto .env loader, jate extra library na lage."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv()

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ALLOWED_USER_IDS = {
    int(x) for x in os.environ.get("ALLOWED_USER_IDS", "").replace(" ", "").split(",")
    if x.isdigit()
}
# Ekbare beshi generate korle Telegram edit/timeout problem hoy, tai cap.
MAX_ACCOUNTS = max(1, min(50, int(os.environ.get("MAX_ACCOUNTS", "20") or 20)))


# --- Original generator logic (CLI print chara) ----------------------------
def build_password(region: str) -> str:
    pool = string.ascii_uppercase + string.digits
    p1 = "".join(random.choice(pool) for _ in range(5))
    p2 = "".join(random.choice(pool) for _ in range(5))
    return f"ZX_{region}_{p1}_{p2}"


def create_signature(body: str) -> str:
    return hmac.new(
        CLIENT_SECRET.encode("utf-8"), body.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def request_guest_uid(sess: requests.Session, password: str, agent: str) -> str:
    payload = {"app_id": APP_ID, "client_type": 2, "password": password, "source": 2}
    body = json.dumps(payload, separators=(",", ":"))
    headers = {
        "User-Agent": agent,
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
        "Authorization": f"Signature {create_signature(body)}",
    }
    res = sess.post(REGISTER_ENDPOINT, data=body, headers=headers, timeout=15)
    res.raise_for_status()
    data = res.json()
    if data.get("code") != 0 or not isinstance(data.get("data"), dict) or "uid" not in data["data"]:
        raise RuntimeError(f"Register failed: {data}")
    return str(data["data"]["uid"])


def request_guest_auth(sess: requests.Session, uid: str, password: str, agent: str) -> dict:
    form = {
        "uid": str(uid),
        "password": password,
        "response_type": "token",
        "client_type": "2",
        "client_secret": CLIENT_SECRET,
        "client_id": str(APP_ID),
    }
    headers = {
        "User-Agent": agent,
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive",
    }
    res = sess.post(TOKEN_ENDPOINT, data=form, headers=headers, timeout=20)
    res.raise_for_status()
    data = res.json()
    return {
        "open_id": str(data.get("open_id") or ""),
        "access_token": str(data.get("access_token") or ""),
    }


_persist_lock = threading.Lock()


def persist_account(entry: dict):
    with _persist_lock:
        records = []
        if os.path.exists(GUEST_JSON_FILE):
            try:
                with open(GUEST_JSON_FILE, encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, list):
                        records = loaded
            except Exception:
                records = []

        if not any(str(item.get("uid")) == str(entry["uid"]) for item in records):
            records.append(entry)
            with open(GUEST_JSON_FILE, "w", encoding="utf-8") as f:
                json.dump(records, f, indent=2, ensure_ascii=False)

        with open(GUEST_TXT_FILE, "a", encoding="utf-8") as tf:
            tf.write(f"{entry['uid']}:{entry['password']}\n")


# --- Telegram Bot API (sudhu requests diye, extra library lagbe na) -------
class Telegram:
    def __init__(self, token: str):
        self.base = f"https://api.telegram.org/bot{token}"
        self.sess = requests.Session()

    def call(self, method: str, **params):
        res = self.sess.post(f"{self.base}/{method}", json=params, timeout=65)
        data = res.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method} failed: {data}")
        return data.get("result")

    def send(self, chat_id, text, keyboard=None):
        params = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        return self.call("sendMessage", **params)

    def edit(self, chat_id, message_id, text, keyboard=None):
        params = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        }
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        try:
            return self.call("editMessageText", **params)
        except Exception:
            # Message unchanged hole Telegram error dey, seta ignore koro.
            return None

    def answer_callback(self, callback_id, text=""):
        try:
            self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)
        except Exception:
            pass

    def send_document(self, chat_id, filename: str, content: bytes, caption: str = ""):
        res = self.sess.post(
            f"{self.base}/sendDocument",
            data={"chat_id": chat_id, "caption": caption},
            files={"document": (filename, io.BytesIO(content))},
            timeout=60,
        )
        data = res.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram sendDocument failed: {data}")
        return data.get("result")


# --- Bot state --------------------------------------------------------------
# user_id -> {"region": str|None, "awaiting_count": bool,
#             "running": bool, "cancel": bool}
STATE = {}
STATE_LOCK = threading.Lock()


def state_for(user_id: int) -> dict:
    with STATE_LOCK:
        return STATE.setdefault(
            user_id,
            {"region": None, "awaiting_count": False, "running": False, "cancel": False},
        )


def is_allowed(user_id: int) -> bool:
    return user_id in ALLOWED_USER_IDS


def region_keyboard():
    return [
        [{"text": REGIONS["BD"], "callback_data": "region:BD"}],
        [{"text": REGIONS["IND"], "callback_data": "region:IND"}],
    ]


def count_keyboard():
    return [
        [
            {"text": "1 ta", "callback_data": "count:1"},
            {"text": "5 ta", "callback_data": "count:5"},
            {"text": "10 ta", "callback_data": "count:10"},
            {"text": f"{MAX_ACCOUNTS} ta", "callback_data": f"count:{MAX_ACCOUNTS}"},
        ],
        [{"text": "⬅️ Region change", "callback_data": "menu"}],
    ]


WELCOME = (
    "👑 <b>PRIME GOD</b>\n"
    "Guest Account Generator\n\n"
    "Region select koro:"
)

HELP = (
    "👑 <b>PRIME GOD — Help</b>\n\n"
    "/start — Region select kore generate shuru\n"
    "/gen — Same, generate menu\n"
    "/cancel — Cholti generation bondho\n"
    "/id — Tomar Telegram user ID\n"
    "/help — Ei help\n\n"
    f"Ekbare max <b>{MAX_ACCOUNTS}</b> ta account generate kora jabe."
)


def deny(tg: Telegram, chat_id, user_id):
    tg.send(
        chat_id,
        "🔒 Ei bot private, tumi allowed list-e nai.\n\n"
        f"Tomar Telegram ID: <code>{user_id}</code>\n\n"
        "Bot owner hole <code>.env</code> file-e ei ID ta boshao:\n"
        f"<code>ALLOWED_USER_IDS={user_id}</code>\n"
        "Tarpor bot restart koro.",
    )


def run_generation(tg: Telegram, chat_id, user_id, region: str, count: int):
    """Alada thread-e chole, jate bot onno message-e reply dite pare."""
    st = state_for(user_id)
    st["running"] = True
    st["cancel"] = False
    st["awaiting_count"] = False

    progress = tg.send(
        chat_id,
        f"⏳ <b>{REGIONS[region]}</b> — {count} ta account generate hocche...\n"
        "Bondho korte /cancel dao.",
    )
    progress_id = progress["message_id"]

    sess = requests.Session()
    sess.verify = False
    created, failed = [], 0
    started = time.time()

    try:
        for idx in range(1, count + 1):
            if st["cancel"]:
                break
            agent = random.choice(CLIENT_AGENTS)
            password = build_password(region)
            try:
                uid = request_guest_uid(sess, password, agent)
                auth = request_guest_auth(sess, uid, password, agent)
                entry = {
                    "uid": uid,
                    "password": password,
                    "region": region,
                    "open_id": auth["open_id"],
                    "access_token": auth["access_token"],
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                persist_account(entry)
                created.append(entry)
                status = f"✅ {uid}"
            except Exception as err:  # ekta fail holeo baki gula cholbe
                failed += 1
                status = f"❌ {html.escape(str(err)[:60])}"

            done = int(10 * idx / count)
            bar = "▰" * done + "▱" * (10 - done)
            tg.edit(
                chat_id,
                progress_id,
                f"⏳ <b>{REGIONS[region]}</b>\n{bar} {idx}/{count}\n{status}",
            )
            if idx < count and not st["cancel"]:
                time.sleep(random.uniform(1.0, 1.6))
    finally:
        sess.close()
        st["running"] = False

    elapsed = time.time() - started
    cancelled = " (cancel kora hoise)" if st["cancel"] else ""
    tg.edit(
        chat_id,
        progress_id,
        f"🏁 <b>Done{cancelled}</b>\n"
        f"Region: {REGIONS[region]}\n"
        f"Created: <b>{len(created)}/{count}</b>"
        + (f"  •  Failed: {failed}" if failed else "")
        + f"\nTime: {elapsed:.1f}s",
    )

    if created:
        lines = [f"{e['uid']}:{e['password']}" for e in created]
        # Copy korar subidhar jonno code block-e, lomba hole vag kore pathai.
        chunk = ""
        for line in lines:
            if len(chunk) + len(line) > 3500:
                tg.send(chat_id, f"<code>{html.escape(chunk)}</code>")
                chunk = ""
            chunk += line + "\n"
        if chunk:
            tg.send(chat_id, f"<code>{html.escape(chunk.rstrip())}</code>")

        filename = f"guest_{region}_{datetime.now():%Y%m%d_%H%M%S}.txt"
        tg.send_document(
            chat_id,
            filename,
            ("\n".join(lines) + "\n").encode(),
            caption=f"{len(created)} ta {region} guest account (uid:password)",
        )

    tg.send(chat_id, "Abar generate korte region select koro:", region_keyboard())


def start_generation(tg, chat_id, user_id, count: int):
    st = state_for(user_id)
    if st["running"]:
        tg.send(chat_id, "⏳ Ekta generation already cholche. Shesh hote dao ba /cancel dao.")
        return
    if not st["region"]:
        tg.send(chat_id, WELCOME, region_keyboard())
        return
    if not 1 <= count <= MAX_ACCOUNTS:
        tg.send(chat_id, f"⚠️ 1 theke {MAX_ACCOUNTS} er moddhe number dao.")
        return
    threading.Thread(
        target=run_generation,
        args=(tg, chat_id, user_id, st["region"], count),
        daemon=True,
    ).start()


def handle_message(tg: Telegram, msg: dict):
    chat_id = msg["chat"]["id"]
    user_id = msg["from"]["id"]
    text = (msg.get("text") or "").strip()
    st = state_for(user_id)

    if text.startswith("/id"):
        tg.send(chat_id, f"Tomar Telegram ID: <code>{user_id}</code>")
        return

    if not is_allowed(user_id):
        deny(tg, chat_id, user_id)
        return

    if text.startswith(("/start", "/gen")):
        st["awaiting_count"] = False
        tg.send(chat_id, WELCOME, region_keyboard())
    elif text.startswith("/help"):
        tg.send(chat_id, HELP)
    elif text.startswith("/cancel"):
        if st["running"]:
            st["cancel"] = True
            tg.send(chat_id, "🛑 Cancel kora hocche, cholti account-ta shesh holei theme jabe.")
        else:
            tg.send(chat_id, "Ekhon kichu cholche na.")
    elif st["awaiting_count"] and text.isdigit():
        start_generation(tg, chat_id, user_id, int(text))
    elif text.isdigit() and st["region"]:
        start_generation(tg, chat_id, user_id, int(text))
    else:
        tg.send(chat_id, WELCOME, region_keyboard())


def handle_callback(tg: Telegram, cb: dict):
    chat_id = cb["message"]["chat"]["id"]
    message_id = cb["message"]["message_id"]
    user_id = cb["from"]["id"]
    data = cb.get("data") or ""
    st = state_for(user_id)

    tg.answer_callback(cb["id"])

    if not is_allowed(user_id):
        deny(tg, chat_id, user_id)
        return

    if data == "menu":
        st["awaiting_count"] = False
        tg.edit(chat_id, message_id, WELCOME, region_keyboard())
    elif data.startswith("region:"):
        region = data.split(":", 1)[1]
        if region not in REGIONS:
            return
        st["region"] = region
        st["awaiting_count"] = True
        tg.edit(
            chat_id,
            message_id,
            f"{REGIONS[region]} select hoise.\n\n"
            f"Koyta account lagbe? Button chap dao, ba 1-{MAX_ACCOUNTS} "
            "er moddhe number likhe pathao.",
            count_keyboard(),
        )
    elif data.startswith("count:"):
        start_generation(tg, chat_id, user_id, int(data.split(":", 1)[1]))


def main():
    if not BOT_TOKEN:
        print(
            "BOT_TOKEN paoa jay nai.\n"
            "1) Telegram-e @BotFather theke bot baniye token nao\n"
            "2) .env.example copy kore .env banao, sekhane BOT_TOKEN boshao\n"
            "3) Abar run koro: python bot.py"
        )
        return
    if not ALLOWED_USER_IDS:
        print(
            "WARNING: ALLOWED_USER_IDS khali. Bot cholbe, kintu keu generate "
            "korte parbe na.\nBot-e /id pathiye nijer ID nao, .env-e boshao, "
            "tarpor restart koro."
        )

    tg = Telegram(BOT_TOKEN)
    me = tg.call("getMe")
    tg.call("deleteWebhook")  # polling-er jonno webhook off thakte hobe
    print(f"Bot cholche: @{me.get('username')}  |  Allowed IDs: {sorted(ALLOWED_USER_IDS)}")
    print("Bondho korte Ctrl+C")

    offset = None
    while True:
        try:
            updates = tg.call(
                "getUpdates",
                offset=offset,
                timeout=50,
                allowed_updates=["message", "callback_query"],
            )
        except Exception as err:
            print(f"getUpdates error: {err} — 5s por abar try korchi")
            time.sleep(5)
            continue

        for update in updates or []:
            offset = update["update_id"] + 1
            try:
                if "message" in update:
                    handle_message(tg, update["message"])
                elif "callback_query" in update:
                    handle_callback(tg, update["callback_query"])
            except Exception as err:
                print(f"Update handle error: {err}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBot bondho hoise.")
