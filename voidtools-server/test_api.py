"""End-to-end checks for the tools API. Run against a local server started with:
  VT_DATA=/tmp/vtdata VT_SITE_URL=http://127.0.0.1:8899 VT_INSECURE_COOKIES=1 VT_ADMIN_EMAILS=admin@void.test python3 app.py
  python3 devserver.py SITE 8899 8810
  python3 test_api.py http://127.0.0.1:8899 /tmp/vtdata
"""
import base64
import glob
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE, DATA = sys.argv[1].rstrip("/"), sys.argv[2]
passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print("  ok  ", name)
    else:
        failed += 1
        print("  FAIL", name, extra)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar), NoRedirect)

    def req(self, path, body=None, headers=None, xvoid=True):
        h = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
            if xvoid:
                h["X-Void"] = "1"
        h.update(headers or {})
        r = urllib.request.Request(BASE + path, data=data, headers=h, method="POST" if body is not None else "GET")
        try:
            resp = self.op.open(r)
        except urllib.error.HTTPError as e:
            resp = e
        raw = resp.read()
        try:
            j = json.loads(raw)
        except Exception:
            j = {"_raw": raw[:80]}
        j["_status"] = resp.status if hasattr(resp, "status") else resp.code
        j["_location"] = resp.headers.get("Location")
        return j


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def outbox_after(t, to):
    for _ in range(40):
        for p in sorted(glob.glob(os.path.join(DATA, "outbox", "*.eml"))):
            if float(os.path.basename(p).split("-")[0]) >= t:
                txt = open(p, encoding="utf-8").read()
                if f"To: {to}" in txt:
                    return txt
        time.sleep(0.1)
    return ""


def body_of(mail):
    import email
    from email import policy
    return email.message_from_string(mail, policy=policy.default).get_content() if mail else ""


def link_in(mail, pattern):
    m = re.search(pattern, body_of(mail))
    return m.group(0) if m else None


def logo_png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (400, 400), (212, 168, 75)).save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


print("public")
anon = Client()
j = anon.req("/api/tools")
check("directory lists the 2 seeded Void tools", j.get("ok") and len(j["tools"]) == 2, j)
check("me is anonymous", anon.req("/api/me").get("user") is None)
check("submit without login is 401", anon.req("/api/tools", {"name": "x"})["_status"] == 401)
check("POST without X-Void header is 403", anon.req("/api/auth/login", {"email": "a@b.co"}, xvoid=False)["_status"] == 403)
check("POST from another origin is 403",
      anon.req("/api/auth/login", {"email": "a@b.co"}, headers={"Origin": "https://evil.example"})["_status"] == 403)
check("admin list without login is 401", anon.req("/api/admin/tools")["_status"] == 401)

print("sign-up + verify")
u = Client()
t0 = time.time()
j = u.req("/api/auth/signup", {"name": "Asha Rao", "email": "asha@maker.test", "password": "short"})
check("short password refused", j["_status"] == 400 and "8 characters" in j["error"])
j = u.req("/api/auth/signup", {"name": "Asha Rao", "email": "not-an-email", "password": "longenough1"})
check("bad email refused", j["_status"] == 400)
j = u.req("/api/auth/signup", {"name": "Asha Rao", "email": "Asha@Maker.test", "password": "longenough1"})
check("sign-up accepted", j.get("ok"), j)
mail = outbox_after(t0, "asha@maker.test")
check("verification email sent (lower-cased address)", "Confirm your Void AI account" in mail)
j = u.req("/api/auth/login", {"email": "asha@maker.test", "password": "longenough1"})
check("login blocked until email is confirmed", j["_status"] == 403 and "Confirm" in j["error"])
link = link_in(mail, r"http://127\.0\.0\.1:8899/api/auth/verify\?token=[\w-]+")
check("verify link in email", bool(link), mail[-400:])
j = u.req(link.replace(BASE, ""))
check("verify redirects to submit page", j["_status"] == 303 and j["_location"] == "/submit.html?welcome=1", j)
me = u.req("/api/me")["user"]
check("signed in and verified after the link", me and me["verified"] and not me["admin"], me)
check("verify link can't be reused", u.req(link.replace(BASE, ""))["_location"] == "/account.html?error=link")
t1 = time.time()
j = anon.req("/api/auth/signup", {"name": "Someone", "email": "asha@maker.test", "password": "otherpass9"})
check("duplicate sign-up gives the same answer (no account probing)", j.get("ok"))
check("existing user is told by email instead", "already have" in outbox_after(t1, "asha@maker.test"))

print("submit")
bad = u.req("/api/tools", {"name": "X1", "url": "javascript:alert(1)", "tagline": "a long enough tagline",
                           "category": "Video", "pricing": "Free"})
check("javascript: URL refused", bad["_status"] == 400)
bad = u.req("/api/tools", {"name": "X1", "url": "http://127.0.0.1/admin", "tagline": "a long enough tagline",
                           "category": "Video", "pricing": "Free"})
check("IP / local URL refused", bad["_status"] == 400)
bad = u.req("/api/tools", {"name": "X1", "url": "https://ok.example.com", "tagline": "a long enough tagline",
                           "category": "Nope", "pricing": "Free"})
check("unknown category refused", bad["_status"] == 400)
bad = u.req("/api/tools", {"name": "X1", "url": "https://ok.example.com", "tagline": "a long enough tagline",
                           "category": "Video", "pricing": "Free", "logo": "data:text/html;base64,PHNjcmlwdD4="})
check("non-image logo refused", bad["_status"] == 400)
xss = '<img src=x onerror=alert(1)>Caption<b>Pro'
j = u.req("/api/tools", {"name": xss, "url": "https://captionpro.example.com", "tagline": "Hinglish captions for Reels in one click",
                         "description": "Line one\n\n\n\nLine two", "category": "Video", "pricing": "Freemium",
                         "logo": logo_png()})
