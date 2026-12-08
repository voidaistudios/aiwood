#!/usr/bin/env python3
"""void-admin · Void AI Studios admin in the terminal (23 Nov 2026).

Runs on the server over SSH. It's not a web page, so nothing new is reachable from the internet. It reads the same
database as the site and uses the site's own approve/reject code, so creators get exactly the same emails.

    void-admin              menu
    void-admin summary      what's waiting and how many people signed up
    void-admin signups      newest accounts, email-list sign-ups and Nisha's briefs
    void-admin review       go through everything waiting, one at a time
    void-admin export       write CSV files (accounts, email list, briefs, submissions) to /var/lib/voidtools/exports
"""
import csv
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app  # noqa: E402  (the site's own code: same database, same emails)
_site_log = app.log
app.log = lambda *a: _site_log(*a) if any("FAILED" in str(x) or "ERROR" in str(x) for x in a) else None  # only problems

G, D, B, R, OK, X = "\033[38;5;179m", "\033[2m", "\033[1m", "\033[0m", "\033[38;5;84m", "\033[38;5;174m"
if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
    G = D = B = R = OK = X = ""
SITE = app.SITE


def db():
    return app.db()


def when(ts):
    return time.strftime("%d %b %Y %H:%M", time.localtime(ts)) if ts else "–"


def media(name):
    return f"{SITE}/api/media/{name}" if name else None


