"""Void AI Studios · Tools directory + AIwood API (voidai.studio/api/...).

People sign up (email + password with a verification link, or Google), submit their AI tools, and an
admin approves them before they appear on voidai.studio/tools.html.

Standard library only (Pillow optional, for logo resizing). One process, SQLite, behind Caddy:
    VT_DATA=/var/lib/voidtools python3 app.py          # listens on 127.0.0.1:8810
Settings come from environment variables (see voidtools.env.example).
"""
import base64
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import smtplib
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------------------------------------------------------- settings
E = os.environ.get
DATA = E("VT_DATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
SITE = E("VT_SITE_URL", "https://voidai.studio").rstrip("/")
HOST, PORT = E("VT_HOST", "127.0.0.1"), int(E("VT_PORT", "8810"))
ADMINS = {x.strip().lower() for x in E("VT_ADMIN_EMAILS", "voidai.studio@gmail.com").split(",") if x.strip()}
NOTIFY = E("VT_NOTIFY_EMAIL", "voidai.studio@gmail.com")
SMTP_HOST, SMTP_PORT = E("VT_SMTP_HOST", ""), int(E("VT_SMTP_PORT", "587"))
SMTP_USER, SMTP_PASS = E("VT_SMTP_USER", ""), E("VT_SMTP_PASS", "")
MAIL_FROM = E("VT_MAIL_FROM", SMTP_USER or "voidai.studio@gmail.com")
G_ID, G_SECRET = E("VT_GOOGLE_CLIENT_ID", ""), E("VT_GOOGLE_CLIENT_SECRET", "")
SECURE_COOKIE = E("VT_INSECURE_COOKIES", "") != "1"   # only for local testing over http
SESSION_DAYS = 30
MAX_PENDING = 5
CATEGORIES = ["Video", "Image & Design", "Writing", "Audio & Voice", "Coding", "Productivity",
              "Marketing", "Education", "Research", "Other"]
PRICING = ["Free", "Freemium", "Paid", "Open source"]
LOGOS = os.path.join(DATA, "logos")
OUTBOX = os.path.join(DATA, "outbox")
os.makedirs(LOGOS, exist_ok=True)

try:
    from PIL import Image  # optional
except Exception:
    Image = None


def now():
    return int(time.time())


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- database
_local = threading.local()
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT, pw_hash TEXT, google_sub TEXT UNIQUE,
  verified_at INTEGER, banned INTEGER DEFAULT 0, created_at INTEGER, last_login INTEGER);
CREATE TABLE IF NOT EXISTS tokens(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, kind TEXT NOT NULL, token_hash TEXT UNIQUE NOT NULL,
  expires INTEGER NOT NULL, used INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created INTEGER, expires INTEGER, ip TEXT);
CREATE TABLE IF NOT EXISTS tools(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, user_id INTEGER, name TEXT NOT NULL, url TEXT NOT NULL,
  tagline TEXT NOT NULL, description TEXT, category TEXT, pricing TEXT, logo TEXT,
  status TEXT NOT NULL DEFAULT 'pending', reject_reason TEXT, featured INTEGER DEFAULT 0,
  created_at INTEGER, updated_at INTEGER, approved_at INTEGER);
