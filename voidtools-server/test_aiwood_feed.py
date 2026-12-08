"""Checks for the 22 Nov 2026 AIwood additions: MIRA as a child character (Storybook + Anime), handing an AI actor
to someone by email with a sign-in link, the studio (description + feed), and review of child-character posts.
Same setup as test_aiwood.py:
  python3 test_aiwood_feed.py http://127.0.0.1:8899 /tmp/vtdata
"""
import os
import sys
import time
import types

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_aiwood.py"), encoding="utf-8").read()
A = types.ModuleType("A")
A.__file__ = os.path.abspath(__file__)
exec(compile(_src.split('print("aiwood · public")')[0], "test_aiwood_helpers", "exec"), A.__dict__)
T, BASE, check, img, user, actor_body = A.T, A.BASE, A.check, A.img, A.user, A.actor_body

anon = T.Client()
admin, _ = user("admin@void.test", "Void Admin")

print("mira")
mira = anon.req("/api/aiwood/actors/mira")
m = mira.get("actor") or {}
check("MIRA is a child character", m.get("kind") == "AI child character" and m.get("child") is True, m)
check("MIRA is Storybook and Anime", m.get("style") == "Storybook" and m.get("style2") == "Anime", m)
check("Storybook is a style", "Storybook" in anon.req("/api/aiwood/meta")["styles"])
check("Anime filter finds MIRA through her second style",
      "mira" in [a["username"] for a in anon.req("/api/aiwood/actors?style=Anime")["actors"]])
check("public actor page has an empty feed", mira.get("posts") == [] and mira.get("more") is False, mira)

print("child characters are admin-only")
maker, _ = user("kid@maker.test", "Kid Maker")
r = maker.req("/api/aiwood/actors", actor_body(username="tiny.tim", kind="AI child character", adult=False))
check("a creator can't register a child character", r.get("ok") is False and "child" in r.get("error", "").lower(), r)
r = admin.req("/api/aiwood/actors", actor_body(username="pip.small", name="PIP", kind="AI child character",
                                                style="Storybook", style2="Anime", adult=False))
check("admin can register one without the adult declaration", r.get("ok"), r)

print("transfer")
mid = m["id"]
t0 = time.time()
r = maker.req(f"/api/admin/aiwood/actors/{mid}/transfer", {"email": "new.owner@fan.test"})
check("only admins can transfer", r.get("ok") is False)
r = admin.req(f"/api/admin/aiwood/actors/{mid}/transfer", {"email": "new.owner@fan.test", "name": "Riya"})
check("admin transfers MIRA to a new email", r.get("ok") and r["owner"]["email"] == "new.owner@fan.test", r)
mail = T.outbox_after(t0, "new.owner@fan.test")
body = T.body_of(mail) if mail else ""
check("the new owner is emailed", bool(mail) and "MIRA" in body)
link = T.link_in(mail, r"http://127\.0\.0\.1:8899/api/aiwood/manage\?token=[\w-]+&u=mira")
check("the email has a direct manage link", link is not None, body[:400])
check("the email says child-character changes are checked", "checked by Void" in body)
owner = T.Client()
r = owner.req(link.replace(BASE, "")) if link else {}
check("the link signs them in and opens the studio", r.get("_status") == 303 and
      (r.get("_location") or "").startswith("/aiwood/studio.html?u=mira"), r)
me = owner.req("/api/me")["user"]
check("their account is confirmed by the link", me and me["verified"] and me["email"] == "new.owner@fan.test", me)
r = T.Client().req(link.replace(BASE, "")) if link else {}
check("the link works once", r.get("_status") == 303 and "error=manage" in (r.get("_location") or ""), r)
check("signing in with no password explains what to do",
      "Forgot password" in T.Client().req("/api/auth/login", {"email": "new.owner@fan.test", "password": "whatever12"}).get("error", ""))
