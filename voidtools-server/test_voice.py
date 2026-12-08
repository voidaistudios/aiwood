"""End-to-end checks for Void Voice Studio (29 Nov 2026). Uses the fake engine, so no model is needed:
  VV_FAKE=1 VV_ROOT=/tmp/vtdata/voice python3 voice_engine.py &
  VT_DATA=/tmp/vtdata VT_SITE_URL=http://127.0.0.1:8899 VT_INSECURE_COOKIES=1 VT_ADMIN_EMAILS=admin@void.test \
    VT_NOTIFY_EMAIL=admin@void.test VT_RATE_SCALE=50 VT_VOICE_DAILY_CHARS=400 python3 app.py &
  python3 devserver.py SITE 8899 8810 &
  python3 test_voice.py http://127.0.0.1:8899 /tmp/vtdata
Optional 3rd argument: the engine's pid, to check what happens when it's offline.
"""
import base64
import io
import math
import os
import signal
import sys
import time
import types
import wave

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_aiwood.py"), encoding="utf-8").read()
A = types.ModuleType("A")
A.__file__ = os.path.abspath(__file__)
exec(compile(_src.split('print("aiwood · public")')[0], "test_aiwood_helpers", "exec"), A.__dict__)
T, check, user = A.T, A.check, A.user


def wav_b64(secs, freq=180):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        n = int(24000 * secs)
        w.writeframes(b"".join(int(9000 * math.sin(2 * math.pi * freq * i / 24000) *
                                   (0.6 + 0.4 * math.sin(i / 900.0))).to_bytes(2, "little", signed=True)
                               for i in range(n)))
    return "data:audio/wav;base64," + base64.b64encode(b.getvalue()).decode()


def wait_job(c, tok, secs=20):
    t = time.time()
    while time.time() - t < secs:
        j = c.req("/api/voice/jobs/" + tok)
        if j.get("job", {}).get("status") in ("done", "failed"):
            return j["job"]
        time.sleep(0.3)
    return c.req("/api/voice/jobs/" + tok).get("job")


def wait_preview(c, key, secs=20):
    t = time.time()
    while time.time() - t < secs:
        p = c.req("/api/voice/preview/" + key)
        if p.get("status") in ("done", "failed") or not p.get("ok"):
            return p
        time.sleep(0.3)
    return p


print("voice · public")
anon = T.Client()
info = anon.req("/api/voice/info")
check("info works signed out", info.get("ok") and info["user"] is None, info)
check("engine is online", info["engine"]["online"] and info["engine"]["cloning"], info.get("engine"))
check("21 built-in voices", len(info["builtin"]) == 21 and info["builtin"][0] == {"key": "b:alba", "name": "Alba"})
check("signed out can't make a voiceover", anon.req("/api/voice/jobs", {"text": "Hi", "voice": "b:alba"})["_status"] == 401)
p = wait_preview(anon, "b:alba")
check("built-in sample plays without signing in", p.get("status") == "done" and p["url"].endswith(".mp3"), p)
a = anon.req(p["url"])
check("sample is an mp3", a["_status"] == 200 and (a.get("_raw", b"")[:3] == b"ID3" or a.get("_raw", b"")[:1] == b"\xff"), a.get("_status"))
check("unknown sample is 404", anon.req("/api/voice/preview/b:nobody")["_status"] == 404)
check("sample works with an encoded colon", anon.req("/api/voice/preview/b%3Aalba").get("status") == "done")

print("voice · text to speech")
u1, _ = user("voice1@void.test", "Voice One")
u2, _ = user("voice2@void.test", "Voice Two")
r = u1.req("/api/voice/jobs", {"text": "Hello from Void Voice Studio. This is a test.", "voice": "b:marius"})
check("voiceover queued", r.get("ok") and r["job"]["status"] in ("queued", "working") and r["job"]["position"] >= 0, r)
tok = r["job"]["token"]
j = wait_job(u1, tok)
check("voiceover done", j and j["status"] == "done" and j["url"] and j["voice_name"] == "Marius", j)
check("duration is set", j and j["duration"] and j["duration"] > 0.5, j)
check("audio downloads", u1.req(j["url"])["_status"] == 200)
check("someone else can't see the job", u2.req("/api/voice/jobs/" + tok)["_status"] == 404)
mine = u1.req("/api/voice/mine")
check("history lists it", mine.get("ok") and mine["jobs"][0]["token"] == tok, mine)
check("quota counts characters", mine["quota"]["used"] == len("Hello from Void Voice Studio. This is a test."), mine.get("quota"))
check("empty text refused", u1.req("/api/voice/jobs", {"text": " ", "voice": "b:alba"})["_status"] == 400)
check("too long refused", u1.req("/api/voice/jobs", {"text": "a" * 3001, "voice": "b:alba"})["_status"] == 400)
check("bad voice refused", u1.req("/api/voice/jobs", {"text": "Hi there", "voice": "b:nobody"})["_status"] == 400)
r = u1.req("/api/voice/jobs", {"text": "x" * 360, "voice": "b:alba"})
check("daily limit (400 in tests) is enforced", r["_status"] == 429 and "left" in r.get("error", ""), r)
d = u1.req("/api/voice/jobs/" + tok + "/delete", {})
check("delete a voiceover", d.get("ok") and u1.req(j["url"])["_status"] == 404, d)