CREATE INDEX IF NOT EXISTS tools_status ON tools(status, featured, approved_at);
CREATE INDEX IF NOT EXISTS tools_user ON tools(user_id);
"""
SEED = [
    ("VoidConvert", "https://convert.voidai.studio", "Free file converter: PDF to audio, Word, OCR and more.",
     "PDF to MP3 audiobooks in English, Hindi or Japanese, PDF to Word, compression, OCR and document "
     "conversion. No sign-up.", "Productivity", "Free"),
    ("Void Video Editor", "https://voidai.studio/video-editor.html",
     "AI skill that edits talking-head videos into Reels with Hinglish captions.",
     "Cuts silences and retakes, reframes to 9:16 around your face, adds word-pop captions and cuts one long "
     "video into Reels with thumbnails. Runs on your own computer with Claude Code.", "Video", "Open source"),
]


def db():
    c = getattr(_local, "c", None)
    if c is None:
        c = sqlite3.connect(os.path.join(DATA, "tools.db"), timeout=15)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA foreign_keys=ON")
        _local.c = c
    return c


def init_db():
    c = db()
    c.executescript(SCHEMA)
    aiwood_init(c)
    voice_init(c)
    if not c.execute("SELECT 1 FROM tools LIMIT 1").fetchone():
        t = now()
        for name, url, tag, desc, cat, price in SEED:
            c.execute("INSERT INTO tools(slug,user_id,name,url,tagline,description,category,pricing,status,"
                      "featured,created_at,updated_at,approved_at) VALUES(?,?,?,?,?,?,?,?,'approved',1,?,?,?)",
                      (slugify(name), None, name, url, tag, desc, cat, price, t, t, t))
    c.commit()


# ---------------------------------------------------------------- helpers
def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def hash_pw(pw):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def check_pw(pw, stored):
    try:
        _, s, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=base64.b64decode(s), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got, base64.b64decode(h))
    except Exception:
        return False


EMAIL_RE = re.compile(r"^[^\s@<>\"',;]+@[^\s@<>\"',;]+\.[^\s@<>\"',;]{2,}$")
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean(s, n, multiline=False):
    s = CTRL.sub("", str(s or "")).strip()
    if not multiline:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"\n{3,}", "\n\n", s.replace("\r\n", "\n"))
    return s[:n]


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50] or "tool"
    return s


def unique_slug(name, tool_id=None):
    base, k = slugify(name), 1
    s = base
    while True:
        row = db().execute("SELECT id FROM tools WHERE slug=?", (s,)).fetchone()
        if not row or row["id"] == tool_id:
            return s
        k += 1
        s = f"{base}-{k}"


def valid_url(u):
    try:
        p = urllib.parse.urlsplit(u)
    except Exception:
        return False
    if p.scheme not in ("https", "http") or not p.hostname or "." not in p.hostname:
        return False
    if p.username or p.password:
        return False
    host = p.hostname.lower()
    if host in ("localhost",) or host.endswith(".local") or re.match(r"^[\d.]+$", host) or ":" in host:
        return False
    return len(u) <= 300


# rate limiting: action -> ip -> [timestamps]
_rl, _rl_lock = {}, threading.Lock()
LIMITS = {"signup": (5, 3600), "login": (10, 600), "mail": (5, 3600), "submit": (10, 3600), "any": (300, 60)}


RL_SCALE = float(E("VT_RATE_SCALE", "1"))   # >1 only for automated tests


def limited(action, ip):
    n, win = LIMITS[action]
    n = int(n * RL_SCALE) if action != "login" else n
    t = time.time()
    with _rl_lock:
        q = [x for x in _rl.setdefault(action, {}).get(ip, []) if t - x < win]
        if len(q) >= n:
            _rl[action][ip] = q
            return True
        q.append(t)
        _rl[action][ip] = q
    return False


# ---------------------------------------------------------------- email
def send_mail(to, subject, body, reply_to=None):
    msg = EmailMessage()
    msg["From"] = formataddr(("Void AI Studios", MAIL_FROM))
    msg["To"] = to
    if reply_to:
        msg["Reply-To"] = reply_to
    msg["Subject"] = subject
    msg.set_content(body + "\n\nVoid AI Studios · voidai.studio\nA Deremar Services venture.\n")

    def go():
        try:
            if not SMTP_HOST:
                os.makedirs(OUTBOX, exist_ok=True)
                name = f"{time.time():.6f}-{secrets.token_hex(3)}.eml"
                with open(os.path.join(OUTBOX, name), "w", encoding="utf-8") as f:
                    f.write(msg.as_string())
                log("mail (outbox, SMTP not set):", to, subject)
                return
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
                s.starttls()
                if SMTP_USER:
                    s.login(SMTP_USER, SMTP_PASS)
                s.send_message(msg)
            log("mail sent:", to, subject)
        except Exception as e:
            log("mail FAILED:", to, subject, repr(e))
    threading.Thread(target=go, daemon=True).start()


def new_token(user_id, kind, hours):
    tok = secrets.token_urlsafe(32)
    db().execute("INSERT INTO tokens(user_id,kind,token_hash,expires) VALUES(?,?,?,?)",
                 (user_id, kind, sha(tok), now() + int(hours * 3600)))
    db().commit()
    return tok


def take_token(tok, kind):
    c = db()
    row = c.execute("SELECT * FROM tokens WHERE token_hash=? AND kind=?", (sha(tok or ""), kind)).fetchone()
    if not row or row["used"] or row["expires"] < now():
        return None
    c.execute("UPDATE tokens SET used=1 WHERE id=?", (row["id"],))
    c.commit()
    return row["user_id"]


def safe_next(nxt, default="/submit.html"):
    nxt = str(nxt or "")
    if re.match(r"^/[\w./-]*$", nxt) and not nxt.startswith("//") and len(nxt) <= 120:
        return nxt
    return default


def mail_verify(user, nxt=None):
    tok = new_token(user["id"], "verify", 48)
    link = f"{SITE}/api/auth/verify?token={tok}"
    if nxt and safe_next(nxt, "") and nxt != "/submit.html":
        link += "&next=" + urllib.parse.quote(nxt, safe="")
    send_mail(user["email"], "Confirm your Void AI account",
              f"Hi {user['name'] or 'there'},\n\nConfirm your email to finish signing up and submit your tools:\n\n"
              f"{link}\n\nThe link works for 48 hours. If you didn't sign up, ignore this email.")


# ---------------------------------------------------------------- public shapes
def user_json(u):
    if not u:
        return None
    return {"id": u["id"], "email": u["email"], "name": u["name"], "verified": bool(u["verified_at"]),
            "admin": is_admin(u), "google": bool(u["google_sub"]), "password": bool(u["pw_hash"])}


def is_admin(u):
    return bool(u and u["verified_at"] and u["email"].lower() in ADMINS)


def tool_json(t, private=False, owner=None):
    d = {"id": t["id"], "slug": t["slug"], "name": t["name"], "url": t["url"], "tagline": t["tagline"],
         "description": t["description"] or "", "category": t["category"], "pricing": t["pricing"],
         "featured": bool(t["featured"]), "logo": f"/api/logos/{t['logo']}" if t["logo"] else None,
         "approved_at": t["approved_at"]}
    if private:
        d.update({"status": t["status"], "reject_reason": t["reject_reason"], "created_at": t["created_at"],
                  "updated_at": t["updated_at"]})
    if owner is not None:
        d["owner"] = owner
    return d


# ---------------------------------------------------------------- logos
def save_logo(data_url, tool_id):
    m = re.match(r"^data:image/(png|jpe?g|webp|gif);base64,([A-Za-z0-9+/=\s]+)$", data_url or "")
    if not m:
        raise ValueError("Logo must be a PNG, JPG, WebP or GIF image.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 600_000:
        raise ValueError("Logo is too big (max 600 KB).")
    name = f"{tool_id}-{secrets.token_hex(4)}"
    if Image is not None:
        try:
            im = Image.open(io.BytesIO(raw))
            im.load()
            if im.width * im.height > 25_000_000:
                raise ValueError("Logo image is too large.")
            im = im.convert("RGBA")
            im.thumbnail((256, 256))
            name += ".webp"
            im.save(os.path.join(LOGOS, name), "WEBP", quality=88)
            return name
        except ValueError:
            raise
        except Exception:
            raise ValueError("That logo file couldn't be read as an image.")
    # without Pillow keep the file if its bytes really are PNG/JPEG
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        name += ".png"
    elif raw[:3] == b"\xff\xd8\xff":
        name += ".jpg"
    else:
        raise ValueError("Logo must be PNG or JPG.")
    with open(os.path.join(LOGOS, name), "wb") as f:
        f.write(raw)
    return name


def drop_logo(name):
    if name and re.match(r"^[\w-]+\.(webp|png|jpg)$", name):
        try:
            os.remove(os.path.join(LOGOS, name))
        except OSError:
            pass


# ---------------------------------------------------------------- HTTP
class Err(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


ROUTES = []


def route(method, pattern):
    rx = re.compile("^" + pattern + "$")

    def deco(fn):
        ROUTES.append((method, rx, fn))
        return fn
    return deco


class H(BaseHTTPRequestHandler):
    server_version = "VoidTools/1.0"
    sys_version = ""

    def log_message(self, fmt, *a):
        pass

    # ---- request helpers
    @property
    def ip(self):
        xf = self.headers.get("X-Forwarded-For", "")
        return (xf.split(",")[0].strip() if xf and self.client_address[0] == "127.0.0.1" else
                self.client_address[0])

    def body(self, limit=1_200_000):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise Err(413, "Request too large.")
        raw = self.rfile.read(n) if n else b""
        if not raw:
            return {}
        try:
            d = json.loads(raw)
        except Exception:
            raise Err(400, "Bad JSON.")
        if not isinstance(d, dict):
            raise Err(400, "Bad JSON.")
        return d

    def cookie(self, name):
        c = cookies.SimpleCookie()
        try:
            c.load(self.headers.get("Cookie", ""))
        except Exception:
            return None
        return c[name].value if name in c else None

    def user(self):
        if hasattr(self, "_user"):
            return self._user
        tok = self.cookie("vt_session")
        u = None
        if tok:
            row = db().execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id "
                               "WHERE s.token_hash=? AND s.expires>?", (sha(tok), now())).fetchone()
            if row and not row["banned"]:
                u = row
        self._user = u
        return u

    def need_user(self, verified=True):
        u = self.user()
        if not u:
            raise Err(401, "Please sign in first.")
        if verified and not u["verified_at"]:
            raise Err(403, "Please confirm your email first. Check your inbox for the link.")
        return u

    def need_admin(self):
        u = self.need_user()
        if not is_admin(u):
            raise Err(403, "Admins only.")
        return u

    # ---- responses
    def set_cookie(self, name, value, max_age):
        parts = [f"{name}={value}", "Path=/", "HttpOnly", "SameSite=Lax", f"Max-Age={max_age}"]
        if SECURE_COOKIE:
            parts.append("Secure")
        self._cookies = getattr(self, "_cookies", []) + ["; ".join(parts)]

    def start_session(self, user_id):
        tok = secrets.token_urlsafe(32)
        c = db()
        c.execute("INSERT INTO sessions(token_hash,user_id,created,expires,ip) VALUES(?,?,?,?,?)",
                  (sha(tok), user_id, now(), now() + SESSION_DAYS * 86400, self.ip))
        c.execute("UPDATE users SET last_login=? WHERE id=?", (now(), user_id))
        c.execute("DELETE FROM sessions WHERE expires<?", (now(),))
        c.commit()
        self.set_cookie("vt_session", tok, SESSION_DAYS * 86400)

    def send(self, status, payload=None, ctype="application/json", raw=None, headers=None):
        data = raw if raw is not None else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith(("application/json",
                                                                                         "text/")) else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        if ctype == "application/json":
            self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        for c in getattr(self, "_cookies", []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def redirect(self, to):
        self.send_response(303)
        self.send_header("Location", to)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        for c in getattr(self, "_cookies", []):
            self.send_header("Set-Cookie", c)
        self.end_headers()

    # ---- dispatch
    def handle_any(self, method):
        path, _, qs = self.path.partition("?")
        self.q = {k: v[0] for k, v in urllib.parse.parse_qs(qs).items()}
        try:
            if limited("any", self.ip):
                raise Err(429, "Too many requests. Wait a minute and try again.")
            if method == "POST":
                # CSRF: our pages send this header; other sites can't without a CORS preflight we never allow
                if self.headers.get("X-Void") != "1":
                    raise Err(403, "Missing request header.")
                origin = self.headers.get("Origin")
                if origin and origin.rstrip("/") != SITE:
                    raise Err(403, "Bad origin.")
            for m, rx, fn in ROUTES:
                if m == method or (method == "HEAD" and m == "GET"):
                    mt = rx.match(path)
                    if mt:
                        return fn(self, *mt.groups())
            raise Err(404, "Not found.")
        except Err as e:
            self.send(e.status, {"ok": False, "error": e.msg})
        except Exception:
            log("ERROR", method, path, traceback.format_exc())
            try:
                self.send(500, {"ok": False, "error": "Something went wrong on our side."})
            except Exception:
                pass
        finally:
            c = getattr(_local, "c", None)
            if c is not None:
                c.close()
                _local.c = None

    def do_GET(self):
        self.handle_any("GET")

    def do_HEAD(self):
        self.handle_any("HEAD")

    def do_POST(self):
        self.handle_any("POST")


# ---------------------------------------------------------------- routes: auth
@route("GET", r"/api/health")
def health(h):
    db().execute("SELECT 1")
    h.send(200, {"ok": True})


@route("GET", r"/api/me")
def me(h):
    h.send(200, {"ok": True, "user": user_json(h.user()), "google": bool(G_ID),
                 "categories": CATEGORIES, "pricing": PRICING})


@route("POST", r"/api/auth/signup")
def signup(h):
    if limited("signup", h.ip):
        raise Err(429, "Too many sign-ups from here. Try again in an hour.")
    d = h.body()
    email = clean(d.get("email"), 200).lower()
    name = clean(d.get("name"), 80)
    pw = str(d.get("password") or "")
    if not EMAIL_RE.match(email):
        raise Err(400, "Enter a valid email address.")
    if not name:
        raise Err(400, "Enter your name.")
    if len(pw) < 8 or len(pw) > 200:
        raise Err(400, "Use a password of at least 8 characters.")
    c = db()
    u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if u:
        # same answer as a new sign-up, so nobody can test which emails have accounts
        if u["verified_at"]:
            send_mail(email, "You already have a Void AI account",
                      "Someone (probably you) tried to sign up with this email, but you already have an account.\n\n"
                      f"Sign in: {SITE}/account.html\nForgot your password? Use 'Forgot password' on that page.")
        elif not u["pw_hash"] and not u["google_sub"]:
            # made when an admin gave them an AI actor: let them set a password through their inbox
            tok = new_token(u["id"], "reset", 24)
            send_mail(email, "Set your Void AI password",
                      f"You already have an account here (an AI actor was given to you on AIwood). Set a password:\n\n"
                      f"{SITE}/account.html?reset={tok}&next=%2Faiwood%2Fstudio.html\n\nThe link works for 24 hours.")
        elif not u["pw_hash"]:
            pass
        else:
            mail_verify(u, d.get("next"))
    else:
        c.execute("INSERT INTO users(email,name,pw_hash,created_at) VALUES(?,?,?,?)",
                  (email, name, hash_pw(pw), now()))
        c.commit()
        mail_verify(c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone(), d.get("next"))
    h.send(200, {"ok": True, "message": "Check your inbox for a link to confirm your email."})


@route("GET", r"/api/auth/verify")
def verify(h):
    uid = take_token(h.q.get("token"), "verify")
    if not uid:
        return h.redirect("/account.html?error=link")
    c = db()
    c.execute("UPDATE users SET verified_at=COALESCE(verified_at, ?) WHERE id=?", (now(), uid))
    c.commit()
    h.start_session(uid)
    nxt = safe_next(h.q.get("next"), "")
    h.redirect(nxt + ("&" if "?" in nxt else "?") + "welcome=1" if nxt else "/submit.html?welcome=1")


@route("POST", r"/api/auth/resend")
def resend(h):
    if limited("mail", h.ip):
        raise Err(429, "Too many emails. Try again in an hour.")
    email = clean(h.body().get("email"), 200).lower()
    u = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if u and not u["verified_at"] and u["pw_hash"]:
        mail_verify(u)
    h.send(200, {"ok": True, "message": "If that account needs confirming, a new link is on its way."})


@route("POST", r"/api/auth/login")
def login(h):
    if limited("login", h.ip):
        raise Err(429, "Too many attempts. Wait 10 minutes and try again.")
    d = h.body()
    email = clean(d.get("email"), 200).lower()
    u = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not u or not u["pw_hash"] or not check_pw(str(d.get("password") or ""), u["pw_hash"]):
        if u and not u["pw_hash"] and u["google_sub"]:
            raise Err(400, "This account uses Google sign-in. Press 'Continue with Google'.")
        if u and not u["pw_hash"] and not u["banned"]:
            raise Err(400, "This account has no password yet. Use 'Forgot password' to set one.")
        raise Err(400, "Wrong email or password.")
    if u["banned"]:
        raise Err(403, "This account is suspended.")
    if not u["verified_at"]:
        raise Err(403, "Confirm your email first. We can send the link again.")
    h.start_session(u["id"])
    h.send(200, {"ok": True, "user": user_json(u)})


@route("POST", r"/api/auth/logout")
def logout(h):
    tok = h.cookie("vt_session")
    if tok:
        db().execute("DELETE FROM sessions WHERE token_hash=?", (sha(tok),))
        db().commit()
    h.set_cookie("vt_session", "", 0)
    h.send(200, {"ok": True})


@route("POST", r"/api/auth/forgot")
def forgot(h):
    if limited("mail", h.ip):
        raise Err(429, "Too many emails. Try again in an hour.")
    email = clean(h.body().get("email"), 200).lower()
    u = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if u and not u["banned"]:
        tok = new_token(u["id"], "reset", 1)
        send_mail(email, "Reset your Void AI password",
                  f"Set a new password here (the link works for 1 hour):\n\n{SITE}/account.html?reset={tok}\n\n"
                  "If you didn't ask for this, ignore this email. Your password stays the same.")
    h.send(200, {"ok": True, "message": "If there's an account for that email, a reset link is on its way."})


@route("POST", r"/api/auth/reset")
def reset(h):
    d = h.body()
    pw = str(d.get("password") or "")
    if len(pw) < 8 or len(pw) > 200:
        raise Err(400, "Use a password of at least 8 characters.")
    uid = take_token(d.get("token"), "reset")
    if not uid:
        raise Err(400, "This reset link has expired or was already used. Ask for a new one.")
    c = db()
    c.execute("UPDATE users SET pw_hash=?, verified_at=COALESCE(verified_at, ?) WHERE id=?",
              (hash_pw(pw), now(), uid))
    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    c.commit()
    h.start_session(uid)
    h.send(200, {"ok": True})


# ---- Google sign-in (OAuth 2.0 authorization code flow)
@route("GET", r"/api/auth/google/start")
def google_start(h):
    if not G_ID:
        return h.redirect("/account.html?error=google_off")
    state = secrets.token_urlsafe(24)
    nxt = h.q.get("next", "/submit.html")
    if not re.match(r"^/[\w./-]*$", nxt) or nxt.startswith("//"):
        nxt = "/submit.html"
    h.set_cookie("vt_oauth", state + "|" + urllib.parse.quote(nxt, safe=""), 600)
    qs = urllib.parse.urlencode({"client_id": G_ID, "redirect_uri": SITE + "/api/auth/google/callback",
                                 "response_type": "code", "scope": "openid email profile", "state": state,
                                 "prompt": "select_account"})
    h.redirect("https://accounts.google.com/o/oauth2/v2/auth?" + qs)


def google_exchange(code):
    data = urllib.parse.urlencode({"code": code, "client_id": G_ID, "client_secret": G_SECRET,
                                   "redirect_uri": SITE + "/api/auth/google/callback",
                                   "grant_type": "authorization_code"}).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=15) as r:
        tok = json.loads(r.read())
    # The ID token came straight from Google's token endpoint over TLS, so its claims can be trusted
    # without re-checking the signature (Google's OpenID guide allows this). We still check aud/iss/exp.
    payload = tok["id_token"].split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    if claims.get("aud") != G_ID or claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        raise ValueError("bad token audience/issuer")
    if int(claims.get("exp", 0)) < now():
        raise ValueError("expired token")
    return claims


@route("GET", r"/api/auth/google/callback")
def google_callback(h):
    raw = h.cookie("vt_oauth") or ""
    state, _, nxt = raw.partition("|")
    nxt = urllib.parse.unquote(nxt) or "/submit.html"
    h.set_cookie("vt_oauth", "", 0)
    if not G_ID or not state or not hmac.compare_digest(state, h.q.get("state", "")) or "code" not in h.q:
        return h.redirect("/account.html?error=google")
    try:
        cl = google_exchange(h.q["code"])
    except Exception as e:
        log("google sign-in failed:", repr(e))
        return h.redirect("/account.html?error=google")
    email = (cl.get("email") or "").lower()
    if not cl.get("email_verified") or not EMAIL_RE.match(email):
        return h.redirect("/account.html?error=google_email")
    c = db()
    u = c.execute("SELECT * FROM users WHERE google_sub=?", (cl["sub"],)).fetchone() or \
        c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if u:
        if u["banned"]:
            return h.redirect("/account.html?error=banned")
        c.execute("UPDATE users SET google_sub=?, verified_at=COALESCE(verified_at, ?), "
                  "name=COALESCE(NULLIF(name,''), ?) WHERE id=?", (cl["sub"], now(), clean(cl.get("name"), 80), u["id"]))
        uid = u["id"]
    else:
        cur = c.execute("INSERT INTO users(email,name,google_sub,verified_at,created_at) VALUES(?,?,?,?,?)",
                        (email, clean(cl.get("name"), 80) or email.split("@")[0], cl["sub"], now(), now()))
        uid = cur.lastrowid
    c.commit()
    h.start_session(uid)
    h.redirect(nxt)


# ---------------------------------------------------------------- routes: tools
def read_tool_fields(d):
    f = {"name": clean(d.get("name"), 60), "url": clean(d.get("url"), 300),
         "tagline": clean(d.get("tagline"), 90), "description": clean(d.get("description"), 700, True),
         "category": clean(d.get("category"), 40), "pricing": clean(d.get("pricing"), 20)}
    if len(f["name"]) < 2:
        raise Err(400, "Give your tool a name.")
    if not valid_url(f["url"]):
        raise Err(400, "Enter the tool's full web address, starting with https://")
    if len(f["tagline"]) < 10:
        raise Err(400, "Write a one-line tagline (at least 10 characters).")
    if f["category"] not in CATEGORIES:
        raise Err(400, "Pick a category.")
    if f["pricing"] not in PRICING:
        raise Err(400, "Pick a price type.")
    return f


@route("GET", r"/api/tools")
def list_tools(h):
    q = clean(h.q.get("q"), 60).lower()
    cat = h.q.get("cat", "")
    sql, args = "SELECT * FROM tools WHERE status='approved'", []
    if cat in CATEGORIES:
        sql += " AND category=?"
        args.append(cat)
    if q:
        sql += " AND (lower(name) LIKE ? OR lower(tagline) LIKE ? OR lower(description) LIKE ?)"
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        args += [like, like, like]
    sql += " ORDER BY featured DESC, approved_at DESC LIMIT 300"
    rows = db().execute(sql, args).fetchall()
    h.send(200, {"ok": True, "tools": [tool_json(t) for t in rows], "categories": CATEGORIES},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/tools/mine")
def my_tools(h):
    u = h.need_user(verified=False)
    rows = db().execute("SELECT * FROM tools WHERE user_id=? ORDER BY created_at DESC", (u["id"],)).fetchall()
    h.send(200, {"ok": True, "tools": [tool_json(t, private=True) for t in rows]})


@route("POST", r"/api/tools")
def submit_tool(h):
    u = h.need_user()
    if limited("submit", h.ip):
        raise Err(429, "Too many submissions. Try again later.")
    d = h.body()
    f = read_tool_fields(d)
    c = db()
    pending = c.execute("SELECT COUNT(*) FROM tools WHERE user_id=? AND status='pending'", (u["id"],)).fetchone()[0]
    if pending >= MAX_PENDING:
        raise Err(400, f"You have {pending} tools waiting for review. Wait for those first.")
    dup = c.execute("SELECT 1 FROM tools WHERE lower(url)=lower(?) AND status!='rejected'", (f["url"],)).fetchone()
    if dup:
        raise Err(400, "That tool is already listed or waiting for review.")
    t = now()
    cur = c.execute("INSERT INTO tools(slug,user_id,name,url,tagline,description,category,pricing,status,"
                    "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,'pending',?,?)",
                    (unique_slug(f["name"]), u["id"], f["name"], f["url"], f["tagline"], f["description"],
                     f["category"], f["pricing"], t, t))
    tid = cur.lastrowid
    if d.get("logo"):
        try:
            c.execute("UPDATE tools SET logo=? WHERE id=?", (save_logo(d["logo"], tid), tid))
        except ValueError as e:
            c.rollback()
            raise Err(400, str(e))
    c.commit()
    send_mail(NOTIFY, f"New tool to review: {f['name']}",
              f"{u['name']} <{u['email']}> submitted a tool.\n\n{f['name']} · {f['category']} · {f['pricing']}\n"
              f"{f['url']}\n{f['tagline']}\n\nReview: {SITE}/tools-admin.html")
    h.send(200, {"ok": True, "tool": tool_json(c.execute("SELECT * FROM tools WHERE id=?", (tid,)).fetchone(), True)})


def own_tool(h, tid):
    u = h.need_user()
    t = db().execute("SELECT * FROM tools WHERE id=?", (int(tid),)).fetchone()
    if not t or (t["user_id"] != u["id"] and not is_admin(u)):
        raise Err(404, "Tool not found.")
    return u, t


@route("POST", r"/api/tools/(\d+)/update")
def update_tool(h, tid):
    u, t = own_tool(h, tid)
    d = h.body()
    f = read_tool_fields(d)
    c = db()
    status = t["status"] if is_admin(u) and t["user_id"] != u["id"] else "pending"
    c.execute("UPDATE tools SET name=?,url=?,tagline=?,description=?,category=?,pricing=?,status=?,"
              "reject_reason=NULL,updated_at=?,slug=? WHERE id=?",
              (f["name"], f["url"], f["tagline"], f["description"], f["category"], f["pricing"], status, now(),
               unique_slug(f["name"], t["id"]), t["id"]))
    if d.get("logo"):
        try:
            name = save_logo(d["logo"], t["id"])
        except ValueError as e:
            c.rollback()
            raise Err(400, str(e))
        drop_logo(t["logo"])
        c.execute("UPDATE tools SET logo=? WHERE id=?", (name, t["id"]))
    elif d.get("remove_logo"):
        drop_logo(t["logo"])
        c.execute("UPDATE tools SET logo=NULL WHERE id=?", (t["id"],))
    c.commit()
    if status == "pending" and t["status"] != "pending":
        send_mail(NOTIFY, f"Edited tool to review: {f['name']}", f"{u['email']} edited a listing.\n\n"
                  f"Review: {SITE}/tools-admin.html")
    h.send(200, {"ok": True, "tool": tool_json(c.execute("SELECT * FROM tools WHERE id=?", (t["id"],)).fetchone(), True)})


@route("POST", r"/api/tools/(\d+)/delete")
def delete_tool(h, tid):
    _, t = own_tool(h, tid)
    drop_logo(t["logo"])
    db().execute("DELETE FROM tools WHERE id=?", (t["id"],))
    db().commit()
    h.send(200, {"ok": True})


@route("GET", r"/api/logos/([\w-]+\.(?:webp|png|jpg))")
def logo(h, name):
    p = os.path.join(LOGOS, name)
    if not os.path.isfile(p):
        raise Err(404, "Not found.")
    ext = name.rsplit(".", 1)[1]
    with open(p, "rb") as f:
        h.send(200, raw=f.read(), ctype={"webp": "image/webp", "png": "image/png", "jpg": "image/jpeg"}[ext],
               headers={"Cache-Control": "public, max-age=2592000, immutable"})


# ---------------------------------------------------------------- routes: admin
@route("GET", r"/api/admin/tools")
def admin_list(h):
    h.need_admin()
    st = h.q.get("status", "pending")
    if st not in ("pending", "approved", "rejected"):
        st = "pending"
    rows = db().execute("SELECT t.*, u.email AS owner_email, u.name AS owner_name FROM tools t "
                        "LEFT JOIN users u ON u.id=t.user_id WHERE t.status=? ORDER BY t.updated_at DESC LIMIT 500",
                        (st,)).fetchall()
    counts = {r["status"]: r["n"] for r in db().execute("SELECT status, COUNT(*) n FROM tools GROUP BY status")}
    users = db().execute("SELECT COUNT(*) FROM users").fetchone()[0]
    h.send(200, {"ok": True, "counts": counts, "users": users, "tools": [
        tool_json(t, True, owner={"email": t["owner_email"], "name": t["owner_name"]} if t["owner_email"] else None)
        for t in rows]})


def mail_owner(t, subject, body):
    if t["user_id"]:
        u = db().execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
        if u:
            send_mail(u["email"], subject, f"Hi {u['name'] or 'there'},\n\n{body}")


@route("POST", r"/api/admin/tools/(\d+)/(approve|reject|feature|unfeature|delete)")
def admin_act(h, tid, act):
    h.need_admin()
    tool_action(int(tid), act, h.body().get("reason"))
    h.send(200, {"ok": True})


def tool_action(tid, act, reason=None):
    c = db()
    t = c.execute("SELECT * FROM tools WHERE id=?", (tid,)).fetchone()
    if not t:
        raise Err(404, "Tool not found.")
    if act == "approve":
        c.execute("UPDATE tools SET status='approved', reject_reason=NULL, approved_at=COALESCE(approved_at, ?) "
                  "WHERE id=?", (now(), t["id"]))
        if t["status"] != "approved":
            mail_owner(t, f"{t['name']} is live on Void AI",
                       f"Good news: {t['name']} is now listed in the Void AI tools directory.\n\n{SITE}/tools.html")
    elif act == "reject":
        reason = clean(reason, 300) or "It doesn't fit the directory right now."
        c.execute("UPDATE tools SET status='rejected', reject_reason=?, featured=0 WHERE id=?", (reason, t["id"]))
        mail_owner(t, f"About your submission: {t['name']}",
                   f"We couldn't list {t['name']} in the Void AI tools directory.\n\nReason: {reason}\n\n"
                   f"You can edit it and send it again: {SITE}/submit.html")
    elif act in ("feature", "unfeature"):
        c.execute("UPDATE tools SET featured=? WHERE id=?", (1 if act == "feature" else 0, t["id"]))
    elif act == "delete":
        drop_logo(t["logo"])
        c.execute("DELETE FROM tools WHERE id=?", (t["id"],))
    c.commit()


# ---------------------------------------------------------------- AIwood (added 19 Nov 2026)
# A database of AI films and AI actors. Creators apply to register an AI actor under a @username; an admin
# reviews the look sheet and marks it Selected. Films credit Selected actors. Pages live at /aiwood/.
STYLES = ["Realistic", "Oil painting", "Neon cyberpunk", "Epic myth", "Anime", "Storybook", "Film noir", "Claymation",
          "Watercolour", "Other"]
ACTOR_KINDS = ["AI actor", "AI actress", "AI performer"]
# Child characters (e.g. MIRA) can only be created by an admin. Their feed photos and description changes from
# anyone but an admin wait for review before they're public. (22 Nov 2026)
CHILD_KIND = "AI child character"
FILM_KINDS = ["Short film", "Series episode", "Documentary", "Ad film", "Music video", "Reel"]
CREATOR_KINDS = {"director": "Director", "studio": "Production house", "creator": "AI creator"}  # creator: 4 Dec 2026
CREDIT_KINDS = ("director", "studio")  # the kinds a film can credit
RESERVED = {x.strip().lower() for x in (
    "kael,mira,theagent,the_agent,elara,farah,nisha,agentsarja,vikram,pushkar,prasanna,abhi,"
    "void,voidai,void_ai,voidaistudios,aiwood,admin,administrator,casting,support,help,official,staff,"
    "moderator,root,api,www,deremar," + E("VT_RESERVED_USERNAMES", "")).split(",") if x.strip()}
USERNAME_RE = re.compile(r"^(?![._])(?!.*[._]{2})[a-z0-9._]{3,20}(?<![._])$")
FILM_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "vimeo.com", "www.vimeo.com",
              "x.com", "twitter.com", "instagram.com", "www.instagram.com", "tiktok.com", "www.tiktok.com"}
MEDIA = os.path.join(DATA, "media")
SEED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed")
os.makedirs(MEDIA, exist_ok=True)
LIMITS.update({"apply": (6, 3600), "check": (120, 600), "watch": (60, 600), "notify": (5, 3600), "post": (120, 3600),
               "lead": (5, 3600)})
_watched, _watched_lock = {}, threading.Lock()  # (ip, film id) -> last counted time, so a refresh isn't a view

AIWOOD_SCHEMA = """
CREATE TABLE IF NOT EXISTS actors(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, user_id INTEGER, name TEXT NOT NULL, kind TEXT,
  style TEXT, bio TEXT, headshot TEXT, front TEXT, side TEXT, body TEXT, original INTEGER DEFAULT 0,
  declared_at INTEGER, status TEXT NOT NULL DEFAULT 'pending', reject_reason TEXT, featured INTEGER DEFAULT 0,
  created_at INTEGER, updated_at INTEGER, approved_at INTEGER);
