"""Checks for the 23 Nov 2026 additions: AI documentaries, directors and production houses, and Nisha's inbox.
  python3 test_aiwood_creators.py http://127.0.0.1:8899 /tmp/vtdata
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
maker, _ = user("dir@maker.test", "Dee Rector")
other, _ = user("other@maker.test", "Other")

print("documentaries")
check("Documentary is a film kind", "Documentary" in anon.req("/api/aiwood/meta")["film_kinds"])
check("home has a documentaries list", anon.req("/api/aiwood/home").get("documentaries") == [])

print("directors and studios")
check("handle check works", anon.req("/api/aiwood/handle?h=dee.rector").get("available") is True)
check("reserved handles refused", anon.req("/api/aiwood/handle?h=nisha").get("available") is False)
body = {"handle": "dee.rector", "kind": "director", "name": "Dee Rector", "bio": "AI filmmaker from Pune.",
        "website": "https://dee.example.com", "city": "Pune", "logo": img(600, 600), "represent": True}
check("needs the 'this is me' confirmation", maker.req("/api/aiwood/creators", dict(body, represent=False)).get("ok") is False)
check("bad website refused", maker.req("/api/aiwood/creators", dict(body, website="javascript:alert(1)")).get("ok") is False)
check("signed-out can't register", anon.req("/api/aiwood/creators", body).get("ok") is False)
t0 = time.time()
r = maker.req("/api/aiwood/creators", body)
check("director registers, waits for review", r.get("ok") and r["creator"]["status"] == "pending", r)
did = r["creator"]["id"]
check("admin emailed", bool(T.outbox_after(t0, "admin@void.test")))
r = maker.req("/api/aiwood/creators", dict(body, handle="moonlit.pictures", kind="studio", name="Moonlit Pictures", logo=None))
sid = r["creator"]["id"]
check("same person registers a production house", r.get("ok") and r["creator"]["kind_label"] == "Production house", r)
check("taken handle refused", other.req("/api/aiwood/creators", dict(body)).get("ok") is False)
check("pending profiles aren't public", anon.req("/api/aiwood/creators/dee.rector").get("ok") is False)
check("admin sees them in review", len(admin.req("/api/admin/aiwood?type=creators&status=pending")["items"]) == 2)
t1 = time.time()
admin.req(f"/api/admin/aiwood/creators/{did}/approve", {})
admin.req(f"/api/admin/aiwood/creators/{sid}/approve", {})
check("owner emailed when live", "live on AIwood" in T.body_of(T.outbox_after(t1, "dir@maker.test")))
check("public list has both", {c["handle"] for c in anon.req("/api/aiwood/creators")["creators"]} == {"dee.rector", "moonlit.pictures"})
check("filter by kind", [c["handle"] for c in anon.req("/api/aiwood/creators?kind=studio")["creators"]] == ["moonlit.pictures"])
mine = maker.req("/api/aiwood/mine")
check("owner can credit own profiles", mine["creditable"]["director"] == [{"handle": "dee.rector", "name": "Dee Rector"}]
      and mine["creditable"]["studio"][0]["handle"] == "moonlit.pictures", mine.get("creditable"))
check("others can't", other.req("/api/aiwood/mine")["creditable"] == {"director": [], "studio": []})

print("credited documentary")
film = {"title": "Rivers of Light", "url": "https://youtu.be/dQw4w9WgXcQ", "kind": "Documentary", "style": "Realistic",
        "runtime": "12:30", "year": "2026", "tagline": "A river told by the machines that map it.", "cast": [],
        "director": "dee.rector", "studio": "moonlit.pictures"}
check("can't credit someone else's profile", other.req("/api/aiwood/films", film).get("ok") is False)
check("wrong kind refused", maker.req("/api/aiwood/films", dict(film, director="moonlit.pictures")).get("ok") is False)
r = maker.req("/api/aiwood/films", film)
check("documentary submitted with credits", r.get("ok") and r["film"]["director"]["handle"] == "dee.rector"
      and r["film"]["studio"]["name"] == "Moonlit Pictures", r)
admin.req(f"/api/admin/aiwood/films/{r['film']['id']}/approve", {})
f = anon.req("/api/aiwood/films/rivers-of-light")["film"]
check("film page shows Directed by and production", f["director"]["name"] == "Dee Rector" and f["studio"]["handle"] == "moonlit.pictures")
check("documentaries filter", [x["slug"] for x in anon.req("/api/aiwood/films?kind=Documentary")["films"]] == ["rivers-of-light"])
check("home lists it under documentaries", [x["slug"] for x in anon.req("/api/aiwood/home")["documentaries"]] == ["rivers-of-light"])
check("search finds films by director", "rivers-of-light" in [x["slug"] for x in anon.req("/api/aiwood/films?q=rector")["films"]])
cp = anon.req("/api/aiwood/creators/dee.rector")
check("director page lists the film", [x["slug"] for x in cp["films"]] == ["rivers-of-light"] and cp["creator"]["city"] == "Pune")
check("live handle can't be changed", maker.req(f"/api/aiwood/creators/{did}/update", dict(body, handle="new.handle", logo=None)).get("ok") is False)
r = maker.req(f"/api/aiwood/creators/{did}/update", dict(body, bio="New bio", logo=None))
check("editing sends it back to review and hides it", r.get("ok") and r["creator"]["status"] == "pending"
      and anon.req("/api/aiwood/creators/dee.rector").get("ok") is False)
check("credit disappears while in review", anon.req("/api/aiwood/films/rivers-of-light")["film"]["director"] is None)
check("delete own profile", maker.req(f"/api/aiwood/creators/{sid}/delete", {}).get("ok")
      and anon.req("/api/aiwood/films/rivers-of-light")["film"]["studio"] is None)
check("strangers can't delete", other.req(f"/api/aiwood/creators/{did}/delete", {}).get("ok") is False)

print("Nisha's inbox")
t2 = time.time()
r = anon.req("/api/leads", {"topic": "ad", "name": "Kenji", "email": "kenji@brand.test", "company": "Brand KK",
                            "budget": "Under $2,000", "timeline": "This month", "message": "30s ad for our tea.", "lang": "ja"})
check("visitor leaves a brief", r.get("ok"), r)
mail = T.body_of(T.outbox_after(t2, "admin@void.test"))
check("you're emailed the brief", "Brand KK" in mail and "kenji@brand.test" in mail and "Japanese" in mail, mail[:300])
check("bad email refused", anon.req("/api/leads", {"topic": "ad", "email": "nope"}).get("ok") is False)
check("needs the page header", anon.req("/api/leads", {"email": "a@b.test"}, xvoid=False).get("ok") is False)
ls = admin.req("/api/admin/leads")
check("admin sees briefs", ls.get("ok") and ls["leads"][0]["company"] == "Brand KK")
check("briefs are admin only", anon.req("/api/admin/leads").get("ok") is False and maker.req("/api/admin/leads").get("ok") is False)

print(f"\n{T.passed} passed, {T.failed} failed")
sys.exit(1 if T.failed else 0)