print("voice · clones")
r = u2.req("/api/voice/clones", {"name": "Me", "audio": wav_b64(6)})
check("clone needs consent", r["_status"] == 400 and "confirm" in r.get("error", ""), r)
r = u2.req("/api/voice/clones", {"name": "Me", "audio": wav_b64(2), "consent": "mine", "agree": True})
check("clone needs 5 seconds", r["_status"] == 400 and "5 seconds" in r.get("error", ""), r)
r = u2.req("/api/voice/clones", {"name": "Me", "audio": "data:image/png;base64,AAAA", "consent": "mine", "agree": True})
check("clone needs audio", r["_status"] == 400, r)
r = u2.req("/api/voice/clones", {"name": "My voice", "audio": wav_b64(7), "consent": "mine", "agree": True})
check("clone saved", r.get("ok") and r["voice"]["key"].startswith("u:") and r["voice"]["consent"] == "This is my own voice.", r)
key = r["voice"]["key"]
info2 = u2.req("/api/voice/info")
check("clone listed as mine", [v["key"] for v in info2["mine"]] == [key])
check("others don't see it", u1.req("/api/voice/info")["mine"] == [])
check("others can't use it", u1.req("/api/voice/jobs", {"text": "Hello", "voice": key})["_status"] == 404)
r = u2.req("/api/voice/jobs", {"text": "Now in my own voice.", "voice": key})
j = wait_job(u2, r["job"]["token"]) if r.get("ok") else None
check("speak in my cloned voice", j and j["status"] == "done", j or r)
for i in range(2):
    u2.req("/api/voice/clones", {"name": f"Extra {i}", "audio": wav_b64(5, 200 + i * 30), "consent": "permission", "agree": True})
r = u2.req("/api/voice/clones", {"name": "Fourth", "audio": wav_b64(5), "consent": "mine", "agree": True})
check("up to 3 voices", r["_status"] == 400 and "up to 3" in r.get("error", ""), r)
vid = key[2:]
check("someone else can't delete it", u1.req(f"/api/voice/clones/{vid}/delete", {})["_status"] == 404)
check("delete my voice", u2.req(f"/api/voice/clones/{vid}/delete", {}).get("ok"))
check("deleted voice can't be used", u2.req("/api/voice/jobs", {"text": "Hello", "voice": key})["_status"] == 404)

print("voice · Void cast")
r = u1.req("/api/admin/voice/characters", {"handle": "nisha", "name": "Nisha", "audio": wav_b64(8)})
check("only admins add cast voices", r["_status"] == 403, r)
adm, _ = user("admin@void.test", "Void Admin")
r = adm.req("/api/admin/voice/characters", {"handle": "@Nisha", "name": "Nisha", "role": "AI CEO, Void AI Studios",
                                            "line": "Hi, I'm Nisha, the AI CEO of Void AI Studios.", "audio": wav_b64(9)})
check("admin adds Nisha's voice", r.get("ok") and r["voice"]["key"] == "c:nisha" and r["voice"]["role"].startswith("AI CEO"), r)
check("cast voice is public info", anon.req("/api/voice/character/nisha").get("voice", {}).get("name") == "Nisha")
p = wait_preview(anon, "c:nisha")
check("anyone can hear Nisha's sample", p.get("status") == "done" and p.get("line", "").startswith("Hi, I'm Nisha"), p)
check("members can't put words in Nisha's mouth", u1.req("/api/voice/jobs", {"text": "Say this", "voice": "c:nisha"})["_status"] == 403)
r = adm.req("/api/voice/jobs", {"text": "Welcome to Void.", "voice": "c:nisha"})
j = wait_job(adm, r["job"]["token"]) if r.get("ok") else None
check("admin can use cast voices", j and j["status"] == "done", j or r)
r = adm.req("/api/admin/voice/characters", {"handle": "nisha", "name": "Nisha", "role": "AI CEO",
                                            "line": "New line for the sample."})
check("edit line without a new clip", r.get("ok") and r["voice"]["line"] == "New line for the sample.", r)
p = wait_preview(anon, "c:nisha")
check("sample is remade for the new line", p.get("status") == "done" and p["line"] == "New line for the sample.", p)
check("info lists the cast", [v["handle"] for v in anon.req("/api/voice/info")["characters"]] == ["nisha"])
check("admin has no daily limit", adm.req("/api/voice/info")["quota"]["daily"] is None)

if len(sys.argv) > 3:
    print("voice · engine offline")
    os.kill(int(sys.argv[3]), signal.SIGTERM)
    time.sleep(0.8)
    r = u2.req("/api/voice/jobs", {"text": "Is anyone there?", "voice": "b:eve"})
    j = wait_job(u2, r["job"]["token"]) if r.get("ok") else None
    check("offline engine gives a clear message", j and j["status"] == "failed" and "offline" in (j["error"] or ""), j or r)
    check("failed voiceovers don't use the daily limit", u2.req("/api/voice/mine")["quota"]["used"] ==
          len("Now in my own voice."), u2.req("/api/voice/mine").get("quota"))

print()
print(f"{T.passed} passed, {T.failed} failed")
sys.exit(1 if T.failed else 0)