pip_id = admin.req("/api/aiwood/mine")["actors"][0]["id"]
admin.req(f"/api/admin/aiwood/actors/{pip_id}/approve", {})
admin.req(f"/api/admin/aiwood/actors/{pip_id}/transfer", {"email": "later@fan.test"})
t1 = time.time()
T.Client().req("/api/auth/signup", {"name": "Later", "email": "later@fan.test", "password": "longenough1"})
check("signing up before using the link sends a set-password link",
      "reset=" in T.body_of(T.outbox_after(t1, "later@fan.test")))

print("studio")
st = owner.req("/api/aiwood/studio/mira")
check("owner opens MIRA's studio", st.get("ok") and st["actor"]["username"] == "mira", st)
check("owner's studio list has MIRA", [a["username"] for a in owner.req("/api/aiwood/studio")["actors"]] == ["mira"])
check("strangers can't open it", maker.req("/api/aiwood/studio/mira").get("ok") is False
      and anon.req("/api/aiwood/studio/mira").get("ok") is False)
r = owner.req(f"/api/aiwood/actors/{mid}/about", {"bio": "A girl whose shadow talks back.",
                                                 "about": "MIRA is nine.\nShe draws in the margins of everything."})
check("child character description change waits for review", r.get("ok") and r.get("held") is True
      and r["actor"]["pending_about"].startswith("MIRA is nine"), r)
check("public profile unchanged until approved", "talks back" not in anon.req("/api/aiwood/actors/mira")["actor"]["bio"])
t2 = time.time()
r = owner.req(f"/api/aiwood/actors/{mid}/posts", {"image": img(1080, 1350), "caption": "First day of school"})
check("owner posts a photo", r.get("ok") and r["post"]["status"] == "pending" and r.get("held"), r)
owner.req(f"/api/aiwood/actors/{mid}/posts", {"image": img(1080, 1080, (30, 60, 90)), "caption": "Shadow puppets"})
check("admin is emailed once about the new photos", bool(T.outbox_after(t2, "admin@void.test")))
check("held photos aren't public yet", anon.req("/api/aiwood/actors/mira")["posts"] == [])
check("owner sees them in the studio", len(owner.req("/api/aiwood/studio/mira")["posts"]) == 2)
check("tiny images are refused", owner.req(f"/api/aiwood/actors/{mid}/posts", {"image": img(100, 100)}).get("ok") is False)
check("non-images are refused", owner.req(f"/api/aiwood/actors/{mid}/posts", {"image": "data:text/plain;base64,aGk="}).get("ok") is False)
check("strangers can't post", maker.req(f"/api/aiwood/actors/{mid}/posts", {"image": img()}).get("ok") is False)

print("profile picture")
r = owner.req(f"/api/aiwood/actors/{mid}/headshot", {"image": img(900, 1200, (200, 120, 160))})
check("owner sends MIRA a new picture, held for review", r.get("ok") and r.get("held") and r["actor"]["pending_headshot"], r)
check("public picture unchanged until approved", anon.req("/api/aiwood/actors/mira")["actor"]["headshot"] is None)
check("strangers can't change it", maker.req(f"/api/aiwood/actors/{mid}/headshot", {"image": img()}).get("ok") is False)
check("tiny pictures refused", owner.req(f"/api/aiwood/actors/{mid}/headshot", {"image": img(120, 120)}).get("ok") is False)

print("review")
q = admin.req("/api/admin/aiwood/posts?status=pending")
check("admin sees 2 photos and 1 profile change waiting", q.get("ok") and len(q["posts"]) == 2 and len(q["edits"]) == 1
      and q["waiting"] == 3 and q["edits"][0]["pending_headshot"], q)
