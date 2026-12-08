"""Checks for the 4 Dec 2026 additions: hire a creator (open for work, services, portfolio, briefs) and whole seasons.
  python3 test_aiwood_market.py http://127.0.0.1:8899 /tmp/vtdata
"""
import os
import sys
import time
import types

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_aiwood.py"), encoding="utf-8").read()
A = types.ModuleType("A")
A.__file__ = os.path.abspath(__file__)
exec(compile(_src.split('print("aiwood · public")')[0], "test_aiwood_helpers", "exec"), A.__dict__)
T, BASE, check, img, user = A.T, A.BASE, A.check, A.img, A.user

anon = T.Client()
admin, _ = user("admin@void.test", "Void Admin")
kev, _ = user("kev@maker.test", "Kevin")
other, _ = user("other@maker.test", "Other")

print("AI creator profiles")
body = {"handle": "kevin.slfr", "kind": "creator", "name": "Kevin Germin", "bio": "UGC and AI ads.",
        "website": "https://kev.example.com", "city": "Lisbon", "represent": True}
r = kev.req("/api/aiwood/creators", body)
check("AI creator is a profile kind", r.get("ok") and r["creator"]["kind_label"] == "AI creator", r)
cid = r["creator"]["id"]
check("new profiles aren't open for work", r["creator"]["hire"] is False and r["creator"]["services"] == [])
mine = kev.req("/api/aiwood/mine")
check("films still credit only directors and studios", set(mine["creditable"]) == {"director", "studio"})
check("services listed for the form", "UGC videos" in mine["services"])

print("open for work")
check("needs a service", kev.req(f"/api/aiwood/creators/{cid}/hire", {"hire": True, "services": []}).get("ok") is False)
check("others can't switch it", other.req(f"/api/aiwood/creators/{cid}/hire",
                                          {"hire": True, "services": ["UGC videos"]}).get("ok") is False)
r = kev.req(f"/api/aiwood/creators/{cid}/hire", {"hire": True, "services": ["UGC videos", "AI video ads", "Bogus"],
                                                  "rate": "From $150"})
check("owner opens for work", r.get("ok") and r["creator"]["hire"] and r["creator"]["services"] == ["UGC videos", "AI video ads"], r)
check("switch keeps the review status", r["creator"]["status"] == "pending")
check("not public before review", anon.req("/api/aiwood/creators?hire=1")["creators"] == [])
admin.req(f"/api/admin/aiwood/creators/{cid}/approve", {})
lst = anon.req("/api/aiwood/creators?hire=1")["creators"]
check("hire list shows the creator", [c["handle"] for c in lst] == ["kevin.slfr"] and lst[0]["rate"] == "From $150", lst)
check("filter by service", [c["handle"] for c in anon.req("/api/aiwood/creators?hire=1&service=UGC+videos")["creators"]] == ["kevin.slfr"])
check("other service: none", anon.req("/api/aiwood/creators?hire=1&service=Voiceover")["creators"] == [])
check("kind filter works", [c["handle"] for c in anon.req("/api/aiwood/creators?kind=creator")["creators"]] == ["kevin.slfr"])

print("portfolio")
check("bad link refused", kev.req(f"/api/aiwood/creators/{cid}/work", {"title": "Ad", "url": "javascript:alert(1)"}).get("ok") is False)
check("others can't add", other.req(f"/api/aiwood/creators/{cid}/work", {"title": "Ad", "url": "https://youtu.be/dQw4w9WgXcQ"}).get("ok") is False)
r = kev.req(f"/api/aiwood/creators/{cid}/work", {"title": "Sneaker launch ad", "url": "https://youtu.be/dQw4w9WgXcQ",
                                                  "client": "Stride Co", "kind": "Client work"})
check("owner adds client work", r.get("ok") and r["work"][0]["youtube_id"] == "dQw4w9WgXcQ" and r["work"][0]["client"] == "Stride Co", r)
r = kev.req(f"/api/aiwood/creators/{cid}/work", {"title": "Skincare UGC", "url": "https://www.instagram.com/p/abc123/", "kind": "UGC"})
check("instagram link kept as a link", r["work"][0]["host"] == "instagram.com" and r["work"][0]["youtube_id"] is None, r)
wid = r["work"][0]["id"]
p = anon.req("/api/aiwood/creators/kevin.slfr")
check("profile shows the work", len(p["work"]) == 2 and p["creator"]["hire"])
check("others can't delete", other.req(f"/api/aiwood/work/{wid}/delete", {}).get("ok") is False)
check("owner deletes", len(kev.req(f"/api/aiwood/work/{wid}/delete", {})["work"]) == 1)

print("briefs")
brief = {"name": "Priya", "email": "priya@brand.test", "company": "Brand", "service": "UGC videos", "budget": "$500",
         "timeline": "2 weeks", "message": "We need five UGC-style AI videos for a skincare launch."}
