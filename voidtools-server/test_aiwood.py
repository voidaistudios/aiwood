"""End-to-end checks for the AIwood part of the API. Same setup as test_api.py:
  VT_DATA=/tmp/vtdata VT_SITE_URL=http://127.0.0.1:8899 VT_INSECURE_COOKIES=1 VT_ADMIN_EMAILS=admin@void.test \
    VT_NOTIFY_EMAIL=admin@void.test VT_RATE_SCALE=50 python3 app.py
  python3 devserver.py SITE 8899 8810
  python3 test_aiwood.py http://127.0.0.1:8899 /tmp/vtdata
"""
import base64
import io
import sys
import time

import os
import types

# reuse Client, outbox helpers and check() from test_api.py without running its checks
_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_api.py"), encoding="utf-8").read()
T = types.ModuleType("T")
exec(compile(_src.split('print("public")')[0], "test_api_helpers", "exec"), T.__dict__)
BASE, DATA = T.BASE, T.DATA


def check(name, cond, extra=""):
    T.check(name, cond, extra)


def img(w=800, h=1000, color=(140, 90, 60)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def user(email, name="Creator", nxt=None):
    c = T.Client()
    t = time.time()
    body = {"name": name, "email": email, "password": "longenough1"}
    if nxt:
        body["next"] = nxt
    c.req("/api/auth/signup", body)
    mail = T.outbox_after(t, email)
    link = T.link_in(mail, r"http://127\.0\.0\.1:8899/api/auth/verify\?token=[\w-]+(?:&next=[\w%.-]+)?")
    r = c.req(link.replace(BASE, ""))
    return c, r


def actor_body(**kw):
    b = {"username": "nova.rae", "name": "NOVA RAE", "kind": "AI actress", "style": "Neon cyberpunk",
         "bio": "She runs the night shift of a city that never powers down.", "headshot": img(),
         "front": img(900, 900), "not_real_person": True, "adult": True, "rights": True}
    b.update(kw)
    return b


print("aiwood · public")
anon = T.Client()
home = anon.req("/api/aiwood/home")
check("home works", home.get("ok"), home)
f = home["featured"]
check("featured film is Imaginary Friend, 6:21", f and f["title"] == "Imaginary Friend" and f["runtime"] == 381, f)
check("featured film credits FARAH", f and [c["username"] for c in f["cast"]] == ["farah"], f)
check("seeded Void cast is listed", {a["username"] for a in home["actors"]} >= {"farah", "kael", "mira", "theagent", "elara"})
check("FARAH has a headshot that loads", anon.req(home["actors"][0]["headshot"])["_status"] == 200
      if home["actors"][0]["username"] == "farah" else False)
styles = {s["name"]: s for s in home["styles"]}
check("styles include Realistic, Oil painting, Neon cyberpunk", all(k in styles for k in
                                                                    ("Realistic", "Oil painting", "Neon cyberpunk")))
check("style counts come from films", styles["Realistic"]["films"] == 1 and styles["Oil painting"]["films"] == 0)
p = anon.req("/api/aiwood/actors/farah")
check("FARAH profile with filmography", p.get("ok") and p["films"][0]["title"] == "Imaginary Friend"
      and p["films"][0]["role"] == "Lead", p)
check("unknown actor is 404", anon.req("/api/aiwood/actors/nobody_here")["_status"] == 404)
check("film page by slug", anon.req("/api/aiwood/films/imaginary-friend").get("film", {}).get("youtube_id") == "33GLPlO8kPg")
check("style filter", [x["title"] for x in anon.req("/api/aiwood/films?style=Epic%20myth")["films"]] == ["The Churning"])
check("search finds films by actor", any(x["title"] == "The Mirror Feed" for x in anon.req("/api/aiwood/films?q=kael")["films"]))

print("aiwood · usernames")
for un, ok, why in [("farah", False, "reserved"), ("vikram", False, "reserved"), ("agentsarja", False, "reserved"),
                    ("Ab", False, "format"), ("bad name", False, "format"), (".dot", False, "format"),
                    ("a..b", False, "format"), ("nova.rae", True, "")]:
    j = anon.req("/api/aiwood/username?u=" + un.replace(" ", "%20"))
    check(f"@{un} {'available' if ok else 'refused (' + why + ')'}", j.get("available") is ok, j)

print("aiwood · casting")
check("apply without login is 401", anon.req("/api/aiwood/actors", actor_body())["_status"] == 401)
admin, _ = user("admin@void.test", "Vikram")
maker, r = user("maya@maker.test", "Maya", nxt="/aiwood/casting.html")
check("sign-up from AIwood returns to casting", r["_location"] == "/aiwood/casting.html?welcome=1", r)
other, _ = user("ravi@other.test", "Ravi")
check("declarations are required", maker.req("/api/aiwood/actors", actor_body(adult=False))["_status"] == 400)
check("reserved username refused for creators", maker.req("/api/aiwood/actors", actor_body(username="nisha"))["_status"] == 400)
check("headshot is required", maker.req("/api/aiwood/actors", actor_body(headshot=None))["_status"] == 400)
check("tiny image refused", maker.req("/api/aiwood/actors", actor_body(headshot=img(100, 100)))["_status"] == 400)
check("non-image refused", maker.req("/api/aiwood/actors", actor_body(
    headshot="data:image/png;base64," + base64.b64encode(b"not a picture").decode()))["_status"] == 400)
t1 = time.time()
j = maker.req("/api/aiwood/actors", actor_body())
check("application accepted as pending", j.get("ok") and j["actor"]["status"] == "pending", j)
aid = j["actor"]["id"]
check("headshot stored as webp", j["actor"]["headshot"].endswith(".webp"))
check("admin emailed about the application", "AIwood casting: @nova.rae" in T.outbox_after(t1, "admin@void.test"))
check("username now taken", anon.req("/api/aiwood/username?u=nova.rae").get("available") is False)
check("same username can't be taken by someone else",
      other.req("/api/aiwood/actors", actor_body())["_status"] == 400)
check("pending actor is not public", anon.req("/api/aiwood/actors/nova.rae")["_status"] == 404)
check("creator sees it in My casting", any(a["id"] == aid for a in maker.req("/api/aiwood/mine")["actors"]))
check("someone else can't edit it", other.req(f"/api/aiwood/actors/{aid}/update", actor_body())["_status"] == 404)
check("non-admin can't open the admin queue", maker.req("/api/admin/aiwood")["_status"] == 403)
q = admin.req("/api/admin/aiwood?type=actors&status=pending")
check("admin sees the application", any(a["id"] == aid for a in q.get("items", [])), q)
t2 = time.time()
check("admin approves", admin.req(f"/api/admin/aiwood/actors/{aid}/approve", {}).get("ok"))
check("creator told the actor is Selected", "is Selected on AIwood" in T.outbox_after(t2, "maya@maker.test"))
pub = anon.req("/api/aiwood/actors/nova.rae")
check("Selected actor is public", pub.get("ok") and pub["actor"]["name"] == "NOVA RAE")
check("Selected @username can't be changed", maker.req(f"/api/aiwood/actors/{aid}/update",
                                                       actor_body(username="nova.new", headshot=None))["_status"] == 400)

print("aiwood · films")
fb = {"title": "Night Shift", "url": "https://youtu.be/dQw4w9WgXcQ", "kind": "Short film", "style": "Neon cyberpunk",
      "runtime": "6:21", "year": "2026", "tagline": "The city never powers down.",
      "cast": [{"username": "nova.rae", "role": "Lead"}]}
check("film link must be a video site", maker.req("/api/aiwood/films", dict(fb, url="https://evil.example/x"))["_status"] == 400)
check("bad runtime refused", maker.req("/api/aiwood/films", dict(fb, runtime="six minutes"))["_status"] == 400)
check("can't credit someone else's AI actor", maker.req("/api/aiwood/films", dict(
    fb, cast=[{"username": "farah", "role": "Lead"}]))["_status"] == 400)
check("can't credit an actor who isn't Selected", other.req("/api/aiwood/films", dict(
    fb, cast=[{"username": "ghost_actor"}]))["_status"] == 400)
j = maker.req("/api/aiwood/films", fb)
check("film submitted as pending, runtime 6:21 = 381 s", j.get("ok") and j["film"]["runtime"] == 381
      and j["film"]["status"] == "pending", j)
fid = j["film"]["id"]
check("YouTube poster used when none uploaded", j["film"]["poster"] == "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg")
check("same link can't be submitted twice", other.req("/api/aiwood/films", dict(fb, cast=[]))["_status"] == 400)
check("pending film not public", anon.req("/api/aiwood/films/night-shift")["_status"] == 404)
admin.req(f"/api/admin/aiwood/films/{fid}/approve", {})
pf = anon.req("/api/aiwood/films/night-shift")
check("approved film is public with its cast", pf.get("ok") and pf["film"]["cast"][0]["username"] == "nova.rae", pf)
check("film appears on the actor's profile", anon.req("/api/aiwood/actors/nova.rae")["films"][0]["title"] == "Night Shift")
check("admin can feature it", admin.req(f"/api/admin/aiwood/films/{fid}/feature", {}).get("ok")
      and anon.req("/api/aiwood/home")["featured"]["title"] == "Night Shift")
admin.req(f"/api/admin/aiwood/films/{fid}/unfeature", {})

print("aiwood · edits and rejection")
j = maker.req(f"/api/aiwood/actors/{aid}/update", actor_body(headshot=None, bio="New bio."))
check("editing a Selected actor sends it back for review", j.get("ok") and j["actor"]["status"] == "pending", j)
check("…and hides it until re-approved", anon.req("/api/aiwood/actors/nova.rae")["_status"] == 404)
check("…and its credit disappears from public films",
      anon.req("/api/aiwood/films/night-shift")["film"]["cast"] == [])
t3 = time.time()
admin.req(f"/api/admin/aiwood/actors/{aid}/reject", {"reason": "The face looks too close to a real singer."})
mine = maker.req("/api/aiwood/mine")["actors"][0]
check("rejection reason saved", mine["status"] == "rejected" and "real singer" in mine["reject_reason"])
check("creator emailed the reason", "real singer" in T.body_of(T.outbox_after(t3, "maya@maker.test")))
check("admin can still use reserved names", admin.req("/api/aiwood/username?u=nisha").get("available") is True)
check("XSS-looking text is stored as plain text", maker.req("/api/aiwood/actors", actor_body(
    username="tag_test", name="<img src=x onerror=alert(1)>"))["actor"]["name"] == "<img src=x onerror=alert(1)>")
check("delete own application", maker.req(f"/api/aiwood/actors/{aid}/delete", {}).get("ok")
      and anon.req("/api/aiwood/username?u=nova.rae").get("available") is True)

print("views and sign-ups (22 Nov)")
w1 = anon.req("/api/aiwood/films/imaginary-friend/watch", {})
w2 = anon.req("/api/aiwood/films/imaginary-friend/watch", {})
check("a Watch click is counted once per visitor", w1.get("counted") is True and w2.get("counted") is False)
check("views show on the film", anon.req("/api/aiwood/films/imaginary-friend")["film"]["views"] >= 1)
check("home lists most-watched films", any(f["slug"] == "imaginary-friend" for f in anon.req("/api/aiwood/home")["trending"]))
check("unknown film can't be counted", anon.req("/api/aiwood/films/no-such-film/watch", {}).get("ok") is False)
t4 = time.time()
check("Friday list sign-up works", anon.req("/api/aiwood/notify", {"email": "fan@watch.test", "topic": "news"}).get("ok"))
check("signing up twice is fine", anon.req("/api/aiwood/notify", {"email": "fan@watch.test", "topic": "news"}).get("ok"))
check("notify-me for an upcoming film works",
      anon.req("/api/aiwood/notify", {"email": "fan@watch.test", "topic": "soon:shadow-protocol"}).get("ok"))
check("bad email refused", anon.req("/api/aiwood/notify", {"email": "nope", "topic": "news"}).get("ok") is False)
check("unknown list refused", anon.req("/api/aiwood/notify", {"email": "fan@watch.test", "topic": "x y"}).get("ok") is False)
check("sign-ups need the page header", anon.req("/api/aiwood/notify", {"email": "a@b.test"}, xvoid=False).get("ok") is False)
check("admin is emailed about new sign-ups", T.outbox_after(t4, "admin@void.test") is not None)
subs = admin.req("/api/admin/aiwood/subscribers")
check("admin sees sign-ups (no duplicates)", subs.get("ok") and
      len([s for s in subs["subscribers"] if s["email"] == "fan@watch.test"]) == 2)
check("sign-up list is admin only", anon.req("/api/admin/aiwood/subscribers").get("ok") is False
      and maker.req("/api/admin/aiwood/subscribers").get("ok") is False)

print(f"\n{T.passed} passed, {T.failed} failed")
sys.exit(1 if T.failed else 0)