check("review list is admin only", owner.req("/api/admin/aiwood/posts").get("ok") is False)
p1, p2 = q["posts"][0]["id"], q["posts"][1]["id"]
check("approve a photo", admin.req(f"/api/admin/aiwood/posts/{p1}/approve", {}).get("ok"))
check("delete a photo", admin.req(f"/api/admin/aiwood/posts/{p2}/delete", {}).get("ok"))
check("approve the description", admin.req(f"/api/admin/aiwood/actors/{mid}/edit/approve", {}).get("ok"))
check("approving applies the new picture", (anon.req("/api/aiwood/actors/mira")["actor"]["headshot"] or "").startswith("/api/media/actor-"))
r = owner.req(f"/api/aiwood/actors/{mid}/headshot", {"image": img(900, 1200, (10, 120, 160))})
before = anon.req("/api/aiwood/actors/mira")["actor"]["headshot"]
admin.req(f"/api/admin/aiwood/actors/{mid}/edit/discard", {})
check("discarding a picture keeps the old one and the text", anon.req("/api/aiwood/actors/mira")["actor"]["headshot"] == before
      and anon.req("/api/aiwood/actors/mira")["actor"]["bio"] == "A girl whose shadow talks back.")
pub = anon.req("/api/aiwood/actors/mira")
check("approved photo and description are public", len(pub["posts"]) == 1 and pub["posts"][0]["caption"] == "Shadow puppets"
      and pub["actor"]["bio"] == "A girl whose shadow talks back." and "margins" in pub["actor"]["about"], pub)
check("MIRA stays Selected and visible throughout", pub["actor"]["kind"] == "AI child character")

print("adult actor: live straight away, unlimited feed with paging")
fan, _ = user("farah.fan@fan.test", "Farah Fan")
fid = anon.req("/api/aiwood/actors/farah")["actor"]["id"]
admin.req(f"/api/admin/aiwood/actors/{fid}/transfer", {"email": "farah.fan@fan.test"})
check("an existing account gets the actor too", "farah" in [a["username"] for a in fan.req("/api/aiwood/mine")["actors"]])
r = fan.req(f"/api/aiwood/actors/{fid}/about", {"bio": "She's too perfect.", "about": "FARAH plays the friend you made up."})
r = fan.req(f"/api/aiwood/actors/{fid}/headshot", {"image": img(900, 1200, (90, 90, 90))})
check("adult actor's new picture goes live at once", r.get("ok") and not r.get("held")
      and anon.req("/api/aiwood/actors/farah")["actor"]["headshot"] == r["actor"]["headshot"], r)
check("adult actor's description goes live at once", r.get("held") is False
      and anon.req("/api/aiwood/actors/farah")["actor"]["about"] == "FARAH plays the friend you made up.", r)
for i in range(27):
    r = fan.req(f"/api/aiwood/actors/{fid}/posts", {"image": img(600, 600, (i * 9, 40, 80)), "caption": f"Post {i + 1}"})
check("27 posts go live without review", r.get("ok") and r["post"]["status"] == "live", r)
pg = anon.req("/api/aiwood/actors/farah")
check("profile shows the newest 24 and says there's more", len(pg["posts"]) == 24 and pg["more"] is True
      and pg["posts"][0]["caption"] == "Post 27", (len(pg["posts"]), pg.get("more")))
pg2 = anon.req(f"/api/aiwood/actors/farah/posts?before={pg['posts'][-1]['id']}")
check("the next page has the other 3", len(pg2["posts"]) == 3 and pg2["more"] is False and pg2["posts"][-1]["caption"] == "Post 1")
pid = pg["posts"][0]["id"]
check("strangers can't delete a post", maker.req(f"/api/aiwood/posts/{pid}/delete", {}).get("ok") is False)
check("owner deletes a post", fan.req(f"/api/aiwood/posts/{pid}/delete", {}).get("ok")
      and anon.req("/api/aiwood/actors/farah")["posts"][0]["caption"] == "Post 26")
check("owner still can't delete a Void Original", fan.req(f"/api/aiwood/actors/{fid}/delete", {}).get("ok") is False)
check("posts need the page header", fan.req(f"/api/aiwood/actors/{fid}/posts", {"image": img()}, xvoid=False).get("ok") is False)

print("hand back")
check("admin hands MIRA back to Void", admin.req(f"/api/admin/aiwood/actors/{mid}/transfer", {"email": ""}).get("owner", 1) is None)
check("old owner loses access", owner.req("/api/aiwood/studio/mira").get("ok") is False)

print(f"\n{T.passed} passed, {T.failed} failed")
sys.exit(1 if T.failed else 0)