CREATE INDEX IF NOT EXISTS actors_status ON actors(status, featured, approved_at);
CREATE INDEX IF NOT EXISTS actors_user ON actors(user_id);
CREATE TABLE IF NOT EXISTS films(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, user_id INTEGER, title TEXT NOT NULL, url TEXT NOT NULL,
  youtube_id TEXT, kind TEXT, style TEXT, runtime INTEGER, year INTEGER, tagline TEXT, poster TEXT, still TEXT,
  status TEXT NOT NULL DEFAULT 'pending', reject_reason TEXT, featured INTEGER DEFAULT 0,
  created_at INTEGER, updated_at INTEGER, approved_at INTEGER);
CREATE INDEX IF NOT EXISTS films_status ON films(status, featured, approved_at);
CREATE INDEX IF NOT EXISTS films_user ON films(user_id);
CREATE TABLE IF NOT EXISTS subscribers(
  id INTEGER PRIMARY KEY, email TEXT NOT NULL, topic TEXT NOT NULL DEFAULT 'news', created_at INTEGER,
  UNIQUE(email, topic));
CREATE TABLE IF NOT EXISTS actor_posts(
  id INTEGER PRIMARY KEY, actor_id INTEGER NOT NULL REFERENCES actors(id) ON DELETE CASCADE, user_id INTEGER,
  image TEXT NOT NULL, caption TEXT, status TEXT NOT NULL DEFAULT 'live', created_at INTEGER);
CREATE INDEX IF NOT EXISTS posts_actor ON actor_posts(actor_id, status, id);
CREATE TABLE IF NOT EXISTS creators(
  id INTEGER PRIMARY KEY, handle TEXT UNIQUE NOT NULL, user_id INTEGER, kind TEXT NOT NULL, name TEXT NOT NULL,
  bio TEXT, website TEXT, city TEXT, logo TEXT, status TEXT NOT NULL DEFAULT 'pending', reject_reason TEXT,
  featured INTEGER DEFAULT 0, created_at INTEGER, updated_at INTEGER, approved_at INTEGER);
CREATE INDEX IF NOT EXISTS creators_status ON creators(status, kind, approved_at);
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY, topic TEXT, name TEXT, email TEXT, company TEXT, budget TEXT, timeline TEXT, message TEXT,
  lang TEXT, page TEXT, created_at INTEGER);
CREATE TABLE IF NOT EXISTS film_cast(
  film_id INTEGER NOT NULL REFERENCES films(id) ON DELETE CASCADE,
  actor_id INTEGER NOT NULL REFERENCES actors(id) ON DELETE CASCADE,
  role TEXT, ord INTEGER DEFAULT 0, PRIMARY KEY(film_id, actor_id));