def ask(prompt, choices):
    while True:
        try:
            v = input(f"{G}{prompt}{R} ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return "q"
        if v in choices:
            return v
        print(f"  {D}Type one of: {', '.join(choices)}{R}")


def line(t=""):
    print(t)


def head(t):
    print(f"\n{B}{G}{t}{R}")


# ---------------------------------------------------------------- numbers
def counts():
    c = db()
    one = lambda q, *a: c.execute(q, a).fetchone()[0]  # noqa: E731
    return {
        "actors": one("SELECT COUNT(*) FROM actors WHERE status='pending'"),
        "films": one("SELECT COUNT(*) FROM films WHERE status='pending'"),
        "creators": one("SELECT COUNT(*) FROM creators WHERE status='pending'"),
        "posts": one("SELECT COUNT(*) FROM actor_posts WHERE status='pending'"),
        "edits": one("SELECT COUNT(*) FROM actors WHERE pending_at IS NOT NULL"),
        "tools": one("SELECT COUNT(*) FROM tools WHERE status='pending'"),
        "users": one("SELECT COUNT(*) FROM users"),
        "verified": one("SELECT COUNT(*) FROM users WHERE verified_at IS NOT NULL"),
        "users7": one("SELECT COUNT(*) FROM users WHERE created_at>?", app.now() - 7 * 86400),
        "subs": one("SELECT COUNT(DISTINCT email) FROM subscribers"),
        "subs7": one("SELECT COUNT(*) FROM subscribers WHERE created_at>?", app.now() - 7 * 86400),
        "leads": one("SELECT COUNT(*) FROM leads"),
        "leads7": one("SELECT COUNT(*) FROM leads WHERE created_at>?", app.now() - 7 * 86400),
    }


def summary():
    n = counts()
    waiting = n["actors"] + n["films"] + n["creators"] + n["posts"] + n["edits"] + n["tools"]
    head("VOID ADMIN · " + SITE.replace("https://", ""))
    line(f"  {B}Waiting for you: {waiting}{R}" + (f"  {D}(void-admin review){R}" if waiting else f"  {OK}all clear{R}"))
    for k, label in (("actors", "AI actors"), ("films", "films"), ("creators", "directors / studios"),
                     ("posts", "feed photos"), ("edits", "profile changes"), ("tools", "tools")):
        if n[k]:
            line(f"    {n[k]:>3}  {label}")
    line(f"  Accounts: {n['users']} ({n['verified']} confirmed), {n['users7']} new this week")
    line(f"  Email list: {n['subs']} {'person' if n['subs'] == 1 else 'people'}, {n['subs7']} sign-ups this week")
    line(f"  Nisha's briefs: {n['leads']}, {n['leads7']} this week")
    return n


# ---------------------------------------------------------------- who signed up
def signups(limit=25):
    c = db()
    head(f"Newest accounts (of {c.execute('SELECT COUNT(*) FROM users').fetchone()[0]})")
    for u in c.execute("SELECT u.*, (SELECT COUNT(*) FROM actors a WHERE a.user_id=u.id) na, "
                       "(SELECT COUNT(*) FROM films f WHERE f.user_id=u.id) nf, "
                       "(SELECT COUNT(*) FROM creators r WHERE r.user_id=u.id) nc, "
                       "(SELECT COUNT(*) FROM tools t WHERE t.user_id=u.id) nt "
                       "FROM users u ORDER BY u.created_at DESC LIMIT ?", (limit,)):
        how = "Google" if u["google_sub"] else ("password" if u["pw_hash"] else "given an actor")
        made = ", ".join(x for x in (f"{u['na']} actor" if u["na"] else "", f"{u['nf']} film" if u["nf"] else "",
                                     f"{u['nc']} profile" if u["nc"] else "", f"{u['nt']} tool" if u["nt"] else "") if x)
        line(f"  {when(u['created_at'])}  {B}{u['email']}{R}  {u['name'] or ''}  {D}{how}"
             f"{'' if u['verified_at'] else ', NOT confirmed'}{' · ' + made if made else ''}{R}")
    head("Email list sign-ups")
    rows = c.execute("SELECT * FROM subscribers ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    if not rows:
        line(f"  {D}none yet{R}")
    for s in rows:
        topic = "Friday list" if s["topic"] == "news" else "Notify · " + s["topic"].replace("soon:", "")
        line(f"  {when(s['created_at'])}  {s['email']}  {D}{topic}{R}")
    head("Nisha's inbox")
    rows = c.execute("SELECT * FROM leads ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    if not rows:
        line(f"  {D}no briefs yet{R}")
    for l in rows:
        line(f"  {when(l['created_at'])}  {B}{app.LEAD_TOPICS.get(l['topic'], l['topic'])}{R} · {l['name'] or ''} "
             f"<{l['email']}> {l['company'] or ''}")
        extra = " · ".join(x for x in (l["budget"], l["timeline"], "Japanese" if l["lang"] == "ja" else "") if x)
        if extra:
            line(f"      {D}{extra}{R}")
        if l["message"]:
            line(f"      “{l['message'][:300]}”")


# ---------------------------------------------------------------- review queue
def owner_of(uid):
    if not uid:
        return "Void AI Studios"
    u = db().execute("SELECT email, name FROM users WHERE id=?", (uid,)).fetchone()
    return f"{u['name'] or ''} <{u['email']}>" if u else "?"


def queue():
    c = db()
    items = []
    for r in c.execute("SELECT * FROM actors WHERE status='pending' ORDER BY updated_at"):
        items.append(("actors", r))
    for r in c.execute("SELECT * FROM films WHERE status='pending' ORDER BY updated_at"):
        items.append(("films", r))
    for r in c.execute("SELECT * FROM creators WHERE status='pending' ORDER BY updated_at"):
        items.append(("creators", r))
    for r in c.execute("SELECT * FROM actors WHERE pending_at IS NOT NULL ORDER BY pending_at"):
        items.append(("edits", r))
    for r in c.execute("SELECT p.*, a.username, a.name FROM actor_posts p JOIN actors a ON a.id=p.actor_id "
                       "WHERE p.status='pending' ORDER BY p.id"):
        items.append(("posts", r))
    for r in c.execute("SELECT * FROM tools WHERE status='pending' ORDER BY updated_at"):
        items.append(("tools", r))
    return items


def show(kind, r):
    if kind == "actors":
        line(f"{B}AI actor · {r['name']} · @{r['username']}{R}   {D}{r['kind']} · {r['style'] or ''}"
             f"{' · ' + r['style2'] if r['style2'] else ''}{R}")
        line(f"  From {owner_of(r['user_id'])} · sent {when(r['updated_at'])}")
        if r["bio"]:
            line(f"  “{r['bio']}”")
        line(f"  {D}Declared: not a real person · " + ("child character (Void)" if r["kind"] == app.CHILD_KIND else
                                                      "clearly an adult") + f" · has the rights{R}")
        for k in app.IMG_FIELDS:
            if r[k]:
                line(f"  {k:<8} {media(r[k])}")
    elif kind == "films":
        line(f"{B}Film · {r['title']}{R}   {D}{r['kind']} · {r['style']}{R}")
        line(f"  From {owner_of(r['user_id'])} · sent {when(r['updated_at'])}")
        line(f"  {r['url']}")
        if r["tagline"]:
            line(f"  “{r['tagline']}”")
        cast = app.film_cast(r["id"], public=False)
        line(f"  Cast: " + (", ".join(f"{x['name']} (@{x['username']})" for x in cast) or "none"))
        for k, lab in (("director_id", "Directed by"), ("studio_id", "Production")):
            cr = app.credit(r[k], private=True)
            if cr:
                line(f"  {lab}: {cr['name']} (@{cr['handle']})")
    elif kind == "creators":
        line(f"{B}{app.CREATOR_KINDS.get(r['kind'], '')} · {r['name']} · @{r['handle']}{R}   {D}{r['city'] or ''}{R}")
        line(f"  From {owner_of(r['user_id'])} · sent {when(r['updated_at'])}")
        if r["website"]:
            line(f"  {r['website']}")
        if r["bio"]:
            line(f"  “{r['bio']}”")
        if r["logo"]:
            line(f"  logo     {media(r['logo'])}")
    elif kind == "edits":
        line(f"{B}Profile change · {r['name']} · @{r['username']}{R}   {D}from {owner_of(r['user_id'])}{R}")
        if r["pending_headshot"]:
            line(f"  New picture: {media(r['pending_headshot'])}")
        if r["pending_bio"] is not None:
            line(f"  Short line now: {r['bio'] or '(empty)'}")
            line(f"  Short line new: {r['pending_bio'] or '(empty)'}")
        if r["pending_about"] is not None:
            line(f"  New description: {r['pending_about'] or '(empty)'}")
    elif kind == "posts":
        line(f"{B}Feed photo · {r['name']} · @{r['username']}{R}   {D}from {owner_of(r['user_id'])} · {when(r['created_at'])}{R}")
        line(f"  {media(r['image'])}")
        if r["caption"]:
            line(f"  “{r['caption']}”")
    elif kind == "tools":
        line(f"{B}Tool · {r['name']}{R}   {D}{r['category']} · {r['pricing']}{R}")
        line(f"  From {owner_of(r['user_id'])} · sent {when(r['updated_at'])}")
        line(f"  {r['url']}")
        line(f"  “{r['tagline']}”")


def act(kind, r, choice):
    if kind in ("actors", "films", "creators"):
        if choice == "r":
            reason = input(f"{G}Reason the creator will see (Enter for the standard one):{R} ").strip()
            app.review_action(kind, r["id"], "reject", reason)
            return "not selected, creator emailed" if kind == "actors" else "rejected, creator emailed"
        app.review_action(kind, r["id"], "approve")
        return "approved, creator emailed"
    if kind == "tools":
        if choice == "r":
            reason = input(f"{G}Reason the maker will see (Enter for the standard one):{R} ").strip()
            app.tool_action(r["id"], "reject", reason)
            return "rejected, maker emailed"
        app.tool_action(r["id"], "approve")
        return "approved, maker emailed"
    if kind == "posts":
        app.post_action(r["id"], "approve" if choice == "a" else "delete")
        return "approved" if choice == "a" else "deleted"
    if kind == "edits":
        app.edit_action(r["id"], "approve" if choice == "a" else "discard")
        return "approved" if choice == "a" else "discarded"


def review():
    items = queue()
    if not items:
        line(f"\n  {OK}Nothing waiting.{R}")
        return
    line(f"\n{len(items)} waiting. Images are links: open them in your browser to look.")
    done = 0
    for i, (kind, r) in enumerate(items, 1):
        line(f"\n{D}── {i} of {len(items)} ─────────────────────────────{R}")
        show(kind, r)
        if kind in ("posts", "edits"):
            ch = ask("[a]pprove  [d]elete/discard  [s]kip  [q]uit:", ["a", "d", "s", "q"])
        else:
            ch = ask("[a]pprove  [r]eject  [s]kip  [q]uit:", ["a", "r", "s", "q"])
        if ch == "q":
            break
        if ch == "s":
            continue
        if ch in ("r", "d") and ask("Sure? [y/n]:", ["y", "n"]) != "y":
            continue
        try:
            line(f"  {OK}✓ {act(kind, r, ch)}{R}")
            done += 1
        except app.Err as e:
            line(f"  {X}{e.msg}{R}")
    line(f"\n{done} done.")


# ---------------------------------------------------------------- export
def export():
    out = os.path.join(app.DATA, "exports", time.strftime("%Y%m%d-%H%M"))
    os.makedirs(out, exist_ok=True)
    c = db()
    sets = {
        "accounts.csv": ("SELECT email, name, CASE WHEN verified_at IS NULL THEN 'no' ELSE 'yes' END confirmed, "
                         "CASE WHEN google_sub IS NOT NULL THEN 'google' WHEN pw_hash IS NOT NULL THEN 'password' "
                         "ELSE 'given an actor' END sign_in, datetime(created_at,'unixepoch') joined, "
                         "datetime(last_login,'unixepoch') last_login FROM users ORDER BY created_at"),
        "email-list.csv": "SELECT email, topic list, datetime(created_at,'unixepoch') joined FROM subscribers ORDER BY created_at",
        "nisha-briefs.csv": ("SELECT datetime(created_at,'unixepoch') sent, topic, name, email, company, budget, timeline, "
                             "lang, message, page FROM leads ORDER BY id"),
        "ai-actors.csv": ("SELECT a.username, a.name, a.kind, a.style, a.status, u.email owner, "
                          "datetime(a.created_at,'unixepoch') sent FROM actors a LEFT JOIN users u ON u.id=a.user_id"),
        "films.csv": ("SELECT f.title, f.kind, f.style, f.status, f.views, f.url, u.email owner, "
                      "datetime(f.created_at,'unixepoch') sent FROM films f LEFT JOIN users u ON u.id=f.user_id"),
        "directors-studios.csv": ("SELECT r.handle, r.name, r.kind, r.city, r.website, r.status, u.email owner, "
                                  "datetime(r.created_at,'unixepoch') sent FROM creators r LEFT JOIN users u ON u.id=r.user_id"),
        "tools.csv": ("SELECT t.name, t.url, t.category, t.pricing, t.status, u.email owner, "
                      "datetime(t.created_at,'unixepoch') sent FROM tools t LEFT JOIN users u ON u.id=t.user_id"),
    }
    for fn, q in sets.items():
        cur = c.execute(q)
        with open(os.path.join(out, fn), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow([d[0] for d in cur.description])
            w.writerows(cur.fetchall())
    line(f"\n  {OK}Saved {len(sets)} CSV files in {out}{R}")
    line(f"  Copy them to your Mac:  scp -r root@<server>:{out} ~/Downloads/")


# ---------------------------------------------------------------- menu
def menu():
    while True:
        n = summary()
        line(f"\n  {B}1{R}  Review what's waiting")
        line(f"  {B}2{R}  Who signed up (accounts, email list, Nisha's briefs)")
        line(f"  {B}3{R}  Export everything to CSV")
        line(f"  {B}q{R}  Quit")
        ch = ask("Choose:", ["1", "2", "3", "q"])
        if ch == "1":
            review()
        elif ch == "2":
            signups()
            input(f"\n{D}Press Enter to go back…{R}")
        elif ch == "3":
            export()
        else:
            return


def wait_for_mail():
    """The site sends email on a background thread; give it time to finish before the tool exits."""
    for t in threading.enumerate():
        if t is not threading.main_thread():
            t.join(30)


def main():
    app.init_db()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "menu"
    try:
        {"menu": menu, "summary": summary, "signups": signups, "review": review, "export": export}.get(
            cmd, lambda: print(__doc__))()
    finally:
        wait_for_mail()


if __name__ == "__main__":
    main()