check("needs a real email", anon.req("/api/aiwood/creators/kevin.slfr/brief", dict(brief, email="nope")).get("ok") is False)
check("needs a message", anon.req("/api/aiwood/creators/kevin.slfr/brief", dict(brief, message="hi")).get("ok") is False)
t0 = time.time()
check("brief sent", anon.req("/api/aiwood/creators/kevin.slfr/brief", brief).get("ok") is True)
time.sleep(0.5)
m = T.outbox_after(t0, "kev@maker.test")
check("creator emailed", m and "skincare launch" in T.body_of(m))
check("reply goes to the visitor", "Reply-To: priya@brand.test" in m)
check("Void gets a copy", bool(T.outbox_after(t0, "admin@void.test")))
leads = admin.req("/api/admin/leads")["leads"]
check("brief in the admin inbox", leads[0]["topic"] == "hire" and leads[0]["creator"] == "kevin.slfr", leads[:1])
kev.req(f"/api/aiwood/creators/{cid}/hire", {"hire": False, "services": ["UGC videos"]})
check("closed creators take no briefs", anon.req("/api/aiwood/creators/kevin.slfr/brief", brief).get("ok") is False)
check("and leave the hire list", anon.req("/api/aiwood/creators?hire=1")["creators"] == [])

print("whole season")
eps = [{"title": "The Signal", "url": "https://youtu.be/aaaaaaaaaa1", "runtime": "5:10"},
       {"title": "", "url": "https://youtu.be/aaaaaaaaaa2", "runtime": "4:50"},
       {"title": "Zero Hour", "url": "https://youtu.be/aaaaaaaaaa3"}]
season = {"series": "Zero Hour", "season": 1, "style": "Realistic", "year": "2026", "tagline": "The city went quiet.",
          "poster": img(900, 1200), "cast": [], "episodes": eps}
check("needs a name", kev.req("/api/aiwood/seasons", dict(season, series="")).get("ok") is False)
check("bad link names the episode", "Episode 2" in (kev.req("/api/aiwood/seasons", dict(season, episodes=[eps[0], dict(eps[1], url="ftp://x")])).get("error") or ""))
check("duplicate links refused", kev.req("/api/aiwood/seasons", dict(season, episodes=[eps[0], eps[0]])).get("ok") is False)
t1 = time.time()
r = kev.req("/api/aiwood/seasons", season)
check("season sent", r.get("ok") and len(r["films"]) == 3, r)
check("episodes numbered", [f["series"]["episode"] for f in r["films"]] == [1, 2, 3])
check("untitled episode named", r["films"][1]["title"] == "Episode 2")
check("all in review", {f["status"] for f in r["films"]} == {"pending"} and all(f["poster"] for f in r["films"]))
check("Void emailed the episode list", "E3  Zero Hour" in T.body_of(T.outbox_after(t1, "admin@void.test")))
slug = r["series"]["slug"]
check("someone else can't take the name", other.req("/api/aiwood/seasons", dict(season, episodes=[
    {"title": "X", "url": "https://youtu.be/bbbbbbbbbb1"}], poster=None)).get("ok") is False)
check("not public before review", anon.req(f"/api/aiwood/series/{slug}").get("ok") is False)
check("admin list shows them", len(admin.req("/api/admin/aiwood?type=films&status=pending")["items"]) == 3)
check("only admins approve seasons", kev.req("/api/admin/aiwood/seasons/approve", {"series": slug, "season": 1}).get("ok") is False)
t2 = time.time()
r = admin.req("/api/admin/aiwood/seasons/approve", {"series": slug, "season": 1})
check("admin approves the season in one go", r.get("approved") == 3, r)
check("owner gets one email", "season 1 are now listed" in T.body_of(T.outbox_after(t2, "kev@maker.test")))
s = anon.req(f"/api/aiwood/series/{slug}")
check("series page has the season", s.get("ok") and [e["series"]["episode"] for e in s["seasons"][0]["episodes"]] == [1, 2, 3], s)
r = kev.req("/api/aiwood/seasons", dict(season, season=1, poster=None, episodes=[{"title": "Aftershock", "url": "https://youtu.be/aaaaaaaaaa4"}]))
check("more episodes continue the numbering", r.get("ok") and r["films"][0]["series"]["episode"] == 4, r)
r = kev.req("/api/aiwood/seasons", dict(season, season=2, poster=None, episodes=[{"title": "Daylight", "url": "https://youtu.be/aaaaaaaaaa5"}]))
check("season 2 starts at episode 1", r.get("ok") and r["films"][0]["series"]["episode"] == 1)
admin.req("/api/admin/aiwood/seasons/approve", {"series": slug, "season": 1})
admin.req("/api/admin/aiwood/seasons/approve", {"series": slug, "season": 2})
home = anon.req("/api/aiwood/home")["films"]
check("home shows one card per season", len([f for f in home if f.get("series")]) == 2, [f["title"] for f in home])
check("film list too", len([f for f in anon.req("/api/aiwood/films")["films"] if f.get("series")]) == 2)
check("all episodes on request", len([f for f in anon.req("/api/aiwood/films?episodes=1&kind=Series+episode")["films"] if f["series"]]) == 5)
check("search finds any episode", [f["title"] for f in anon.req("/api/aiwood/films?q=aftershock")["films"]] == ["Aftershock"])
check("creator page lists the series", [x["slug"] for x in anon.req("/api/aiwood/creators/kevin.slfr")["series"]] == [slug])
check("single film upload still works", kev.req("/api/aiwood/films", {"title": "Solo", "url": "https://youtu.be/cccccccccc1",
                                                                        "kind": "Short film", "style": "Anime", "cast": []}).get("ok"))

print(f"\n{T.passed} passed, {T.failed} failed")
sys.exit(1 if T.failed else 0)