check("good submission accepted as pending", j.get("ok") and j["tool"]["status"] == "pending", j)
tid = j["tool"]["id"]
check("logo resized and stored", j["tool"]["logo"] and j["tool"]["logo"].endswith(".webp"))
lg = anon.req(j["tool"]["logo"])
check("logo is served", lg["_status"] == 200)
check("pending tool is NOT public yet", all(t["id"] != tid for t in anon.req("/api/tools")["tools"]))
check("admin got a review email", "New tool to review" in outbox_after(t1, "admin@void.test"))
dup = u.req("/api/tools", {"name": "Again", "url": "https://captionpro.example.com", "tagline": "same link again please",
                           "category": "Video", "pricing": "Free"})
check("same URL can't be submitted twice", dup["_status"] == 400)
mine = u.req("/api/tools/mine")["tools"]
check("submitter sees it in My submissions", len(mine) == 1 and mine[0]["status"] == "pending")

other = Client()
other.jar = http.cookiejar.CookieJar()
other.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(other.jar), NoRedirect)
t2 = time.time()
other.req("/api/auth/signup", {"name": "Ravi", "email": "ravi@maker.test", "password": "ravipass99"})
lk = link_in(outbox_after(t2, "ravi@maker.test"), r"http://127\.0\.0\.1:8899/api/auth/verify\?token=[\w-]+")
other.req(lk.replace(BASE, ""))
check("another user can't edit someone else's tool",
      other.req(f"/api/tools/{tid}/update", {"name": "Hijack", "url": "https://evil.example.com",
                                            "tagline": "hijacked listing here", "category": "Video",
                                            "pricing": "Free"})["_status"] == 404)
check("another user can't delete it", other.req(f"/api/tools/{tid}/delete", {})["_status"] == 404)
check("normal user can't use admin API", other.req("/api/admin/tools")["_status"] == 403)

print("admin")
adm = Client()
t3 = time.time()
adm.req("/api/auth/signup", {"name": "Vikram", "email": "admin@void.test", "password": "adminpass99"})
lk = link_in(outbox_after(t3, "admin@void.test"), r"http://127\.0\.0\.1:8899/api/auth/verify\?token=[\w-]+")
adm.req(lk.replace(BASE, ""))
check("admin flag set for admin email", adm.req("/api/me")["user"]["admin"])
q = adm.req("/api/admin/tools?status=pending")
check("pending queue shows the submission with owner", q.get("ok") and q["tools"][0]["owner"]["email"] == "asha@maker.test")
t4 = time.time()
check("approve works", adm.req(f"/api/admin/tools/{tid}/approve", {}).get("ok"))
check("owner emailed on approval", "is live on Void AI" in outbox_after(t4, "asha@maker.test"))
pub = [t for t in anon.req("/api/tools")["tools"] if t["id"] == tid]
check("approved tool is public", len(pub) == 1)
check("public JSON has no owner email or status", pub and "owner" not in pub[0] and "status" not in pub[0])
check("search finds it", any(t["id"] == tid for t in anon.req("/api/tools?q=hinglish")["tools"]))
check("category filter works", all(t["category"] == "Video" for t in anon.req("/api/tools?cat=Video")["tools"]))
check("feature works", adm.req(f"/api/admin/tools/{tid}/feature", {}).get("ok"))
ed = u.req(f"/api/tools/{tid}/update", {"name": "CaptionPro", "url": "https://captionpro.example.com",
                                       "tagline": "Hinglish captions for Reels in one click", "category": "Video",
                                       "pricing": "Freemium"})
check("owner edit sends it back to review", ed.get("ok") and ed["tool"]["status"] == "pending")
check("edited tool hidden until re-approved", all(t["id"] != tid for t in anon.req("/api/tools")["tools"]))
t5 = time.time()
rj = adm.req(f"/api/admin/tools/{tid}/reject", {"reason": "The site didn't load when we checked."})
check("reject works", rj.get("ok"))
check("owner emailed the reason", "didn't load" in body_of(outbox_after(t5, "asha@maker.test")))
check("owner sees the reason", u.req("/api/tools/mine")["tools"][0]["reject_reason"].startswith("The site"))

print("passwords + sessions")
t6 = time.time()
anon.req("/api/auth/forgot", {"email": "asha@maker.test"})
rl = link_in(outbox_after(t6, "asha@maker.test"), r"reset=[\w-]+")
check("reset email sent", bool(rl))
r = anon.req("/api/auth/reset", {"token": rl.split("=", 1)[1], "password": "brandnew123"})
check("password reset works", r.get("ok"))
check("old session ends after reset", u.req("/api/me")["user"] is None)
check("old password no longer works",
      anon.req("/api/auth/login", {"email": "asha@maker.test", "password": "longenough1"})["_status"] == 400)
lo = Client()
check("new password works", lo.req("/api/auth/login", {"email": "asha@maker.test", "password": "brandnew123"}).get("ok"))
lo.req("/api/auth/logout", {})
check("logout ends the session", lo.req("/api/me")["user"] is None)
check("forgot for unknown email gives the same answer", anon.req("/api/auth/forgot", {"email": "nobody@x.test"}).get("ok"))
check("Google start without keys goes back to account page",
      anon.req("/api/auth/google/start")["_location"] == "/account.html?error=google_off")
codes = [Client().req("/api/auth/login", {"email": "asha@maker.test", "password": "wrong-pass"})["_status"]
         for _ in range(12)]
check("login attempts are rate limited", 429 in codes, codes)
print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