"""
SEED_ACTORS = [  # username, name, kind, style, bio, headshot file in seed/
    ("farah", "FARAH", "AI actress", "Realistic", "", "farah-headshot.jpg"),
    ("kael", "KAEL", "AI actor", None, "He looked into the feed long enough for it to look back.", None),
    ("mira", "MIRA", CHILD_KIND, "Storybook", "Her shadow stopped copying her. It had things to say.", None),
    ("theagent", "THE AGENT", "AI actor", None,
     "He can bring anyone back from the underworld server. There is always a rule.", None),
    ("elara", "ELARA", "AI actress", None, "Half data, half human. She remembers what the system forgot.", None),
]
SEED_FILMS = [  # title, url, kind, style, runtime s, year, tagline, poster file, featured, [(username, role)]
    ("Imaginary Friend", "https://youtu.be/33GLPlO8kPg", "Short film", "Realistic", 381, 2026,
     "She's too perfect.", "imaginary-friend.jpg", 1, [("farah", "Lead")]),
    ("The Churning", "https://www.youtube.com/watch?v=7HjXXwq3RHY", "Series episode", "Epic myth", None, 2026,
     "Gods and demons once churned an ocean for immortality. Now we churn feeds.", None, 0, []),
    ("The Mirror Feed", "https://x.com/voidaistudios", "Short film", "Neon cyberpunk", None, 2026,
     "Narcissus didn't drown in water. He drowned in reflection.", "mirror-feed.jpg", 0, [("kael", "Lead")]),
]


SEED_STILLS = {"Imaginary Friend": "imaginary-friend-still.jpg"}  # text-free frames for style cards


def seed_media(fname):
    if not fname:
        return None
    src = os.path.join(SEED_DIR, fname)
    if not os.path.isfile(src):
        return None
    name = "seed-" + fname
    dst = os.path.join(MEDIA, name)
    if not os.path.isfile(dst):
        with open(src, "rb") as a, open(dst, "wb") as b:
            b.write(a.read())
    return name


def aiwood_init(c):
    c.executescript(AIWOOD_SCHEMA)
    market_init(c)
    if "still" not in [r[1] for r in c.execute("PRAGMA table_info(films)")]:
        c.execute("ALTER TABLE films ADD COLUMN still TEXT")
    fcols = [r[1] for r in c.execute("PRAGMA table_info(films)")]
    if "views" not in fcols:
        c.execute("ALTER TABLE films ADD COLUMN views INTEGER DEFAULT 0")
    for col in ("director_id", "studio_id"):
        if col not in fcols:
            c.execute(f"ALTER TABLE films ADD COLUMN {col} INTEGER")
    have = [r[1] for r in c.execute("PRAGMA table_info(actors)")]
    for col in ("style2", "about", "pending_bio", "pending_about", "pending_at", "pending_headshot"):
        if col not in have:
            c.execute(f"ALTER TABLE actors ADD COLUMN {col} {'INTEGER' if col == 'pending_at' else 'TEXT'}")
    # MIRA is a child character in storybook and anime style (22 Nov 2026). Only touches the seeded row as it was.
    c.execute("UPDATE actors SET kind=?, style='Storybook', style2='Anime' WHERE username='mira' AND original=1 "
              "AND kind='AI actress' AND style IS NULL", (CHILD_KIND,))
    t = now()
    if not c.execute("SELECT 1 FROM actors LIMIT 1").fetchone():
        for un, name, kind, style, bio, img in SEED_ACTORS:
            c.execute("INSERT INTO actors(username,user_id,name,kind,style,bio,headshot,original,declared_at,status,"
                      "featured,created_at,updated_at,approved_at) VALUES(?,?,?,?,?,?,?,1,?,'approved',1,?,?,?)",
                      (un, None, name, kind, style, bio, seed_media(img), t, t, t, t))
        c.execute("UPDATE actors SET style2='Anime' WHERE username='mira'")
    if not c.execute("SELECT 1 FROM films LIMIT 1").fetchone():
        for i, (title, url, kind, style, rt, yr, tag, poster, feat, cast) in enumerate(SEED_FILMS):
            ts = t - i  # keep the listed order: newest first
            cur = c.execute("INSERT INTO films(slug,user_id,title,url,youtube_id,kind,style,runtime,year,tagline,poster,"
                            "status,featured,created_at,updated_at,approved_at) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,'approved',?,?,?,?)",
                            (unique_film_slug(title), None, title, url, youtube_id(url), kind, style, rt, yr, tag,
                             seed_media(poster), feat, ts, ts, ts))
            still = SEED_STILLS.get(title)
            if still:
                c.execute("UPDATE films SET still=? WHERE id=?", (seed_media(still), cur.lastrowid))
            for k, (un, role) in enumerate(cast):
                a = c.execute("SELECT id FROM actors WHERE username=?", (un,)).fetchone()
                if a:
                    c.execute("INSERT OR IGNORE INTO film_cast(film_id,actor_id,role,ord) VALUES(?,?,?,?)",
                              (cur.lastrowid, a["id"], role, k))


def youtube_id(url):
    try:
        p = urllib.parse.urlsplit(url)
    except Exception:
        return None
    host = (p.hostname or "").lower()
    vid = None
    if host == "youtu.be":
        vid = p.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com"):
        if p.path == "/watch":
            vid = urllib.parse.parse_qs(p.query).get("v", [""])[0]
        else:
            m = re.match(r"^/(?:shorts|embed|live)/([\w-]{11})", p.path)
            vid = m.group(1) if m else None
    return vid if vid and re.match(r"^[\w-]{11}$", vid) else None


def unique_film_slug(title, film_id=None):
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50] or "film"
    s, k = base, 1
    while True:
        row = db().execute("SELECT id FROM films WHERE slug=?", (s,)).fetchone()
        if not row or row["id"] == film_id:
            return s
        k += 1
        s = f"{base}-{k}"


def media_url(name):
    return f"/api/media/{name}" if name else None


def save_image(data_url, prefix, max_side=1400, max_bytes=4_000_000):
    m = re.match(r"^data:image/(png|jpe?g|webp);base64,([A-Za-z0-9+/=\s]+)$", data_url or "")
    if not m:
        raise ValueError("Images must be PNG, JPG or WebP.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > max_bytes:
        raise ValueError(f"Each image must be under {max_bytes // 1_000_000} MB.")
    name = f"{prefix}-{secrets.token_hex(6)}"
    if Image is not None:
        try:
            im = Image.open(io.BytesIO(raw))
            im.load()
            if im.width * im.height > 40_000_000:
                raise ValueError("That image is too large.")
            if im.width < 300 or im.height < 300:
                raise ValueError("Images must be at least 300 × 300 pixels.")
            im = im.convert("RGB")
            im.thumbnail((max_side, max_side))
            name += ".webp"
            im.save(os.path.join(MEDIA, name), "WEBP", quality=86)
            return name
        except ValueError:
            raise
        except Exception:
            raise ValueError("That file couldn't be read as an image.")
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        name += ".png"
    elif raw[:3] == b"\xff\xd8\xff":
        name += ".jpg"
    else:
        raise ValueError("Images must be PNG or JPG.")
    with open(os.path.join(MEDIA, name), "wb") as f:
        f.write(raw)
    return name


def drop_media(name):
    if name and not name.startswith("seed-") and re.match(r"^[\w-]+\.(webp|png|jpg)$", name):
        try:
            os.remove(os.path.join(MEDIA, name))
        except OSError:
            pass


def username_problem(un, user=None, actor_id=None):
    if not USERNAME_RE.match(un or ""):
        return "Use 3 to 20 lowercase letters, numbers, dots or underscores (not at the start or end, and not two in a row)."
    if un in RESERVED and not is_admin(user):
        return f"@{un} is reserved."
    row = db().execute("SELECT id FROM actors WHERE username=?", (un,)).fetchone()
    if row and row["id"] != actor_id:
        return f"@{un} is taken."
    return None


def actor_json(a, private=False, owner=None):
    d = {"id": a["id"], "username": a["username"], "name": a["name"], "kind": a["kind"], "style": a["style"],
         "bio": a["bio"] or "", "headshot": media_url(a["headshot"]), "front": media_url(a["front"]),
         "side": media_url(a["side"]), "body": media_url(a["body"]), "original": bool(a["original"]),
         "featured": bool(a["featured"]), "approved_at": a["approved_at"], "style2": a["style2"],
         "about": a["about"] or "", "child": a["kind"] == CHILD_KIND}
    if private:
        d.update({"status": a["status"], "reject_reason": a["reject_reason"], "created_at": a["created_at"],
                  "updated_at": a["updated_at"], "pending_bio": a["pending_bio"], "pending_about": a["pending_about"],
                  "pending_at": a["pending_at"], "pending_headshot": media_url(a["pending_headshot"])})
    if owner is not None:
        d["owner"] = owner
    return d


def film_cast(film_id, public=True):
    sql = ("SELECT a.*, fc.role FROM film_cast fc JOIN actors a ON a.id=fc.actor_id WHERE fc.film_id=?" +
           (" AND a.status='approved'" if public else "") + " ORDER BY fc.ord")
    return [{"username": r["username"], "name": r["name"], "role": r["role"] or "",
             "headshot": media_url(r["headshot"])} for r in db().execute(sql, (film_id,))]


def credit(cid, private=False):
    if not cid:
        return None
    r = db().execute("SELECT handle, name, kind, status FROM creators WHERE id=?", (cid,)).fetchone()
    if not r or (r["status"] != "approved" and not private):
        return None
    return {"handle": r["handle"], "name": r["name"], "kind": r["kind"]}


def film_json(f, private=False, owner=None):
    poster = media_url(f["poster"]) or (f"https://i.ytimg.com/vi/{f['youtube_id']}/hqdefault.jpg"
                                        if f["youtube_id"] else None)
    d = {"id": f["id"], "slug": f["slug"], "title": f["title"], "url": f["url"], "youtube_id": f["youtube_id"],
         "kind": f["kind"], "style": f["style"], "runtime": f["runtime"], "year": f["year"],
         "tagline": f["tagline"] or "", "poster": poster, "still": media_url(f["still"]) or poster,
         "featured": bool(f["featured"]), "views": f["views"] or 0,
         "approved_at": f["approved_at"], "cast": film_cast(f["id"], public=not private),
         "director": credit(f["director_id"], private), "studio": credit(f["studio_id"], private),
         "series": ({"name": f["series"], "slug": f["series_slug"], "season": f["season"], "episode": f["episode"]}
                    if f["series_slug"] else None)}
    if private:
        d.update({"status": f["status"], "reject_reason": f["reject_reason"], "created_at": f["created_at"],
                  "updated_at": f["updated_at"]})
    if owner is not None:
        d["owner"] = owner
    return d


def parse_runtime(v):
    v = str(v or "").strip()
    if not v:
        return None
    m = re.match(r"^(?:(\d{1,2}):)?(\d{1,3}):(\d{2})$", v)
    if m:
        hh, mm, ss = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
        if ss > 59:
            raise Err(400, "Runtime seconds must be 00 to 59, e.g. 6:21.")
        sec = hh * 3600 + mm * 60 + ss
    elif re.match(r"^\d{1,5}$", v):
        sec = int(v)
    else:
        raise Err(400, "Write the runtime as minutes:seconds, e.g. 6:21.")
    if not 5 <= sec <= 4 * 3600:
        raise Err(400, "Runtime must be between 5 seconds and 4 hours.")
    return sec


# ---- public
@route("GET", r"/api/aiwood/meta")
def aw_meta(h):
    u = h.user()
    h.send(200, {"ok": True, "styles": STYLES, "actor_kinds": ACTOR_KINDS + ([CHILD_KIND] if is_admin(u) else []),
                 "film_kinds": FILM_KINDS, "creator_kinds": CREATOR_KINDS, "user": user_json(u)})


@route("GET", r"/api/aiwood/home")
def aw_home(h):
    c = db()
    feat = c.execute("SELECT * FROM films WHERE status='approved' ORDER BY featured DESC, approved_at DESC LIMIT 1").fetchone()
    films = c.execute("SELECT * FROM films WHERE status='approved' AND " + ONE_PER_SEASON +
                      " ORDER BY approved_at DESC LIMIT 12").fetchall()
    actors = c.execute("SELECT * FROM actors WHERE status='approved' ORDER BY featured DESC, (headshot IS NULL), "
                       "approved_at DESC LIMIT 12").fetchall()
    styles = []
    for s in STYLES:
        if s == "Other":
            continue
        n = c.execute("SELECT COUNT(*) FROM films WHERE status='approved' AND style=?", (s,)).fetchone()[0]
        p = c.execute("SELECT * FROM films WHERE status='approved' AND style=? ORDER BY featured DESC, approved_at DESC "
                      "LIMIT 1", (s,)).fetchone()
        styles.append({"name": s, "films": n, "poster": film_json(p)["still"] if p else None})
    trending = c.execute("SELECT * FROM films WHERE status='approved' AND views>0 ORDER BY views DESC, approved_at DESC "
                         "LIMIT 6").fetchall()
    docs = c.execute("SELECT * FROM films WHERE status='approved' AND kind='Documentary' ORDER BY featured DESC, "
                     "approved_at DESC LIMIT 6").fetchall()
    h.send(200, {"ok": True, "featured": film_json(feat) if feat else None, "films": [film_json(f) for f in films],
                 "documentaries": [film_json(f) for f in docs],
                 "trending": [film_json(f) for f in trending],
                 "actors": [actor_json(a) for a in actors], "styles": styles},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/films")
def aw_films(h):
    q = clean(h.q.get("q"), 60).lower()
    sql, args = "SELECT * FROM films WHERE status='approved'", []
    if h.q.get("style") in STYLES:
        sql += " AND style=?"
        args.append(h.q["style"])
    if h.q.get("kind") in FILM_KINDS:
        sql += " AND kind=?"
        args.append(h.q["kind"])
    if q:
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        sql += (" AND (lower(title) LIKE ? OR lower(tagline) LIKE ? OR id IN (SELECT fc.film_id FROM film_cast fc "
                "JOIN actors a ON a.id=fc.actor_id WHERE a.status='approved' AND (a.username LIKE ? OR lower(a.name) LIKE ?)) "
                "OR director_id IN (SELECT id FROM creators WHERE status='approved' AND (handle LIKE ? OR lower(name) LIKE ?)) "
                "OR studio_id IN (SELECT id FROM creators WHERE status='approved' AND (handle LIKE ? OR lower(name) LIKE ?)))")
        args += [like] * 8
    if not q and h.q.get("episodes") != "1":
        sql += " AND " + ONE_PER_SEASON
    sql += " ORDER BY featured DESC, approved_at DESC LIMIT 300"
    h.send(200, {"ok": True, "films": [film_json(f) for f in db().execute(sql, args)], "styles": STYLES},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/films/([a-z0-9-]{1,60})")
def aw_film(h, slug):
    f = db().execute("SELECT * FROM films WHERE slug=? AND status='approved'", (slug,)).fetchone()
    if not f:
        raise Err(404, "Film not found.")
    h.send(200, {"ok": True, "film": film_json(f)}, headers={"Cache-Control": "public, max-age=60"})


@route("POST", r"/api/aiwood/films/([a-z0-9-]{1,60})/watch")
def aw_watch(h, slug):
    """Counts a click on Watch. One count per visitor per film per 6 hours; no cookies, nothing stored about them."""
    c = db()
    f = c.execute("SELECT id FROM films WHERE slug=? AND status='approved'", (slug,)).fetchone()
    if not f:
        raise Err(404, "Film not found.")
    counted = False
    if not limited("watch", h.ip):
        key, t = (h.ip, f["id"]), time.time()
        with _watched_lock:
            if t - _watched.get(key, 0) > 6 * 3600:
                _watched[key] = t
                counted = True
            if len(_watched) > 50000:
                _watched.clear()
    if counted:
        c.execute("UPDATE films SET views=COALESCE(views,0)+1 WHERE id=?", (f["id"],))
        c.commit()
    h.send(200, {"ok": True, "counted": counted})


@route("POST", r"/api/aiwood/notify")
def aw_notify(h):
    """Email sign-up: new films every Friday ('news'), or a heads-up for one upcoming film ('soon:<slug>')."""
    d = h.body(limit=4000)
    email = clean(d.get("email"), 200).lower()
    topic = clean(d.get("topic"), 60).lower() or "news"
    if not EMAIL_RE.match(email):
        raise Err(400, "Enter a valid email address.")
    if not re.match(r"^(news|soon:[a-z0-9-]{1,50})$", topic):
        raise Err(400, "Unknown list.")
    if limited("notify", h.ip):
        raise Err(429, "Too many sign-ups from here. Try again in an hour.")
    c = db()
    cur = c.execute("INSERT OR IGNORE INTO subscribers(email,topic,created_at) VALUES(?,?,?)", (email, topic, now()))
    c.commit()
    if cur.rowcount:
        send_mail(NOTIFY, f"AIwood: new sign-up ({topic})", f"{email} joined the '{topic}' list.\n\n"
                  f"All sign-ups: {SITE}/aiwood/admin.html")
    h.send(200, {"ok": True})


@route("GET", r"/api/aiwood/actors")
def aw_actors(h):
    q = clean(h.q.get("q"), 40).lower().lstrip("@")
    sql, args = "SELECT * FROM actors WHERE status='approved'", []
    if h.q.get("style") in STYLES:
        sql += " AND (style=? OR style2=?)"
        args += [h.q["style"], h.q["style"]]
    if q:
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        sql += " AND (username LIKE ? OR lower(name) LIKE ? OR lower(bio) LIKE ?)"
        args += [like, like, like]
    sql += " ORDER BY featured DESC, (headshot IS NULL), approved_at DESC LIMIT 300"
    h.send(200, {"ok": True, "actors": [actor_json(a) for a in db().execute(sql, args)], "styles": STYLES},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/actors/([a-z0-9._]{3,20})")
def aw_actor(h, un):
    c = db()
    a = c.execute("SELECT * FROM actors WHERE username=? AND status='approved'", (un,)).fetchone()
    if not a:
        raise Err(404, "AI actor not found.")
    films = c.execute("SELECT f.*, fc.role FROM film_cast fc JOIN films f ON f.id=fc.film_id "
                      "WHERE fc.actor_id=? AND f.status='approved' ORDER BY COALESCE(f.year,0) DESC, f.approved_at DESC",
                      (a["id"],)).fetchall()
    out = []
    for f in films:
        j = film_json(f)
        j["role"] = f["role"] or ""
        out.append(j)
    posts, more = feed_page(a["id"])
    h.send(200, {"ok": True, "actor": actor_json(a), "films": out, "posts": posts, "more": more},
           headers={"Cache-Control": "public, max-age=60"})


POSTS_PAGE = 24


def post_json(p, private=False):
    d = {"id": p["id"], "image": media_url(p["image"]), "caption": p["caption"] or "", "created_at": p["created_at"]}
    if private:
        d["status"] = p["status"]
    return d


def feed_page(actor_id, before=None):
    sql, args = "SELECT * FROM actor_posts WHERE actor_id=? AND status='live'", [actor_id]
    if before:
        sql += " AND id<?"
        args.append(before)
    rows = db().execute(sql + " ORDER BY id DESC LIMIT ?", args + [POSTS_PAGE + 1]).fetchall()
    return [post_json(p) for p in rows[:POSTS_PAGE]], len(rows) > POSTS_PAGE


@route("GET", r"/api/aiwood/actors/([a-z0-9._]{3,20})/posts")
def aw_actor_posts(h, un):
    a = db().execute("SELECT id FROM actors WHERE username=? AND status='approved'", (un,)).fetchone()
    if not a:
        raise Err(404, "AI actor not found.")
    before = int(h.q["before"]) if str(h.q.get("before", "")).isdigit() else None
    posts, more = feed_page(a["id"], before)
    h.send(200, {"ok": True, "posts": posts, "more": more}, headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/username")
def aw_username(h):
    if limited("check", h.ip):
        raise Err(429, "Slow down a little and try again.")
    un = clean(h.q.get("u"), 30).lower().lstrip("@")
    prob = username_problem(un, h.user(), int(h.q["id"]) if str(h.q.get("id", "")).isdigit() else None)
    if prob and h.q.get("id", "").isdigit():
        # editing your own application keeps your username
        row = db().execute("SELECT user_id FROM actors WHERE id=? AND username=?", (int(h.q["id"]), un)).fetchone()
        u = h.user()
        if row and u and row["user_id"] == u["id"]:
            prob = None
    h.send(200, {"ok": True, "username": un, "available": prob is None, "reason": prob})


@route("GET", r"/api/media/([\w-]+\.(?:webp|png|jpg))")
def media(h, name):
    p = os.path.join(MEDIA, name)
    if not os.path.isfile(p):
        raise Err(404, "Not found.")
    ext = name.rsplit(".", 1)[1]
    with open(p, "rb") as f:
        h.send(200, raw=f.read(), ctype={"webp": "image/webp", "png": "image/png", "jpg": "image/jpeg"}[ext],
               headers={"Cache-Control": "public, max-age=2592000, immutable"})


# ---- creators
@route("GET", r"/api/aiwood/mine")
def aw_mine(h):
    u = h.need_user(verified=False)
    c = db()
    actors = c.execute("SELECT * FROM actors WHERE user_id=? ORDER BY created_at DESC", (u["id"],)).fetchall()
    films = c.execute("SELECT * FROM films WHERE user_id=? ORDER BY created_at DESC", (u["id"],)).fetchall()
    castable = c.execute("SELECT * FROM actors WHERE status='approved'" + ("" if is_admin(u) else " AND user_id=?") +
                         " ORDER BY name", () if is_admin(u) else (u["id"],)).fetchall()
    creators = c.execute("SELECT * FROM creators WHERE user_id=? ORDER BY created_at DESC", (u["id"],)).fetchall()
    credits = c.execute("SELECT * FROM creators WHERE status='approved'" + ("" if is_admin(u) else " AND user_id=?") +
                        " ORDER BY name", () if is_admin(u) else (u["id"],)).fetchall()
    h.send(200, {"ok": True, "actors": [actor_json(a, True) for a in actors], "films": [film_json(f, True) for f in films],
                 "castable": [{"username": a["username"], "name": a["name"]} for a in castable],
                 "creators": [creator_json(x, True) for x in creators],
                 "creditable": {k: [{"handle": x["handle"], "name": x["name"]} for x in credits if x["kind"] == k]
                                for k in CREDIT_KINDS},
                 "work": {x["id"]: work_list(x["id"]) for x in creators},
                 "services": SERVICES})


def read_actor_fields(d, user, actor_id=None, keep_username=None, keep_kind=None):
    f = {"username": clean(d.get("username"), 30).lower().lstrip("@"), "name": clean(d.get("name"), 40),
         "kind": clean(d.get("kind"), 30), "style": clean(d.get("style"), 30), "bio": clean(d.get("bio"), 160),
         "style2": clean(d.get("style2"), 30) or None}
    if keep_username is None or f["username"] != keep_username:
        prob = username_problem(f["username"], user, actor_id)
        if prob:
            raise Err(400, prob)
    if len(f["name"]) < 2:
        raise Err(400, "Give your AI actor a screen name.")
    child = f["kind"] == CHILD_KIND
    if child and not (is_admin(user) or keep_kind == CHILD_KIND):
        raise Err(400, "Only Void AI Studios can register child characters.")
    if f["kind"] not in ACTOR_KINDS and not child:
        raise Err(400, "Pick what you're casting: AI actor, AI actress or AI performer.")
    if f["style"] not in STYLES:
        raise Err(400, "Pick a style.")
    if f["style2"] and (f["style2"] not in STYLES or f["style2"] == f["style"]):
        f["style2"] = None
    if child:
        if not (d.get("not_real_person") and d.get("rights")):
            raise Err(400, "Please confirm: not a real person, and you have the rights.")
    elif not (d.get("not_real_person") and d.get("adult") and d.get("rights")):
        raise Err(400, "Please confirm all three declarations: not a real person, clearly an adult, and you have the rights.")
    return f


IMG_FIELDS = ("headshot", "front", "side", "body")


@route("POST", r"/api/aiwood/actors")
def aw_apply(h):
    u = h.need_user()
    if limited("apply", h.ip):
        raise Err(429, "Too many applications. Try again later.")
    d = h.body(limit=20_000_000)
    f = read_actor_fields(d, u)
    if not d.get("headshot"):
        raise Err(400, "Add a headshot. It's the photo shown on the profile.")
    c = db()
    pending = c.execute("SELECT COUNT(*) FROM actors WHERE user_id=? AND status='pending'", (u["id"],)).fetchone()[0]
    if pending >= 3 and not is_admin(u):
        raise Err(400, f"You have {pending} AI actors waiting for review. Wait for those first.")
    saved = {}
    try:
        for k in IMG_FIELDS:
            if d.get(k):
                saved[k] = save_image(d[k], "actor")
    except ValueError as e:
        for n in saved.values():
            drop_media(n)
        raise Err(400, f"{e}")
    t = now()
    try:
        cur = c.execute("INSERT INTO actors(username,user_id,name,kind,style,style2,bio,headshot,front,side,body,declared_at,"
                        "status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'pending',?,?)",
                        (f["username"], u["id"], f["name"], f["kind"], f["style"], f["style2"], f["bio"], saved.get("headshot"),
                         saved.get("front"), saved.get("side"), saved.get("body"), t, t, t))
        c.commit()
    except sqlite3.IntegrityError:
        for n in saved.values():
            drop_media(n)
        raise Err(400, f"@{f['username']} was just taken. Try another.")
    send_mail(NOTIFY, f"AIwood casting: @{f['username']} to review",
              f"{u['name']} <{u['email']}> applied to register an AI actor.\n\n@{f['username']} · {f['name']} · "
              f"{f['kind']} · {f['style']}\n{f['bio']}\n\nReview: {SITE}/aiwood/admin.html")
    h.send(200, {"ok": True, "actor": actor_json(c.execute("SELECT * FROM actors WHERE id=?", (cur.lastrowid,)).fetchone(), True)})


def own_row(h, table, rid):
    u = h.need_user()
    row = db().execute(f"SELECT * FROM {table} WHERE id=?", (int(rid),)).fetchone()
    if not row or (row["user_id"] != u["id"] and not is_admin(u)):
        raise Err(404, "Not found.")
    return u, row


@route("POST", r"/api/aiwood/actors/(\d+)/update")
def aw_actor_update(h, aid):
    u, a = own_row(h, "actors", aid)
    d = h.body(limit=20_000_000)
    f = read_actor_fields(d, u, a["id"], keep_username=a["username"], keep_kind=a["kind"])
    if a["status"] == "approved" and f["username"] != a["username"] and not is_admin(u):
        raise Err(400, "A Selected actor's @username can't be changed. Email us if you need this.")
    c = db()
    saved, old = {}, []
    try:
        for k in IMG_FIELDS:
            if d.get(k):
                saved[k] = save_image(d[k], "actor")
                old.append(a[k])
            elif d.get("remove_" + k) and k != "headshot":
                saved[k] = None
                old.append(a[k])
    except ValueError as e:
        for n in saved.values():
            drop_media(n)
        raise Err(400, f"{e}")
    status = a["status"] if is_admin(u) and a["user_id"] != u["id"] else "pending"
    sets = "username=?,name=?,kind=?,style=?,style2=?,bio=?,status=?,reject_reason=NULL,updated_at=?,declared_at=?"
    args = [f["username"], f["name"], f["kind"], f["style"], f["style2"], f["bio"], status, now(), now()]
    for k, v in saved.items():
        sets += f",{k}=?"
        args.append(v)
    try:
        c.execute(f"UPDATE actors SET {sets} WHERE id=?", args + [a["id"]])
        c.commit()
    except sqlite3.IntegrityError:
        for n in saved.values():
            drop_media(n)
        raise Err(400, f"@{f['username']} is taken.")
    for n in old:
        drop_media(n)
    if status == "pending" and a["status"] != "pending":
        send_mail(NOTIFY, f"AIwood casting: @{f['username']} edited, to review",
                  f"{u['email']} edited an AI actor.\n\nReview: {SITE}/aiwood/admin.html")
    h.send(200, {"ok": True, "actor": actor_json(c.execute("SELECT * FROM actors WHERE id=?", (a["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/actors/(\d+)/delete")
def aw_actor_delete(h, aid):
    u, a = own_row(h, "actors", aid)
    if a["original"] and not is_admin(u):
        raise Err(403, "Void Originals can't be deleted.")
    for k in IMG_FIELDS:
        drop_media(a[k])
    drop_media(a["pending_headshot"])
    drop_posts(a["id"])
    db().execute("DELETE FROM actors WHERE id=?", (a["id"],))
    db().commit()
    h.send(200, {"ok": True})


def read_film_fields(d, user):
    f = {"title": clean(d.get("title"), 80), "url": clean(d.get("url"), 300), "kind": clean(d.get("kind"), 30),
         "style": clean(d.get("style"), 30), "tagline": clean(d.get("tagline"), 140)}
    if len(f["title"]) < 2:
        raise Err(400, "Give the film a title.")
    if not valid_url(f["url"]) or (urllib.parse.urlsplit(f["url"]).hostname or "").lower() not in FILM_HOSTS:
        raise Err(400, "Link to the film on YouTube, Vimeo, X, Instagram or TikTok.")
    if f["kind"] not in FILM_KINDS:
        raise Err(400, "Pick what kind of film it is.")
    if f["style"] not in STYLES:
        raise Err(400, "Pick a style.")
    f["runtime"] = parse_runtime(d.get("runtime"))
    yr = str(d.get("year") or "").strip()
    if yr:
        if not re.match(r"^\d{4}$", yr) or not 1990 <= int(yr) <= int(time.strftime("%Y")) + 1:
            raise Err(400, "Enter the year it came out, e.g. 2026.")
        f["year"] = int(yr)
    else:
        f["year"] = None
    cast, seen = [], set()
    for item in (d.get("cast") or [])[:12]:
        if not isinstance(item, dict):
            continue
        un = clean(item.get("username"), 30).lower().lstrip("@")
        if not un or un in seen:
            continue
        a = db().execute("SELECT * FROM actors WHERE username=? AND status='approved'", (un,)).fetchone()
        if not a:
            raise Err(400, f"@{un} isn't a Selected AI actor.")
        if a["user_id"] != user["id"] and not is_admin(user):
            raise Err(400, f"You can only credit AI actors you registered. @{un} belongs to someone else.")
        seen.add(un)
        cast.append((a["id"], clean(item.get("role"), 40)))
    f["cast"] = cast
    for k in CREDIT_KINDS:
        hd = clean(d.get(k), 30).lower().lstrip("@")
        f[k + "_id"] = None
        if not hd:
            continue
        r = db().execute("SELECT * FROM creators WHERE handle=? AND kind=? AND status='approved'", (hd, k)).fetchone()
        if not r:
            raise Err(400, f"@{hd} isn't a Selected {CREATOR_KINDS[k].lower()} on AIwood.")
        if r["user_id"] != user["id"] and not is_admin(user):
            raise Err(400, f"You can only credit your own {CREATOR_KINDS[k].lower()} profile.")
        f[k + "_id"] = r["id"]
    return f


def write_cast(film_id, cast):
    c = db()
    c.execute("DELETE FROM film_cast WHERE film_id=?", (film_id,))
    for k, (aid, role) in enumerate(cast):
        c.execute("INSERT INTO film_cast(film_id,actor_id,role,ord) VALUES(?,?,?,?)", (film_id, aid, role, k))


@route("POST", r"/api/aiwood/films")
def aw_film_submit(h):
    u = h.need_user()
    if limited("submit", h.ip):
        raise Err(429, "Too many submissions. Try again later.")
    d = h.body(limit=6_000_000)
    f = read_film_fields(d, u)
    c = db()
    pending = c.execute("SELECT COUNT(*) FROM films WHERE user_id=? AND status='pending'", (u["id"],)).fetchone()[0]
    if pending >= MAX_PENDING and not is_admin(u):
        raise Err(400, f"You have {pending} films waiting for review. Wait for those first.")
    if c.execute("SELECT 1 FROM films WHERE lower(url)=lower(?) AND status!='rejected'", (f["url"],)).fetchone():
        raise Err(400, "That film is already listed or waiting for review.")
    poster = None
    if d.get("poster"):
        try:
            poster = save_image(d["poster"], "poster", max_side=1600)
        except ValueError as e:
            raise Err(400, str(e))
    t = now()
    cur = c.execute("INSERT INTO films(slug,user_id,title,url,youtube_id,kind,style,runtime,year,tagline,poster,status,"
                    "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,'pending',?,?)",
                    (unique_film_slug(f["title"]), u["id"], f["title"], f["url"], youtube_id(f["url"]), f["kind"],
                     f["style"], f["runtime"], f["year"], f["tagline"], poster, t, t))
    write_cast(cur.lastrowid, f["cast"])
    c.execute("UPDATE films SET director_id=?, studio_id=? WHERE id=?", (f["director_id"], f["studio_id"], cur.lastrowid))
    c.commit()
    send_mail(NOTIFY, f"AIwood: new film to review: {f['title']}",
              f"{u['name']} <{u['email']}> submitted a film.\n\n{f['title']} · {f['kind']} · {f['style']}\n{f['url']}\n\n"
              f"Review: {SITE}/aiwood/admin.html")
    h.send(200, {"ok": True, "film": film_json(c.execute("SELECT * FROM films WHERE id=?", (cur.lastrowid,)).fetchone(), True)})


@route("POST", r"/api/aiwood/films/(\d+)/update")
def aw_film_update(h, fid):
    u, fr = own_row(h, "films", fid)
    d = h.body(limit=6_000_000)
    f = read_film_fields(d, u)
    c = db()
    poster, old = fr["poster"], None
    if d.get("poster"):
        try:
            poster = save_image(d["poster"], "poster", max_side=1600)
        except ValueError as e:
            raise Err(400, str(e))
        old = fr["poster"]
    elif d.get("remove_poster"):
        poster, old = None, fr["poster"]
    status = fr["status"] if is_admin(u) and fr["user_id"] != u["id"] else "pending"
    c.execute("UPDATE films SET title=?,url=?,youtube_id=?,kind=?,style=?,runtime=?,year=?,tagline=?,poster=?,status=?,"
              "reject_reason=NULL,updated_at=?,slug=? WHERE id=?",
              (f["title"], f["url"], youtube_id(f["url"]), f["kind"], f["style"], f["runtime"], f["year"], f["tagline"],
               poster, status, now(), unique_film_slug(f["title"], fr["id"]), fr["id"]))
    write_cast(fr["id"], f["cast"])
    c.execute("UPDATE films SET director_id=?, studio_id=? WHERE id=?", (f["director_id"], f["studio_id"], fr["id"]))
    c.commit()
    drop_media(old)
    if status == "pending" and fr["status"] != "pending":
        send_mail(NOTIFY, f"AIwood: edited film to review: {f['title']}", f"Review: {SITE}/aiwood/admin.html")
    h.send(200, {"ok": True, "film": film_json(c.execute("SELECT * FROM films WHERE id=?", (fr["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/films/(\d+)/delete")
def aw_film_delete(h, fid):
    _, f = own_row(h, "films", fid)
    drop_media(f["poster"])
    drop_media(f["still"])
    db().execute("DELETE FROM films WHERE id=?", (f["id"],))
    db().commit()
    h.send(200, {"ok": True})


# ---- owners: description and feed (22 Nov 2026)
# Whoever owns an AI actor (the creator who registered it, or someone an admin transferred it to) gets a studio
# page at /aiwood/studio.html to edit the character description and post as many photos as they like to its feed.
def drop_posts(actor_id):
    for p in db().execute("SELECT image FROM actor_posts WHERE actor_id=?", (actor_id,)).fetchall():
        drop_media(p["image"])


def own_actor(h, aid):
    return own_row(h, "actors", aid)


@route("GET", r"/api/aiwood/studio")
def aw_studio_list(h):
    u = h.need_user()
    rows = db().execute("SELECT * FROM actors WHERE user_id=? ORDER BY name", (u["id"],)).fetchall()
    h.send(200, {"ok": True, "actors": [actor_json(a, True) for a in rows], "admin": is_admin(u)})


@route("GET", r"/api/aiwood/studio/([a-z0-9._]{3,20})")
def aw_studio(h, un):
    u = h.need_user()
    c = db()
    a = c.execute("SELECT * FROM actors WHERE username=?", (un,)).fetchone()
    if not a or (a["user_id"] != u["id"] and not is_admin(u)):
        raise Err(404, "You don't manage this AI actor. Sign in with the email it was given to.")
    posts = c.execute("SELECT * FROM actor_posts WHERE actor_id=? ORDER BY id DESC LIMIT 1000", (a["id"],)).fetchall()
    h.send(200, {"ok": True, "actor": actor_json(a, True), "posts": [post_json(p, True) for p in posts],
                 "admin": is_admin(u)})


@route("POST", r"/api/aiwood/actors/(\d+)/about")
def aw_about(h, aid):
    u, a = own_actor(h, aid)
    d = h.body(limit=20000)
    bio, about = clean(d.get("bio"), 160), clean(d.get("about"), 1500, multiline=True)
    c = db()
    held = a["kind"] == CHILD_KIND and not is_admin(u)
    if held:
        c.execute("UPDATE actors SET pending_bio=?, pending_about=?, pending_at=? WHERE id=?", (bio, about, now(), a["id"]))
    else:
        c.execute("UPDATE actors SET bio=?, about=?, pending_bio=NULL, pending_about=NULL, updated_at=?, "
                  "pending_at=CASE WHEN pending_headshot IS NULL THEN NULL ELSE pending_at END WHERE id=?",
                  (bio, about, now(), a["id"]))
    c.commit()
    if not is_admin(u):
        send_mail(NOTIFY, f"AIwood: @{a['username']} description {'to review' if held else 'changed'}",
                  f"{u['email']} {'wants to change' if held else 'changed'} the description of @{a['username']}.\n\n"
                  f"Short line: {bio}\n\nDescription:\n{about}\n\n"
                  + (f"Approve or discard: {SITE}/aiwood/admin.html#posts" if held else
                     f"Profile: {SITE}/aiwood/actor.html?u={a['username']}"))
    h.send(200, {"ok": True, "held": held,
                 "actor": actor_json(c.execute("SELECT * FROM actors WHERE id=?", (a["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/actors/(\d+)/headshot")
def aw_headshot(h, aid):
    """The owner changes the profile picture from the studio. Child characters' new pictures wait for review."""
    u, a = own_actor(h, aid)
    if a["status"] != "approved":
        raise Err(400, "You can change the picture once the AI actor is Selected.")
    if limited("post", h.ip) and not is_admin(u):
        raise Err(429, "Too many uploads this hour. Try again later.")
    d = h.body(limit=8_000_000)
    try:
        name = save_image(d.get("image"), "actor")
    except ValueError as e:
        raise Err(400, str(e))
    held = a["kind"] == CHILD_KIND and not is_admin(u)
    c = db()
    if held:
        c.execute("UPDATE actors SET pending_headshot=?, pending_at=? WHERE id=?", (name, now(), a["id"]))
        old = a["pending_headshot"]
    else:
        c.execute("UPDATE actors SET headshot=?, updated_at=? WHERE id=?", (name, now(), a["id"]))
        old = a["headshot"]
    c.commit()
    drop_media(old)
    if not is_admin(u):
        send_mail(NOTIFY, f"AIwood: @{a['username']} profile picture {'to review' if held else 'changed'}",
                  f"{u['email']} {'wants to change' if held else 'changed'} the profile picture of @{a['username']}.\n\n"
                  + (f"Approve or discard: {SITE}/aiwood/admin.html#posts" if held else
                     f"Profile: {SITE}/aiwood/actor.html?u={a['username']}"))
    h.send(200, {"ok": True, "held": held,
                 "actor": actor_json(c.execute("SELECT * FROM actors WHERE id=?", (a["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/actors/(\d+)/posts")
def aw_post(h, aid):
    u, a = own_actor(h, aid)
    if a["status"] != "approved":
        raise Err(400, "The feed opens once the AI actor is Selected.")
    if limited("post", h.ip) and not is_admin(u):
        raise Err(429, "That's a lot of photos for one hour. Take a break and post the rest later.")
    d = h.body(limit=8_000_000)
    try:
        name = save_image(d.get("image"), "post", max_side=1600)
    except ValueError as e:
        raise Err(400, str(e))
    held = a["kind"] == CHILD_KIND and not is_admin(u)
    c = db()
    recent = c.execute("SELECT 1 FROM actor_posts WHERE actor_id=? AND status='pending' AND created_at>?",
                       (a["id"], now() - 900)).fetchone()
    cur = c.execute("INSERT INTO actor_posts(actor_id,user_id,image,caption,status,created_at) VALUES(?,?,?,?,?,?)",
                    (a["id"], u["id"], name, clean(d.get("caption"), 300), "pending" if held else "live", now()))
    c.commit()
    if held and not recent:
        send_mail(NOTIFY, f"AIwood: new photos for @{a['username']} to review",
                  f"{u['email']} posted to @{a['username']}'s feed. Child characters' photos wait for you.\n\n"
                  f"Review: {SITE}/aiwood/admin.html#posts")
    h.send(200, {"ok": True, "held": held,
                 "post": post_json(c.execute("SELECT * FROM actor_posts WHERE id=?", (cur.lastrowid,)).fetchone(), True)})


@route("POST", r"/api/aiwood/posts/(\d+)/delete")
def aw_post_delete(h, pid):
    u = h.need_user()
    c = db()
    p = c.execute("SELECT p.*, a.user_id AS owner FROM actor_posts p JOIN actors a ON a.id=p.actor_id WHERE p.id=?",
                  (int(pid),)).fetchone()
    if not p or (p["owner"] != u["id"] and not is_admin(u)):
        raise Err(404, "Not found.")
    drop_media(p["image"])
    c.execute("DELETE FROM actor_posts WHERE id=?", (p["id"],))
    c.commit()
    h.send(200, {"ok": True})


@route("GET", r"/api/aiwood/manage")
def aw_manage(h):
    """The link in the 'you've been given an AI actor' email: signs the person in and opens the studio."""
    un = clean(h.q.get("u"), 30).lower()
    un = un if USERNAME_RE.match(un) else ""
    uid = take_token(h.q.get("token"), "manage")
    if not uid:
        return h.redirect("/account.html?error=manage&next=" + urllib.parse.quote("/aiwood/studio.html", safe=""))
    c = db()
    u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u or u["banned"]:
        return h.redirect("/account.html?error=banned")
    c.execute("UPDATE users SET verified_at=COALESCE(verified_at, ?) WHERE id=?", (now(), uid))
    c.commit()
    h.start_session(uid)
    h.redirect("/aiwood/studio.html?" + (f"u={un}&" if un else "") + "welcome=1")


# ---- directors and AI film production houses (23 Nov 2026)
# Real people and companies register a profile under an @handle. An admin reviews it; once Selected it gets a public
# page and can be credited on the owner's films as "Directed by" or "A … production".
def creator_json(r, private=False, owner=None):
    d = {"id": r["id"], "handle": r["handle"], "kind": r["kind"], "kind_label": CREATOR_KINDS.get(r["kind"], ""),
         "name": r["name"], "bio": r["bio"] or "", "website": r["website"] or "", "city": r["city"] or "",
         "logo": media_url(r["logo"]), "featured": bool(r["featured"]), "approved_at": r["approved_at"],
         "hire": bool(r["hire"]), "services": [x for x in (r["services"] or "").split("|") if x],
         "rate": r["rate"] or ""}
    if private:
        d.update({"status": r["status"], "reject_reason": r["reject_reason"], "created_at": r["created_at"],
                  "updated_at": r["updated_at"]})
    if owner is not None:
        d["owner"] = owner
    return d


def handle_problem(hd, user=None, cid=None):
    if not USERNAME_RE.match(hd or ""):
        return "Use 3 to 20 lowercase letters, numbers, dots or underscores (not at the start or end, and not two in a row)."
    if hd in RESERVED and not is_admin(user):
        return f"@{hd} is reserved."
    row = db().execute("SELECT id FROM creators WHERE handle=?", (hd,)).fetchone()
    if row and row["id"] != cid:
        return f"@{hd} is taken."
    return None


def read_creator_fields(d, user, cid=None, keep=None):
    f = {"handle": clean(d.get("handle"), 30).lower().lstrip("@"), "kind": clean(d.get("kind"), 20),
         "name": clean(d.get("name"), 60), "bio": clean(d.get("bio"), 400, multiline=True),
         "website": clean(d.get("website"), 300), "city": clean(d.get("city"), 60)}
    if keep is None or f["handle"] != keep:
        prob = handle_problem(f["handle"], user, cid)
        if prob:
            raise Err(400, prob)
    if f["kind"] not in CREATOR_KINDS:
        raise Err(400, "Choose Director, Production house or AI creator.")
    if len(f["name"]) < 2:
        raise Err(400, "Enter the name shown in credits.")
    if f["website"] and not valid_url(f["website"]):
        raise Err(400, "The website must be a full link, e.g. https://yourstudio.com")
    if not d.get("represent"):
        raise Err(400, "Confirm this is you, or a company you're allowed to represent.")
    return f


@route("GET", r"/api/aiwood/creators")
def aw_creators(h):
    sql, args = "SELECT * FROM creators WHERE status='approved'", []
    if h.q.get("kind") in CREATOR_KINDS:
        sql += " AND kind=?"
        args.append(h.q["kind"])
    if h.q.get("hire") == "1":
        sql += " AND hire=1"
    if h.q.get("service") in SERVICES:
        sql += " AND ('|' || COALESCE(services,'') || '|') LIKE ?"
        args.append("%|" + h.q["service"] + "|%")
    q = clean(h.q.get("q"), 40).lower().lstrip("@")
    if q:
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        sql += " AND (handle LIKE ? OR lower(name) LIKE ? OR lower(city) LIKE ?)"
        args += [like, like, like]
    rows = db().execute(sql + " ORDER BY featured DESC, (logo IS NULL), approved_at DESC LIMIT 300", args).fetchall()
    h.send(200, {"ok": True, "creators": [creator_json(r) for r in rows], "kinds": CREATOR_KINDS, "services": SERVICES},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/creators/([a-z0-9._]{3,20})")
def aw_creator(h, hd):
    c = db()
    r = c.execute("SELECT * FROM creators WHERE handle=? AND status='approved'", (hd,)).fetchone()
    if not r:
        raise Err(404, "Not found on AIwood.")
    films = c.execute("SELECT * FROM films WHERE status='approved' AND (director_id=? OR studio_id=?) "
                      "ORDER BY COALESCE(year,0) DESC, approved_at DESC", (r["id"], r["id"])).fetchall()
    series = c.execute("SELECT series, series_slug, COUNT(DISTINCT season) seasons, COUNT(*) episodes FROM films "
                       "WHERE status='approved' AND series_slug IS NOT NULL AND (director_id=? OR studio_id=? OR "
                       "(user_id=? AND user_id IS NOT NULL)) GROUP BY series_slug ORDER BY MAX(approved_at) DESC",
                       (r["id"], r["id"], r["user_id"])).fetchall()
    h.send(200, {"ok": True, "creator": creator_json(r), "films": [film_json(f) for f in films],
                 "work": work_list(r["id"]), "series": [series_card(x["series_slug"]) for x in series]},
           headers={"Cache-Control": "public, max-age=60"})


@route("GET", r"/api/aiwood/handle")
def aw_handle(h):
    if limited("check", h.ip):
        raise Err(429, "Slow down a little and try again.")
    hd = clean(h.q.get("h"), 30).lower().lstrip("@")
    cid = int(h.q["id"]) if str(h.q.get("id", "")).isdigit() else None
    prob = handle_problem(hd, h.user(), cid)
    h.send(200, {"ok": True, "handle": hd, "available": prob is None, "reason": prob})


@route("POST", r"/api/aiwood/creators")
def aw_creator_apply(h):
    u = h.need_user()
    if limited("apply", h.ip):
        raise Err(429, "Too many applications. Try again later.")
    d = h.body(limit=8_000_000)
    f = read_creator_fields(d, u)
    c = db()
    if c.execute("SELECT COUNT(*) FROM creators WHERE user_id=? AND status='pending'", (u["id"],)).fetchone()[0] >= 3 \
            and not is_admin(u):
        raise Err(400, "You have 3 profiles waiting for review. Wait for those first.")
    logo = None
    if d.get("logo"):
        try:
            logo = save_image(d["logo"], "creator", max_side=800)
        except ValueError as e:
            raise Err(400, str(e))
    t = now()
    try:
        cur = c.execute("INSERT INTO creators(handle,user_id,kind,name,bio,website,city,logo,status,created_at,updated_at) "
                        "VALUES(?,?,?,?,?,?,?,?,'pending',?,?)",
                        (f["handle"], u["id"], f["kind"], f["name"], f["bio"], f["website"], f["city"], logo, t, t))
        c.commit()
    except sqlite3.IntegrityError:
        drop_media(logo)
        raise Err(400, f"@{f['handle']} was just taken. Try another.")
    send_mail(NOTIFY, f"AIwood: new {CREATOR_KINDS[f['kind']].lower()} to review: @{f['handle']}",
              f"{u['name']} <{u['email']}> registered {f['name']} (@{f['handle']}) as a {CREATOR_KINDS[f['kind']].lower()}."
              f"\n{f['city']}\n{f['website']}\n{f['bio']}\n\nReview: {SITE}/aiwood/admin.html#creators")
    h.send(200, {"ok": True, "creator": creator_json(c.execute("SELECT * FROM creators WHERE id=?", (cur.lastrowid,)).fetchone(), True)})


@route("POST", r"/api/aiwood/creators/(\d+)/update")
def aw_creator_update(h, cid):
    u, r = own_row(h, "creators", cid)
    d = h.body(limit=8_000_000)
    f = read_creator_fields(d, u, r["id"], keep=r["handle"])
    if r["status"] == "approved" and f["handle"] != r["handle"] and not is_admin(u):
        raise Err(400, "A live profile's @handle can't be changed. Email us if you need this.")
    logo, old = r["logo"], None
    if d.get("logo"):
        try:
            logo = save_image(d["logo"], "creator", max_side=800)
        except ValueError as e:
            raise Err(400, str(e))
        old = r["logo"]
    status = r["status"] if is_admin(u) and r["user_id"] != u["id"] else "pending"
    c = db()
    c.execute("UPDATE creators SET handle=?,kind=?,name=?,bio=?,website=?,city=?,logo=?,status=?,reject_reason=NULL,"
              "updated_at=? WHERE id=?", (f["handle"], f["kind"], f["name"], f["bio"], f["website"], f["city"], logo,
                                          status, now(), r["id"]))
    c.commit()
    drop_media(old)
    if status == "pending" and r["status"] != "pending":
        send_mail(NOTIFY, f"AIwood: @{f['handle']} edited, to review", f"Review: {SITE}/aiwood/admin.html#creators")
    h.send(200, {"ok": True, "creator": creator_json(c.execute("SELECT * FROM creators WHERE id=?", (r["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/creators/(\d+)/delete")
def aw_creator_delete(h, cid):
    _, r = own_row(h, "creators", cid)
    c = db()
    drop_media(r["logo"])
    c.execute("UPDATE films SET director_id=NULL WHERE director_id=?", (r["id"],))
    c.execute("UPDATE films SET studio_id=NULL WHERE studio_id=?", (r["id"],))
    c.execute("DELETE FROM creator_work WHERE creator_id=?", (r["id"],))
    c.execute("DELETE FROM creators WHERE id=?", (r["id"],))
    c.commit()
    h.send(200, {"ok": True})


# ---- Nisha's inbox: business briefs from the site guide (23 Nov 2026)
LEAD_TOPICS = {"ad": "Ad film", "partner": "Partnership", "studio": "Production house", "press": "Press", "other": "Other",
               "hire": "Hire a creator"}


@route("POST", r"/api/leads")
def lead(h):
    d = h.body(limit=8000)
    email = clean(d.get("email"), 200).lower()
    if not EMAIL_RE.match(email):
        raise Err(400, "Enter a valid email so Nisha's team can reply.")
    topic = d.get("topic") if d.get("topic") in LEAD_TOPICS else "other"
    f = {"name": clean(d.get("name"), 80), "company": clean(d.get("company"), 120), "budget": clean(d.get("budget"), 60),
         "timeline": clean(d.get("timeline"), 60), "message": clean(d.get("message"), 1500, multiline=True),
         "lang": "ja" if d.get("lang") == "ja" else "en", "page": clean(d.get("page"), 120)}
    if limited("lead", h.ip):
        raise Err(429, "Too many messages from here. Please email hello@voidai.studio instead.")
    c = db()
    c.execute("INSERT INTO leads(topic,name,email,company,budget,timeline,message,lang,page,created_at) "
              "VALUES(?,?,?,?,?,?,?,?,?,?)", (topic, f["name"], email, f["company"], f["budget"], f["timeline"],
                                             f["message"], f["lang"], f["page"], now()))
    c.commit()
    send_mail(NOTIFY, f"Nisha's inbox: {LEAD_TOPICS[topic]} from {f['name'] or email}",
              f"A visitor left a brief with Nisha on voidai.studio.\n\nTopic: {LEAD_TOPICS[topic]}\nName: {f['name']}\n"
              f"Email: {email}\nCompany: {f['company']}\nBudget: {f['budget']}\nTimeline: {f['timeline']}\n"
              f"Language: {'Japanese' if f['lang'] == 'ja' else 'English'}\nPage: {f['page']}\n\n{f['message']}\n\n"
              f"Reply to them at {email}. All briefs: {SITE}/aiwood/admin.html#leads")
    h.send(200, {"ok": True})


@route("GET", r"/api/admin/leads")
def admin_leads(h):
    h.need_admin()
    rows = db().execute("SELECT l.*, c.handle AS creator FROM leads l LEFT JOIN creators c ON c.id=l.creator_id "
                        "ORDER BY l.id DESC LIMIT 500").fetchall()
    h.send(200, {"ok": True, "topics": LEAD_TOPICS, "leads": [dict(r) for r in rows]})


# ---- admin
@route("GET", r"/api/admin/aiwood")
def aw_admin_list(h):
    h.need_admin()
    kind = h.q.get("type", "actors")
    kind = kind if kind in ("actors", "films", "creators") else "actors"
    st = h.q.get("status", "pending")
    st = st if st in ("pending", "approved", "rejected") else "pending"
    c = db()
    rows = c.execute(f"SELECT t.*, u.email AS owner_email, u.name AS owner_name FROM {kind} t LEFT JOIN users u "
                     f"ON u.id=t.user_id WHERE t.status=? ORDER BY t.updated_at DESC LIMIT 500", (st,)).fetchall()
    counts = {}
    for k in ("actors", "films", "creators"):
        counts[k] = {r["status"]: r["n"] for r in c.execute(f"SELECT status, COUNT(*) n FROM {k} GROUP BY status")}
    counts["posts"] = {"pending": c.execute("SELECT COUNT(*) FROM actor_posts WHERE status='pending'").fetchone()[0] +
                       c.execute("SELECT COUNT(*) FROM actors WHERE pending_at IS NOT NULL").fetchone()[0]}
    fn = {"actors": actor_json, "films": film_json, "creators": creator_json}[kind]
    h.send(200, {"ok": True, "type": kind, "counts": counts, "items": [
        fn(r, True, owner={"email": r["owner_email"], "name": r["owner_name"]} if r["owner_email"] else None)
        for r in rows]})


@route("GET", r"/api/admin/aiwood/subscribers")
def aw_admin_subs(h):
    h.need_admin()
    rows = db().execute("SELECT email, topic, created_at FROM subscribers ORDER BY created_at DESC LIMIT 5000").fetchall()
    h.send(200, {"ok": True, "subscribers": [dict(r) for r in rows]})


@route("POST", r"/api/admin/aiwood/(actors|films|creators)/(\d+)/(approve|reject|feature|unfeature|delete)")
def aw_admin_act(h, kind, rid, act):
    h.need_admin()
    review_action(kind, int(rid), act, h.body().get("reason"))
    h.send(200, {"ok": True})


def review_action(kind, rid, act, reason=None):
    """Approve / reject / feature / unfeature / delete an AI actor, film or director/studio. Used by the admin page and
    by the void-admin tool on the server, so both send the same emails."""
    c = db()
    r = c.execute(f"SELECT * FROM {kind} WHERE id=?", (rid,)).fetchone()
    if not r:
        raise Err(404, "Not found.")
    label = {"actors": lambda: f"@{r['username']}", "films": lambda: r["title"],
             "creators": lambda: f"@{r['handle']}"}[kind]()
    link = {"actors": lambda: f"{SITE}/aiwood/actor.html?u={r['username']}",
            "films": lambda: f"{SITE}/aiwood/film.html?f={r['slug']}",
            "creators": lambda: f"{SITE}/aiwood/creator.html?c={r['handle']}"}[kind]()
    if act == "approve":
        c.execute(f"UPDATE {kind} SET status='approved', reject_reason=NULL, approved_at=COALESCE(approved_at, ?) "
                  "WHERE id=?", (now(), r["id"]))
        if r["status"] != "approved":
            mail_owner(r, f"{label} is Selected on AIwood" if kind == "actors" else f"{label} is live on AIwood",
                       (f"Good news: your AI actor {label} passed casting and is now Selected on AIwood.\n\n{link}"
                        if kind == "actors" else
                        f"Good news: your profile {label} is now live on AIwood. You can credit it on your films.\n\n{link}"
                        if kind == "creators" else f"Good news: {label} is now listed on AIwood.\n\n{link}"))
    elif act == "reject":
        reason = clean(reason, 300) or "It doesn't meet the casting rules right now."
        c.execute(f"UPDATE {kind} SET status='rejected', reject_reason=?, featured=0 WHERE id=?", (reason, r["id"]))
        mail_owner(r, f"About your AIwood application: {label}",
                   f"We couldn't select {label} on AIwood.\n\nReason: {reason}\n\n"
                   f"You can edit it and send it again: {SITE}/aiwood/casting.html")
    elif act in ("feature", "unfeature"):
        c.execute(f"UPDATE {kind} SET featured=? WHERE id=?", (1 if act == "feature" else 0, r["id"]))
    elif act == "delete":
        if kind == "actors":
            for k in IMG_FIELDS:
                drop_media(r[k])
            drop_posts(r["id"])
        elif kind == "creators":
            drop_media(r["logo"])
            c.execute("UPDATE films SET director_id=NULL WHERE director_id=?", (r["id"],))
            c.execute("UPDATE films SET studio_id=NULL WHERE studio_id=?", (r["id"],))
            c.execute("DELETE FROM creator_work WHERE creator_id=?", (r["id"],))
        else:
            drop_media(r["poster"])
        c.execute(f"DELETE FROM {kind} WHERE id=?", (r["id"],))
    c.commit()


@route("POST", r"/api/admin/aiwood/actors/(\d+)/transfer")
def aw_admin_transfer(h, aid):
    """Give an AI actor to someone by email. They get an email with a link that signs them in and opens the studio,
    where they edit the description and post to the feed. An empty email hands it back to Void AI Studios."""
    h.need_admin()
    d = h.body()
    c = db()
    a = c.execute("SELECT * FROM actors WHERE id=?", (int(aid),)).fetchone()
    if not a:
        raise Err(404, "Not found.")
    email = clean(d.get("email"), 200).lower()
    if not email:
        c.execute("UPDATE actors SET user_id=NULL WHERE id=?", (a["id"],))
        c.commit()
        return h.send(200, {"ok": True, "owner": None})
    if not EMAIL_RE.match(email):
        raise Err(400, "Enter a valid email address.")
    u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if u and u["banned"]:
        raise Err(400, "That account is suspended.")
    if not u:
        name = clean(d.get("name"), 80) or email.split("@")[0]
        c.execute("INSERT INTO users(email,name,created_at) VALUES(?,?,?)", (email, name, now()))
        u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    c.execute("UPDATE actors SET user_id=? WHERE id=?", (u["id"], a["id"]))
    c.commit()
    tok = new_token(u["id"], "manage", 24 * 14)
    link = f"{SITE}/api/aiwood/manage?token={tok}&u={a['username']}"
    who = "her" if a["kind"] in ("AI actress",) else "them"
    sign_in = ("Next time, sign in at " + f"{SITE}/account.html with this email" +
               (" (or use 'Forgot password' to set a password)." if not u["pw_hash"] and not u["google_sub"] else "."))
    send_mail(email, f"You've been given {a['name']} (@{a['username']}) on AIwood",
              f"Hi {u['name'] or 'there'},\n\nVoid AI Studios has handed you the AI actor {a['name']} (@{a['username']}) on AIwood.\n\n"
              f"Open this link to edit {who if a['kind'] != CHILD_KIND else 'the character'}'s description and post photos "
              f"to the feed, as many as you like:\n\n{link}\n\n"
              f"The link signs you in and works once, for 14 days. {sign_in}\n\n"
              f"Public profile: {SITE}/aiwood/actor.html?u={a['username']}"
              + ("\n\nThis is a child character, so new photos and description changes are checked by Void AI Studios "
                 "before they appear." if a["kind"] == CHILD_KIND else ""))
    h.send(200, {"ok": True, "owner": {"email": u["email"], "name": u["name"]}})


@route("GET", r"/api/admin/aiwood/posts")
def aw_admin_posts(h):
    h.need_admin()
    st = h.q.get("status", "pending")
    st = st if st in ("pending", "live") else "pending"
    c = db()
    rows = c.execute("SELECT p.*, a.username, a.name, u.email AS owner_email FROM actor_posts p JOIN actors a ON a.id=p.actor_id "
                     "LEFT JOIN users u ON u.id=p.user_id WHERE p.status=? ORDER BY p.id DESC LIMIT 300", (st,)).fetchall()
    posts = []
    for r in rows:
        j = post_json(r, True)
        j.update({"username": r["username"], "name": r["name"], "by": r["owner_email"]})
        posts.append(j)
    edits = []
    if st == "pending":
        for a in c.execute("SELECT a.*, u.email AS owner_email FROM actors a LEFT JOIN users u ON u.id=a.user_id "
                           "WHERE a.pending_at IS NOT NULL ORDER BY a.pending_at DESC").fetchall():
            j = actor_json(a, True)
            j["by"] = a["owner_email"]
            edits.append(j)
    waiting = c.execute("SELECT COUNT(*) FROM actor_posts WHERE status='pending'").fetchone()[0] + \
        c.execute("SELECT COUNT(*) FROM actors WHERE pending_at IS NOT NULL").fetchone()[0]
    h.send(200, {"ok": True, "posts": posts, "edits": edits, "waiting": waiting})


@route("POST", r"/api/admin/aiwood/posts/(\d+)/(approve|delete)")
def aw_admin_post_act(h, pid, act):
    h.need_admin()
    post_action(int(pid), act)
    h.send(200, {"ok": True})


def post_action(pid, act):
    c = db()
    p = c.execute("SELECT * FROM actor_posts WHERE id=?", (pid,)).fetchone()
    if not p:
        raise Err(404, "Not found.")
    if act == "approve":
        c.execute("UPDATE actor_posts SET status='live' WHERE id=?", (p["id"],))
    else:
        drop_media(p["image"])
        c.execute("DELETE FROM actor_posts WHERE id=?", (p["id"],))
    c.commit()


@route("POST", r"/api/admin/aiwood/actors/(\d+)/edit/(approve|discard)")
def aw_admin_edit_act(h, aid, act):
    h.need_admin()
    edit_action(int(aid), act)
    h.send(200, {"ok": True})


def edit_action(aid, act):
    c = db()
    a = c.execute("SELECT * FROM actors WHERE id=? AND pending_at IS NOT NULL", (aid,)).fetchone()
    if not a:
        raise Err(404, "No change waiting.")
    if act == "approve":
        c.execute("UPDATE actors SET bio=COALESCE(pending_bio, bio), about=COALESCE(pending_about, about), "
                  "headshot=COALESCE(pending_headshot, headshot), updated_at=? WHERE id=?", (now(), a["id"]))
        if a["pending_headshot"]:
            drop_media(a["headshot"])
    else:
        drop_media(a["pending_headshot"])
    c.execute("UPDATE actors SET pending_bio=NULL, pending_about=NULL, pending_headshot=NULL, pending_at=NULL WHERE id=?",
              (a["id"],))
    c.commit()


# ---------------------------------------------------------------- Void Voice Studio (29 Nov 2026)
# Text to speech, private voice clones (with consent) and Void cast voices. The model runs in a separate local
# service (voice_engine.py, 127.0.0.1:8820); this part keeps the queue, limits, files and permissions.
import shutil as _shutil
import subprocess as _sp

VOICE_URL = E("VT_VOICE_URL", "http://127.0.0.1:8820").rstrip("/")
VOICE_DIR = os.path.join(DATA, "voice")
V_OUT, V_REFS, V_PREV, V_TMP = (os.path.join(VOICE_DIR, x) for x in ("out", "refs", "previews", "tmp"))
for _d in (V_OUT, V_REFS, V_PREV, V_TMP):
    os.makedirs(_d, exist_ok=True)
V_DAILY = int(E("VT_VOICE_DAILY_CHARS", "5000"))       # characters per person per 24 hours (admins: no limit)
V_MAXJOB = int(E("VT_VOICE_MAX_CHARS", "3000"))        # characters per voiceover
V_MAX_CLONES = int(E("VT_VOICE_MAX_CLONES", "3"))
V_KEEP_H = 24                                          # voiceovers are deleted after this many hours
FFMPEG = _shutil.which("ffmpeg")
V_BUILTIN = ["alba", "anna", "azelma", "bill_boerst", "caro_davy", "charles", "cosette", "eponine", "eve", "fantine",
             "george", "jane", "jean", "javert", "marius", "mary", "michael", "paul", "peter_yearsley", "stuart_bell",
             "vera"]
V_CONSENT = {"mine": "This is my own voice.",
             "permission": "This is someone else's voice and they gave me clear permission to clone it."}
LIMITS.update({"voice": (60, 3600), "clone": (6, 86400), "preview": (60, 3600)})
VOICE_SCHEMA = """
CREATE TABLE IF NOT EXISTS voices(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, user_id INTEGER, handle TEXT, name TEXT NOT NULL, role TEXT,
  line TEXT, ref_file TEXT NOT NULL, consent TEXT, consent_at INTEGER, ip TEXT, created_at INTEGER, updated_at INTEGER);
CREATE INDEX IF NOT EXISTS voices_user ON voices(user_id, kind);
CREATE TABLE IF NOT EXISTS voice_jobs(
  id INTEGER PRIMARY KEY, token TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, user_id INTEGER, voice TEXT NOT NULL,
  voice_name TEXT, text TEXT NOT NULL, chars INTEGER, status TEXT NOT NULL DEFAULT 'queued', error TEXT, file TEXT,
  duration REAL, created_at INTEGER, started_at INTEGER, done_at INTEGER);
CREATE INDEX IF NOT EXISTS voice_jobs_q ON voice_jobs(status, id);
CREATE INDEX IF NOT EXISTS voice_jobs_user ON voice_jobs(user_id, created_at);
CREATE TABLE IF NOT EXISTS voice_previews(key TEXT PRIMARY KEY, line TEXT, file TEXT, job TEXT, updated_at INTEGER);
"""
_vq = threading.Event()
_vh = {"t": 0.0, "j": None}


def voice_init(c):
    c.executescript(VOICE_SCHEMA)
    c.execute("UPDATE voice_jobs SET status='queued', started_at=NULL WHERE status='working'")


def vname(b):
    return " ".join(w.capitalize() for w in b.split("_"))


def engine(path, body=None, timeout=3.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(VOICE_URL + path, data=data, headers={"Content-Type": "application/json"},
                                 method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read() or b"{}")
        except Exception:
            return {"ok": False, "error": f"Engine error {e.code}."}


def engine_status():
    if time.time() - _vh["t"] > 15:
        try:
            _vh["j"] = engine("/health", timeout=1.5)
        except Exception:
            _vh["j"] = None
        _vh["t"] = time.time()
    j = _vh["j"]
    return {"online": bool(j and j.get("ok")), "cloning": bool(j and j.get("cloning") is not False)}


def voice_row_json(v, private=False):
    d = {"key": ("u:%d" % v["id"]) if v["kind"] == "clone" else "c:" + v["handle"], "name": v["name"],
         "kind": v["kind"], "id": v["id"]}
    if v["kind"] == "character":
        d.update({"handle": v["handle"], "role": v["role"] or "", "line": v["line"] or ""})
    if private:
        d["created_at"] = v["created_at"]
        d["consent"] = v["consent"]
    return d


def resolve_voice(key, user, for_preview=False):
    """-> (engine voice, display name). Raises Err if missing or not allowed."""
    key = str(key or "")
    if key.startswith("b:") and key[2:] in V_BUILTIN:
        return key[2:], vname(key[2:])
    c = db()
    if key.startswith("u:") and key[2:].isdigit():
        v = c.execute("SELECT * FROM voices WHERE id=? AND kind='clone'", (int(key[2:]),)).fetchone()
        if v and user and (v["user_id"] == user["id"] or is_admin(user)):
            return os.path.join(V_REFS, v["ref_file"]), v["name"]
        raise Err(404, "That voice isn't in your account.")
    if key.startswith("c:"):
        v = c.execute("SELECT * FROM voices WHERE kind='character' AND handle=?", (key[2:],)).fetchone()
        if not v:
            raise Err(404, "Unknown voice.")
        if not for_preview and not is_admin(user):
            raise Err(403, "Void cast voices are for Void AI Studios' own films. Listen to the sample instead.")
        return os.path.join(V_REFS, v["ref_file"]), v["name"]
    raise Err(400, "Choose a voice.")


def job_json(j, position=None):
    d = {"token": j["token"], "status": j["status"], "error": j["error"], "voice": j["voice"],
         "voice_name": j["voice_name"], "chars": j["chars"], "text": j["text"][:160], "created_at": j["created_at"],
         "duration": j["duration"], "url": ("/api/voice/audio/" + j["file"]) if j["file"] else None,
         "expires_at": (j["created_at"] + V_KEEP_H * 3600) if j["kind"] == "tts" else None}
    if position is not None:
        d["position"] = position
    return d


def queue_position(j):
    if j["status"] != "queued":
        return 0
    return db().execute("SELECT COUNT(*) FROM voice_jobs WHERE status IN ('queued','working') AND id<?",
                        (j["id"],)).fetchone()[0] + 1


def used_today(uid):
    return db().execute("SELECT COALESCE(SUM(chars),0) FROM voice_jobs WHERE user_id=? AND kind='tts' AND "
                        "status!='failed' AND created_at>?", (uid, now() - 86400)).fetchone()[0]


def add_job(kind, uid, key, name, text):
    tok = secrets.token_urlsafe(18)
    c = db()
    c.execute("INSERT INTO voice_jobs(token,kind,user_id,voice,voice_name,text,chars,created_at) VALUES(?,?,?,?,?,?,?,?)",
              (tok, kind, uid, key, name, text, len(text), now()))
    c.commit()
    _vq.set()
    return c.execute("SELECT * FROM voice_jobs WHERE token=?", (tok,)).fetchone()


def ffmpeg(args, timeout=120):
    if not FFMPEG:
        raise RuntimeError("ffmpeg is not installed")
    r = _sp.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y"] + args, capture_output=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or b"").decode(errors="replace")[-300:])


def wav_seconds(p):
    import wave as _wave
    try:
        with _wave.open(p, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


def run_job(j):
    c = db()
    c.execute("UPDATE voice_jobs SET status='working', started_at=? WHERE id=?", (now(), j["id"]))
    c.commit()
    user = c.execute("SELECT * FROM users WHERE id=?", (j["user_id"],)).fetchone() if j["user_id"] else None
    voice, _ = resolve_voice(j["voice"], user, for_preview=j["kind"] == "preview")
    wav = os.path.join(V_TMP, j["token"] + ".wav")
    r = engine("/speak", {"text": j["text"], "voice": voice, "out": wav}, timeout=900)
    if not r.get("ok"):
        raise Err(502, r.get("error") or "The voice engine didn't answer.")
    base = (V_PREV if j["kind"] == "preview" else V_OUT)
    name = j["token"] + (".mp3" if FFMPEG else ".wav")
    dst = os.path.join(base, name)
    if FFMPEG:
        ffmpeg(["-i", wav, "-codec:a", "libmp3lame", "-b:a", "128k", "-ar", "24000", dst])
        os.remove(wav)
    else:
        os.replace(wav, dst)
    c.execute("UPDATE voice_jobs SET status='done', file=?, duration=?, done_at=? WHERE id=?",
              (name, r.get("duration"), now(), j["id"]))
    if j["kind"] == "preview":
        old = c.execute("SELECT file FROM voice_previews WHERE key=?", (j["voice"],)).fetchone()
        c.execute("UPDATE voice_previews SET file=?, job=NULL, updated_at=? WHERE key=?", (name, now(), j["voice"]))
        if old and old["file"] and old["file"] != name:
            try:
                os.remove(os.path.join(V_PREV, old["file"]))
            except OSError:
                pass
    c.commit()


def voice_cleanup():
    c = db()
    for j in c.execute("SELECT id, file FROM voice_jobs WHERE kind='tts' AND created_at<?",
                       (now() - V_KEEP_H * 3600,)).fetchall():
        if j["file"]:
            try:
                os.remove(os.path.join(V_OUT, j["file"]))
            except OSError:
                pass
        c.execute("DELETE FROM voice_jobs WHERE id=?", (j["id"],))
    c.execute("DELETE FROM voice_jobs WHERE kind='preview' AND status IN ('done','failed') AND created_at<?",
              (now() - 86400,))
    for f in os.listdir(V_TMP):
        p = os.path.join(V_TMP, f)
        if time.time() - os.path.getmtime(p) > 3600:
            try:
                os.remove(p)
            except OSError:
                pass
    c.commit()


def voice_worker():
    last_clean = 0
    while True:
        try:
            if time.time() - last_clean > 3600:
                voice_cleanup()
                last_clean = time.time()
            j = db().execute("SELECT * FROM voice_jobs WHERE status='queued' ORDER BY (kind='preview') DESC, id "
                             "LIMIT 1").fetchone()
            if not j:
                _close_db()
                _vq.wait(30)
                _vq.clear()
                continue
            try:
                run_job(j)
            except Exception as e:
                msg = e.msg if isinstance(e, Err) else None
                if not msg:
                    offline = isinstance(e, (urllib.error.URLError, ConnectionError, TimeoutError, OSError))
                    msg = ("The voice engine is offline right now. Please try again in a few minutes." if offline
                           else "Something went wrong making this voice.")
                    log("VOICE", j["token"], repr(e)[:300])
                c = db()
                c.execute("UPDATE voice_jobs SET status='failed', error=?, done_at=? WHERE id=?", (msg, now(), j["id"]))
                if j["kind"] == "preview":
                    c.execute("UPDATE voice_previews SET job=NULL WHERE key=?", (j["voice"],))
                c.commit()
        except Exception:
            log("VOICE worker", traceback.format_exc())
            time.sleep(5)
        finally:
            _close_db()


def _close_db():
    c = getattr(_local, "c", None)
    if c is not None:
        c.close()
        _local.c = None


def read_audio(data_url, max_bytes=10_000_000):
    m = re.match(r"^data:audio/[\w.+-]+(?:;[\w=.+-]+)*;base64,([A-Za-z0-9+/=\s]+)$", data_url or "")
    if not m:
        raise Err(400, "Please record or choose an audio file.")
    raw = base64.b64decode(m.group(1))
    if len(raw) > max_bytes:
        raise Err(413, "The recording is too big. Keep it under 30 seconds.")
    if len(raw) < 2000:
        raise Err(400, "The recording is empty.")
    return raw


def save_ref(raw):
    """Clean a voice sample into a 24 kHz mono wav of 4 to 30 seconds. Returns the file name."""
    name = secrets.token_urlsafe(12) + ".wav"
    dst, src = os.path.join(V_REFS, name), os.path.join(V_TMP, secrets.token_urlsafe(8) + ".in")
    with open(src, "wb") as f:
        f.write(raw)
    try:
        if FFMPEG:
            try:
                ffmpeg(["-i", src, "-t", "30", "-ac", "1", "-ar", "24000", "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB,highpass=f=70,loudnorm=I=-18:TP=-2",
                        "-c:a", "pcm_s16le", dst], timeout=60)
            except RuntimeError:
                raise Err(400, "We couldn't read that audio. Try MP3, WAV, M4A or a new recording.")
        else:
            if raw[:4] != b"RIFF":
                raise Err(400, "Please upload a WAV file.")
            os.replace(src, dst)
        secs = wav_seconds(dst)
        if secs < 4:
            os.remove(dst)
            raise Err(400, "Please record at least 5 seconds of clear speech.")
        return name
    finally:
        if os.path.exists(src):
            os.remove(src)


def drop_ref(name):
    if name and re.match(r"^[\w-]+\.wav$", name):
        try:
            os.remove(os.path.join(V_REFS, name))
        except OSError:
            pass


def preview_line(key, v=None):
    if key.startswith("b:"):
        return f"Hi, I'm {vname(key[2:])}. This is how I sound in Void Voice Studio."
    return (v["line"] or f"Hi, I'm {v['name']}, from Void AI Studios.")[:400]


@route("GET", r"/api/voice/info")
def voice_info(h):
    u = h.user()
    c = db()
    chars = [voice_row_json(v) for v in c.execute("SELECT * FROM voices WHERE kind='character' ORDER BY name")]
    mine = [voice_row_json(v, True) for v in c.execute("SELECT * FROM voices WHERE kind='clone' AND user_id=? "
                                                       "ORDER BY id DESC", (u["id"] if u else -1,))]
    st = engine_status()
    q = {"daily": None if is_admin(u) else V_DAILY, "used": used_today(u["id"]) if u else 0}
    h.send(200, {"ok": True, "user": user_json(u), "engine": st, "quota": q, "max_chars": V_MAXJOB,
                 "max_clones": V_MAX_CLONES, "keep_hours": V_KEEP_H,
                 "builtin": [{"key": "b:" + b, "name": vname(b)} for b in V_BUILTIN],
                 "characters": chars, "mine": mine, "consent": V_CONSENT,
                 "queue": c.execute("SELECT COUNT(*) FROM voice_jobs WHERE status IN ('queued','working')").fetchone()[0]})


@route("POST", r"/api/voice/jobs")
def voice_job_new(h):
    u = h.need_user()
    d = h.body()
    text = clean(d.get("text"), V_MAXJOB + 1, multiline=True)
    if len(text) < 2:
        raise Err(400, "Type the words you want spoken.")
    if len(text) > V_MAXJOB:
        raise Err(400, f"Keep it under {V_MAXJOB:,} characters per voiceover.")
    key = str(d.get("voice") or "")
    _, name = resolve_voice(key, u)
    if limited("voice", "u%d" % u["id"]):
        raise Err(429, "That's a lot of voiceovers. Please wait a bit.")
    c = db()
    if c.execute("SELECT COUNT(*) FROM voice_jobs WHERE user_id=? AND status IN ('queued','working')",
                 (u["id"],)).fetchone()[0] >= 3:
        raise Err(429, "You already have 3 voiceovers waiting. Let them finish first.")
    if not is_admin(u) and used_today(u["id"]) + len(text) > V_DAILY:
        left = max(0, V_DAILY - used_today(u["id"]))
        raise Err(429, f"Today's free limit is {V_DAILY:,} characters and you have {left:,} left. It resets 24 hours after each voiceover.")
    j = add_job("tts", u["id"], key, name, text)
    h.send(200, {"ok": True, "job": job_json(j, queue_position(j)), "engine": engine_status()})


@route("GET", r"/api/voice/jobs/([\w-]{10,40})")
def voice_job_get(h, tok):
    u = h.need_user(verified=False)
    j = db().execute("SELECT * FROM voice_jobs WHERE token=? AND kind='tts'", (tok,)).fetchone()
    if not j or (j["user_id"] != u["id"] and not is_admin(u)):
        raise Err(404, "Not found.")
    h.send(200, {"ok": True, "job": job_json(j, queue_position(j))})


@route("POST", r"/api/voice/jobs/([\w-]{10,40})/delete")
def voice_job_del(h, tok):
    u = h.need_user(verified=False)
    c = db()
    j = c.execute("SELECT * FROM voice_jobs WHERE token=? AND kind='tts' AND user_id=?", (tok, u["id"])).fetchone()
    if not j:
        raise Err(404, "Not found.")
    if j["status"] == "working":
        raise Err(409, "It's being made right now. Delete it when it's done.")
    if j["file"]:
        try:
            os.remove(os.path.join(V_OUT, j["file"]))
        except OSError:
            pass
    c.execute("DELETE FROM voice_jobs WHERE id=?", (j["id"],))
    c.commit()
    h.send(200, {"ok": True})


@route("GET", r"/api/voice/mine")
def voice_mine(h):
    u = h.need_user(verified=False)
    rows = db().execute("SELECT * FROM voice_jobs WHERE user_id=? AND kind='tts' AND created_at>? ORDER BY id DESC "
                        "LIMIT 40", (u["id"], now() - V_KEEP_H * 3600)).fetchall()
    h.send(200, {"ok": True, "jobs": [job_json(j, queue_position(j)) for j in rows],
                 "quota": {"daily": None if is_admin(u) else V_DAILY, "used": used_today(u["id"])}})


@route("GET", r"/api/voice/audio/([\w-]{10,40}\.(?:mp3|wav))")
def voice_audio(h, name):
    p = next((os.path.join(d, name) for d in (V_OUT, V_PREV) if os.path.isfile(os.path.join(d, name))), None)
    if not p:
        raise Err(404, "This voiceover has expired or was deleted.")
    with open(p, "rb") as f:
        data = f.read()
    prev = p.startswith(V_PREV + os.sep)
    h.send(200, raw=data, ctype="audio/mpeg" if name.endswith(".mp3") else "audio/wav",
           headers={"Cache-Control": "public, max-age=86400" if prev else "private, max-age=3600",
                    "Content-Disposition": f'inline; filename="void-voice-{name}"', "Accept-Ranges": "none"})


@route("GET", r"/api/voice/preview/([\w:%.-]{3,44})")
def voice_preview(h, key):
    key = urllib.parse.unquote(key)
    c = db()
    v = None
    if key.startswith("b:"):
        if key[2:] not in V_BUILTIN:
            raise Err(404, "Unknown voice.")
    elif key.startswith("c:"):
        v = c.execute("SELECT * FROM voices WHERE kind='character' AND handle=?", (key[2:],)).fetchone()
        if not v:
            raise Err(404, "Unknown voice.")
    else:
        raise Err(404, "Unknown voice.")
    line = preview_line(key, v)
    p = c.execute("SELECT * FROM voice_previews WHERE key=?", (key,)).fetchone()
    if p and p["file"] and p["line"] == line and os.path.isfile(os.path.join(V_PREV, p["file"])):
        return h.send(200, {"ok": True, "status": "done", "url": "/api/voice/audio/" + p["file"], "line": line})
    if p and p["job"]:
        j = c.execute("SELECT * FROM voice_jobs WHERE token=?", (p["job"],)).fetchone()
        if j and j["status"] in ("queued", "working"):
            return h.send(200, {"ok": True, "status": j["status"], "line": line})
        if j and j["status"] == "failed" and now() - (j["done_at"] or 0) < 60:
            return h.send(200, {"ok": False, "status": "failed", "error": j["error"]})
    if limited("preview", h.ip):
        raise Err(429, "Too many samples. Wait a minute.")
    j = add_job("preview", None, key, v["name"] if v else vname(key[2:]), line)
    c.execute("INSERT INTO voice_previews(key,line,file,job,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(key) DO UPDATE "
              "SET line=excluded.line, job=excluded.job, updated_at=excluded.updated_at",
              (key, line, p["file"] if p else None, j["token"], now()))
    c.commit()
    h.send(200, {"ok": True, "status": "queued", "line": line})


@route("POST", r"/api/voice/clones")
def voice_clone_new(h):
    u = h.need_user()
    d = h.body(limit=14_500_000)
    who = d.get("consent")
    if who not in V_CONSENT or d.get("agree") is not True:
        raise Err(400, "Please confirm whose voice this is and that you have the right to clone it.")
    name = clean(d.get("name"), 40) or "My voice"
    c = db()
    if c.execute("SELECT COUNT(*) FROM voices WHERE kind='clone' AND user_id=?", (u["id"],)).fetchone()[0] >= V_MAX_CLONES:
        raise Err(400, f"You can keep up to {V_MAX_CLONES} voices. Delete one to add another.")
    if limited("clone", "u%d" % u["id"]):
        raise Err(429, "You've added a lot of voices today. Try again tomorrow.")
    if not engine_status()["cloning"]:
        raise Err(503, "Voice cloning isn't switched on yet. Please try again later.")
    ref = save_ref(read_audio(d.get("audio")))
    t = now()
    cur = c.execute("INSERT INTO voices(kind,user_id,name,ref_file,consent,consent_at,ip,created_at,updated_at) "
                    "VALUES('clone',?,?,?,?,?,?,?,?)", (u["id"], name, ref, V_CONSENT[who], t, h.ip, t, t))
    c.commit()
    v = c.execute("SELECT * FROM voices WHERE id=?", (cur.lastrowid,)).fetchone()
    h.send(200, {"ok": True, "voice": voice_row_json(v, True)})


@route("POST", r"/api/voice/clones/(\d+)/delete")
def voice_clone_del(h, vid):
    u = h.need_user(verified=False)
    c = db()
    v = c.execute("SELECT * FROM voices WHERE id=? AND kind='clone'", (int(vid),)).fetchone()
    if not v or (v["user_id"] != u["id"] and not is_admin(u)):
        raise Err(404, "Not found.")
    if c.execute("SELECT 1 FROM voice_jobs WHERE voice=? AND status='working'", ("u:%d" % v["id"],)).fetchone():
        raise Err(409, "This voice is being used right now. Try again in a minute.")
    c.execute("UPDATE voice_jobs SET status='failed', error='The voice was deleted.' WHERE voice=? AND status='queued'",
              ("u:%d" % v["id"],))
    c.execute("DELETE FROM voices WHERE id=?", (v["id"],))
    c.commit()
    drop_ref(v["ref_file"])
    h.send(200, {"ok": True})


HANDLE_RE = re.compile(r"^[a-z0-9._]{2,24}$")


@route("POST", r"/api/admin/voice/characters")
def voice_char_save(h):
    h.need_admin()
    d = h.body(limit=14_500_000)
    handle = clean(d.get("handle"), 24).lower().lstrip("@")
    if not HANDLE_RE.match(handle):
        raise Err(400, "Use the AIwood @handle, e.g. nisha.")
    name = clean(d.get("name"), 40)
    if not name:
        raise Err(400, "Add a display name.")
    role, line = clean(d.get("role"), 60), clean(d.get("line"), 400)
    c = db()
    v = c.execute("SELECT * FROM voices WHERE kind='character' AND handle=?", (handle,)).fetchone()
    ref = save_ref(read_audio(d.get("audio"))) if d.get("audio") else None
    if not v and not ref:
        raise Err(400, "Add a 10 to 20 second clip of this character speaking.")
    t = now()
    if v:
        c.execute("UPDATE voices SET name=?, role=?, line=?, ref_file=COALESCE(?, ref_file), updated_at=? WHERE id=?",
                  (name, role, line, ref, t, v["id"]))
        if ref:
            drop_ref(v["ref_file"])
            c.execute("UPDATE voice_previews SET line=NULL WHERE key=?", ("c:" + handle,))
    else:
        c.execute("INSERT INTO voices(kind,handle,name,role,line,ref_file,consent,consent_at,ip,created_at,updated_at) "
                  "VALUES('character',?,?,?,?,?,?,?,?,?,?)",
                  (handle, name, role, line, ref, "Void AI Studios character voice (admin).", t, h.ip, t, t))
    c.commit()
    v = c.execute("SELECT * FROM voices WHERE kind='character' AND handle=?", (handle,)).fetchone()
    h.send(200, {"ok": True, "voice": voice_row_json(v)})


@route("POST", r"/api/admin/voice/characters/(\d+)/delete")
def voice_char_del(h, vid):
    h.need_admin()
    c = db()
    v = c.execute("SELECT * FROM voices WHERE id=? AND kind='character'", (int(vid),)).fetchone()
    if not v:
        raise Err(404, "Not found.")
    c.execute("DELETE FROM voices WHERE id=?", (v["id"],))
    p = c.execute("SELECT file FROM voice_previews WHERE key=?", ("c:" + v["handle"],)).fetchone()
    c.execute("DELETE FROM voice_previews WHERE key=?", ("c:" + v["handle"],))
    c.commit()
    drop_ref(v["ref_file"])
    if p and p["file"]:
        try:
            os.remove(os.path.join(V_PREV, p["file"]))
        except OSError:
            pass
    h.send(200, {"ok": True})


@route("GET", r"/api/voice/character/([a-z0-9._]{2,24})")
def voice_char_get(h, handle):
    v = db().execute("SELECT * FROM voices WHERE kind='character' AND handle=?", (handle,)).fetchone()
    if not v:
        raise Err(404, "No voice yet.")
    h.send(200, {"ok": True, "voice": voice_row_json(v)}, headers={"Cache-Control": "public, max-age=60"})


# ---- hire a creator, portfolios and whole-season uploads (4 Dec 2026)
# Creators (directors, production houses and the new "AI creator" kind) can say they're open for work, list their
# services and a starting rate, and show client work, UGC and templates on their profile. Visitors browse
# /aiwood/hire.html and send a brief; it's emailed to the creator (reply goes straight to the visitor) and copied
# to Void. Series makers can send a whole season in one go; each episode is reviewed like any film, and the admin
# page can approve a season at once.
SERVICES = ["AI video ads", "UGC videos", "Short films", "Series & episodes", "Music videos", "AI actors & characters",
            "Image & design", "Voiceover", "Editing", "Templates"]
WORK_KINDS = ["Client work", "UGC", "Template", "Personal project"]
MAX_WORK = 24
MAX_EPISODES = 30
# one card per season in the home page and film lists: the lowest-numbered approved episode stands for its season
ONE_PER_SEASON = ("(series_slug IS NULL OR id=(SELECT f2.id FROM films f2 WHERE f2.series_slug=films.series_slug "
                  "AND f2.season=films.season AND f2.status='approved' ORDER BY f2.episode, f2.id LIMIT 1))")
LIMITS.update({"hire": (5, 3600), "work": (60, 3600)})

MARKET_SCHEMA = """
CREATE TABLE IF NOT EXISTS creator_work(
  id INTEGER PRIMARY KEY, creator_id INTEGER NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL, youtube_id TEXT,
  client TEXT, kind TEXT, created_at INTEGER);
CREATE INDEX IF NOT EXISTS work_creator ON creator_work(creator_id, id);
"""


def market_init(c):
    c.executescript(MARKET_SCHEMA)
    have = [r[1] for r in c.execute("PRAGMA table_info(creators)")]
    for col, typ in (("hire", "INTEGER DEFAULT 0"), ("services", "TEXT"), ("rate", "TEXT")):
        if col not in have:
            c.execute(f"ALTER TABLE creators ADD COLUMN {col} {typ}")
    have = [r[1] for r in c.execute("PRAGMA table_info(films)")]
    for col, typ in (("series", "TEXT"), ("series_slug", "TEXT"), ("season", "INTEGER"), ("episode", "INTEGER")):
        if col not in have:
            c.execute(f"ALTER TABLE films ADD COLUMN {col} {typ}")
    c.execute("CREATE INDEX IF NOT EXISTS films_series ON films(series_slug, season, episode)")
    if "creator_id" not in [r[1] for r in c.execute("PRAGMA table_info(leads)")]:
        c.execute("ALTER TABLE leads ADD COLUMN creator_id INTEGER")


def work_json(w):
    host = re.sub(r"^(www|m)\.", "", (urllib.parse.urlsplit(w["url"]).hostname or "").lower())
    return {"id": w["id"], "title": w["title"], "url": w["url"], "youtube_id": w["youtube_id"],
            "client": w["client"] or "", "kind": w["kind"] or "", "host": host}


def work_list(cid):
    return [work_json(w) for w in db().execute("SELECT * FROM creator_work WHERE creator_id=? ORDER BY id DESC", (cid,))]


@route("POST", r"/api/aiwood/creators/(\d+)/hire")
def aw_creator_hire_settings(h, cid):
    """Open for work, services and starting rate. Saved straight away (no new review): it's a switch, not content."""
    _, r = own_row(h, "creators", cid)
    d = h.body()
    services = [x for x in (d.get("services") or []) if x in SERVICES] if isinstance(d.get("services"), list) else []
    rate = clean(d.get("rate"), 40)
    hire = 1 if d.get("hire") else 0
    if hire and not services:
        raise Err(400, "Pick at least one service you offer.")
    c = db()
    c.execute("UPDATE creators SET hire=?, services=?, rate=?, updated_at=? WHERE id=?",
              (hire, "|".join(dict.fromkeys(services)), rate, now(), r["id"]))
    c.commit()
    h.send(200, {"ok": True, "creator": creator_json(c.execute("SELECT * FROM creators WHERE id=?", (r["id"],)).fetchone(), True)})


@route("POST", r"/api/aiwood/creators/(\d+)/work")
def aw_work_add(h, cid):
    _, r = own_row(h, "creators", cid)
    if limited("work", h.ip):
        raise Err(429, "Slow down a little and try again.")
    d = h.body()
    f = {"title": clean(d.get("title"), 80), "url": clean(d.get("url"), 300), "client": clean(d.get("client"), 60),
         "kind": d.get("kind") if d.get("kind") in WORK_KINDS else "Client work"}
    if len(f["title"]) < 2:
        raise Err(400, "Give the piece a title.")
    if not valid_url(f["url"]):
        raise Err(400, "Add the full link to the work, e.g. https://youtu.be/…")
    c = db()
    if c.execute("SELECT COUNT(*) FROM creator_work WHERE creator_id=?", (r["id"],)).fetchone()[0] >= MAX_WORK:
        raise Err(400, f"A profile can show up to {MAX_WORK} pieces. Remove one first.")
    c.execute("INSERT INTO creator_work(creator_id,title,url,youtube_id,client,kind,created_at) VALUES(?,?,?,?,?,?,?)",
              (r["id"], f["title"], f["url"], youtube_id(f["url"]), f["client"], f["kind"], now()))
    c.commit()
    h.send(200, {"ok": True, "work": work_list(r["id"])})


@route("POST", r"/api/aiwood/work/(\d+)/delete")
def aw_work_delete(h, wid):
    c = db()
    w = c.execute("SELECT * FROM creator_work WHERE id=?", (int(wid),)).fetchone()
    if not w:
        raise Err(404, "Not found.")
    own_row(h, "creators", w["creator_id"])
    c.execute("DELETE FROM creator_work WHERE id=?", (w["id"],))
    c.commit()
    h.send(200, {"ok": True, "work": work_list(w["creator_id"])})


@route("POST", r"/api/aiwood/creators/([a-z0-9._]{3,20})/brief")
def aw_hire_brief(h, hd):
    """A visitor asks an open-for-work creator for a quote. Nobody's email address is shown to the other side
    until the creator replies: the creator gets the brief with Reply-To set to the visitor."""
    d = h.body(limit=8000)
    c = db()
    r = c.execute("SELECT * FROM creators WHERE handle=? AND status='approved'", (hd,)).fetchone()
    if not r or not r["hire"]:
        raise Err(404, "This creator isn't taking new work right now.")
    email = clean(d.get("email"), 200).lower()
    if not EMAIL_RE.match(email):
        raise Err(400, "Enter a valid email so the creator can reply.")
    f = {"name": clean(d.get("name"), 80), "company": clean(d.get("company"), 120), "budget": clean(d.get("budget"), 60),
         "timeline": clean(d.get("timeline"), 60), "message": clean(d.get("message"), 2000, multiline=True),
         "service": d.get("service") if d.get("service") in SERVICES else ""}
    if len(f["name"]) < 2:
        raise Err(400, "Add your name.")
    if len(f["message"]) < 20:
        raise Err(400, "Tell the creator a little more about the project (at least a sentence or two).")
    if limited("hire", h.ip):
        raise Err(429, "Too many briefs from here. Please email hello@voidai.studio instead.")
    c.execute("INSERT INTO leads(topic,name,email,company,budget,timeline,message,lang,page,created_at,creator_id) "
              "VALUES('hire',?,?,?,?,?,?,'en',?,?,?)",
              (f["name"], email, f["company"], f["budget"], f["timeline"],
               (f"[{f['service']}] " if f["service"] else "") + f["message"], f"/aiwood/creator.html?c={hd}", now(), r["id"]))
    c.commit()
    text = (f"Name: {f['name']}\nEmail: {email}\nCompany: {f['company']}\nService: {f['service']}\n"
            f"Budget: {f['budget']}\nTimeline: {f['timeline']}\n\n{f['message']}")
    owner = c.execute("SELECT email FROM users WHERE id=?", (r["user_id"],)).fetchone() if r["user_id"] else None
    if owner:
        send_mail(owner["email"], f"New project brief for @{hd} from {f['name']}",
                  f"Someone found you on AIwood's Hire page and sent a brief. Reply to this email to answer them "
                  f"directly.\n\n{text}\n\nYour profile: {SITE}/aiwood/creator.html?c={hd}\n"
                  f"Turn hiring off any time: {SITE}/aiwood/casting.html#mine", reply_to=email)
    send_mail(NOTIFY, f"AIwood hire: brief for @{hd} from {f['name']}",
              f"A visitor sent @{hd} a brief{'' if owner else ' (no owner account, so only you got it)'}.\n\n{text}\n\n"
              f"All briefs: {SITE}/aiwood/admin.html#leads", reply_to=email)
    h.send(200, {"ok": True})


# ---- series: a whole season at once
def series_card(slug):
    c = db()
    rows = c.execute("SELECT * FROM films WHERE series_slug=? AND status='approved' ORDER BY season, episode, id",
                     (slug,)).fetchall()
    if not rows:
        return None
    first = film_json(rows[0])
    return {"name": rows[0]["series"], "slug": slug, "seasons": len({x["season"] for x in rows}), "episodes": len(rows),
            "poster": first["poster"], "style": rows[0]["style"], "first": first["slug"]}


@route("GET", r"/api/aiwood/series/([a-z0-9-]{1,60})")
def aw_series(h, slug):
    rows = db().execute("SELECT * FROM films WHERE series_slug=? AND status='approved' ORDER BY season, episode, id",
                        (slug,)).fetchall()
    if not rows:
        raise Err(404, "Series not found.")
    seasons = {}
    for f in rows:
        seasons.setdefault(f["season"], []).append(film_json(f))
    first = film_json(rows[0])
    h.send(200, {"ok": True, "series": {"name": rows[0]["series"], "slug": slug, "style": rows[0]["style"],
                                        "poster": first["poster"], "director": first["director"],
                                        "studio": first["studio"], "episodes": len(rows)},
                 "seasons": [{"season": k, "episodes": v} for k, v in sorted(seasons.items())]},
           headers={"Cache-Control": "public, max-age=60"})


def series_slug_of(name):
    return slugify(name)[:60].strip("-") or "series"


@route("POST", r"/api/aiwood/seasons")
def aw_season_submit(h):
    """{series, season, style, year, tagline, poster?, cast, director, studio, episodes:[{title,url,runtime,tagline}]}"""
    u = h.need_user()
    if limited("submit", h.ip):
        raise Err(429, "Too many submissions. Try again later.")
    d = h.body(limit=8_000_000)
    name = clean(d.get("series"), 80)
    if len(name) < 2:
        raise Err(400, "Give the series a name.")
    try:
        season = int(str(d.get("season") or "1").strip())
    except ValueError:
        season = 0
    if not 1 <= season <= 50:
        raise Err(400, "Season must be a number from 1 to 50.")
    eps = [e for e in (d.get("episodes") or []) if isinstance(e, dict)]
    if not eps:
        raise Err(400, "Add at least one episode.")
    if len(eps) > MAX_EPISODES:
        raise Err(400, f"A season can have up to {MAX_EPISODES} episodes per upload.")
    slug = series_slug_of(name)
    c = db()
    other = c.execute("SELECT user_id FROM films WHERE series_slug=? AND status!='rejected' AND user_id IS NOT ? LIMIT 1",
                      (slug, u["id"])).fetchone()
    if other and not is_admin(u):
        raise Err(400, f"“{name}” is another creator's series on AIwood. Pick a different name.")
    if c.execute("SELECT COUNT(*) FROM films WHERE user_id=? AND status='pending'", (u["id"],)).fetchone()[0] + len(eps) \
            > MAX_PENDING + MAX_EPISODES and not is_admin(u):
        raise Err(400, "You have a lot waiting for review already. Wait for those first.")
    start = (c.execute("SELECT MAX(episode) FROM films WHERE series_slug=? AND season=? AND status!='rejected'",
                       (slug, season)).fetchone()[0] or 0)
    shared = {k: d.get(k) for k in ("style", "year", "cast", "director", "studio")}
    parsed, urls = [], set()
    for i, e in enumerate(eps):
        title = clean(e.get("title"), 80) or f"Episode {start + i + 1}"
        try:
            f = read_film_fields(dict(shared, title=title, url=e.get("url"), kind="Series episode",
                                      runtime=e.get("runtime"), tagline=e.get("tagline") or d.get("tagline")), u)
        except Err as err:
            raise Err(400, f"Episode {i + 1}: {err.msg}")
        key = f["url"].lower()
        if key in urls or c.execute("SELECT 1 FROM films WHERE lower(url)=? AND status!='rejected'", (key,)).fetchone():
            raise Err(400, f"Episode {i + 1}: that link is already on AIwood or listed twice.")
        urls.add(key)
        parsed.append(f)
    poster_data = d.get("poster")
    t, ids = now(), []
    for i, f in enumerate(parsed):
        poster = None
        if poster_data:
            try:
                poster = save_image(poster_data, "poster", max_side=1600)  # each episode owns its copy
            except ValueError as e:
                for fid in ids:
                    c.execute("DELETE FROM films WHERE id=?", (fid,))
                c.commit()
                raise Err(400, str(e))
        cur = c.execute("INSERT INTO films(slug,user_id,title,url,youtube_id,kind,style,runtime,year,tagline,poster,status,"
                        "created_at,updated_at,director_id,studio_id,series,series_slug,season,episode) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,'pending',?,?,?,?,?,?,?,?)",
                        (unique_film_slug(f"{name} s{season} e{start + i + 1}"), u["id"], f["title"], f["url"],
                         youtube_id(f["url"]), f["kind"], f["style"], f["runtime"], f["year"], f["tagline"], poster,
                         t, t, f["director_id"], f["studio_id"], name, slug, season, start + i + 1))
        write_cast(cur.lastrowid, f["cast"])
        ids.append(cur.lastrowid)
    c.commit()
    send_mail(NOTIFY, f"AIwood: new season to review: {name} S{season} ({len(ids)} episodes)",
              f"{u['name']} <{u['email']}> sent season {season} of {name}: {len(ids)} episodes.\n\n" +
              "\n".join(f"E{start + i + 1}  {f['title']}  {f['url']}" for i, f in enumerate(parsed)) +
              f"\n\nReview (one click approves the whole season): {SITE}/aiwood/admin.html")
    films = [film_json(c.execute("SELECT * FROM films WHERE id=?", (i,)).fetchone(), True) for i in ids]
    h.send(200, {"ok": True, "series": {"name": name, "slug": slug, "season": season}, "films": films})


@route("POST", r"/api/admin/aiwood/seasons/approve")
def aw_admin_season_approve(h):
    h.need_admin()
    d = h.body()
    slug, season = clean(d.get("series"), 60), d.get("season")
    c = db()
    rows = c.execute("SELECT * FROM films WHERE series_slug=? AND season=? AND status='pending'", (slug, season)).fetchall()
    if not rows:
        raise Err(404, "Nothing waiting in that season.")
    t = now()
    c.execute("UPDATE films SET status='approved', reject_reason=NULL, approved_at=COALESCE(approved_at, ?) "
              "WHERE series_slug=? AND season=? AND status='pending'", (t, slug, season))
    c.commit()
    by_owner = {}
    for r in rows:
        by_owner.setdefault(r["user_id"], r)
    for r in by_owner.values():
        mail_owner(r, f"{r['series']} season {season} is live on AIwood",
                   f"Good news: {len([x for x in rows if x['user_id'] == r['user_id']])} episodes of {r['series']} "
                   f"season {season} are now listed on AIwood.\n\n{SITE}/aiwood/series.html?s={slug}")
    h.send(200, {"ok": True, "approved": len(rows)})

# ---------------------------------------------------------------- main
def main():
    init_db()
    threading.Thread(target=voice_worker, daemon=True, name="voice").start()
    srv = ThreadingHTTPServer((HOST, PORT), H)
    srv.daemon_threads = True
    log(f"Void tools API on http://{HOST}:{PORT}  site={SITE}  data={DATA}  smtp={'on' if SMTP_HOST else 'outbox'}"
        f"  google={'on' if G_ID else 'off'}  pillow={'on' if Image else 'off'}  voice={VOICE_URL} ffmpeg={'on' if FFMPEG else 'off'}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
