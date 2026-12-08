#!/usr/bin/env python3
"""Void AI Studios · tools directory + AIwood site install (19 Nov 2026, updated 22 Nov 2026).

Copies the new pages into the live site and makes small, checked insertions in the live home and privacy
pages. It never replaces index.html, privacy.html, config.js or anything from the fix pack. Safe to run twice.
    python3 patch_site.py /var/www/voidai.studio
"""
import os
import re
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "/var/www/voidai.studio"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
done, same, warn = [], [], []


def rd(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def wr(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


if not os.path.isfile(os.path.join(ROOT, "index.html")):
    sys.exit(f"No index.html in {ROOT}")

# 1. new and updated files (never the live home, privacy, sitemap or config)
SKIP = {"index.html", "privacy.html", "sitemap.xml", "robots.txt"}
for dirpath, _, files in os.walk(SRC):
    for fn in files:
        rel = os.path.relpath(os.path.join(dirpath, fn), SRC)
        if rel in SKIP:
            continue
        dst = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        existed = os.path.exists(dst)
        shutil.copyfile(os.path.join(dirpath, fn), dst)
        if not existed:
            done.append(f"added {rel}")
done.append("copied the tools directory, Video Editor and AIwood pages")

# 2. the old early-access page at /tools/ now points to the real directory
old_tools = os.path.join(ROOT, "tools", "index.html")
if os.path.isfile(old_tools) and "tools.html" not in rd(old_tools)[:600]:
    wr(old_tools, '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Void AI tools directory</title>'
                  '<link rel="canonical" href="https://voidai.studio/tools.html">'
                  '<meta http-equiv="refresh" content="0; url=/tools.html"><meta name="robots" content="noindex"></head>'
                  '<body><p><a href="/tools.html">The Void AI tools directory is here.</a></p></body></html>\n')
    done.append("/tools/ now forwards to /tools.html (the early-access page is replaced by the real directory)")

# 3. home page: nav link + three cards in the Tools section
ip = os.path.join(ROOT, "index.html")
s = rd(ip)
changed = False
if 'href="/aiwood/"' not in s:
    if '<a href="/tools/">Index</a>' in s:
        s = s.replace('<a href="/tools/">Index</a>', '<a href="/aiwood/">AIwood</a>', 1)
    elif '<a href="#tools">Tools</a>' in s:
        s = s.replace('<a href="#tools">Tools</a>', '<a href="#tools">Tools</a><a href="/aiwood/">AIwood</a>', 1)
    else:
        warn.append('index.html: menu "Tools" link not found, so no AIwood link was added to the menu')
    if 'href="/aiwood/"' in s:
        changed = True
        done.append("index.html: AIwood added to the top menu")
else:
    same.append("index.html: AIwood already in the menu")
if '<a class="btn ghost" href="/tools/">Void Index: AI &amp; design tools</a>' in s:
    s = s.replace('<a class="btn ghost" href="/tools/">Void Index: AI &amp; design tools</a>', "", 1)
    changed = True
CARDS = '''
<div class="tool-card reveal">
<div class="tool-head">
<b>AIwood</b>
<span class="ai-tag">New · AI cinema database</span>
</div>
<p style="color:var(--mute);margin:0 0 6px;max-width:62ch">The database of AI films and AI actors. Browse by style, from realistic to neon cyberpunk, meet FARAH and the Void cast, and register your own AI actor under a @username.</p>
<div class="ctas">
<a class="btn solid" href="/aiwood/">Open AIwood</a>
<a class="btn" href="/aiwood/casting.html">Register an AI actor</a>
</div>
<p class="note">Every AI actor is reviewed before it goes live.</p>
</div>
<div class="tool-card reveal">
<div class="tool-head">
<b>Tools directory</b>
<span class="ai-tag">Community · Free listing</span>
</div>
<p style="color:var(--mute);margin:0 0 6px;max-width:62ch">AI tools for creators, each one checked by us before it goes live. Built something useful? Sign up and submit it. Listing is free.</p>
<div class="ctas">
<a class="btn solid" href="tools.html">Browse the directory</a>
<a class="btn" href="submit.html">Submit your tool</a>
</div>
</div>
<div class="tool-card reveal">
<div class="tool-head">
<b><img src="assets/img/void-video-editor-logo.svg" alt="" width="28" height="28" style="width:28px;height:28px;border-radius:7px;vertical-align:middle;margin-right:8px">Void Video Editor</b>
<span class="ai-tag">Free skill · New</span>
</div>
<p style="color:var(--mute);margin:0 0 6px;max-width:62ch">Our free AI editing skill for Claude Code. It cuts silences and retakes, reframes to 9:16 around your face, adds Hinglish word-pop captions, and turns one long video into Reels with thumbnails, all on your own computer.</p>
<div class="ctas">
<a class="btn solid" href="video-editor.html">See how it works</a>
<a class="btn" href="downloads/void-video-editor.zip" download>Download free</a>
</div>
<p class="note">MIT licence. Made by Void AI Studios.</p>
</div>'''
if 'href="/aiwood/casting.html"' in s:
    same.append("index.html: Tools section cards already there")
else:
    m = re.search(r'<p class="note">A Deremar Services product\.</p>\s*</div>', s)
    if m:
        s = s[:m.end()] + CARDS + s[m.end():]
        changed = True
        done.append("index.html: AIwood, Tools directory and Video Editor cards added to the Tools section")
    else:
        warn.append("index.html: VoidConvert card not found; paste the cards from site-cards.html.txt by hand")
        wr(os.path.join(ROOT, "site-cards.html.txt"), CARDS)
if changed:
    wr(ip, s)

# 3b. home page (22 Nov 2026): AIwood first. First link in the menu, an "Explore AIwood" banner as the first
#     thing on the page, and the AIwood card first in the Tools section. Each step is checked and safe to re-run.
s = rd(ip)
changed = False
HOME_CSS = """<style id="aiwood-home">
.aiwood-strip{display:flex;align-items:center;gap:18px;flex-wrap:wrap;max-width:1180px;margin:18px auto 0;padding:14px 18px;
  border:1px solid #3a3121;background:linear-gradient(90deg,#17130b,#0b0d10 70%);border-radius:2px;color:#E9E4D8;text-decoration:none}
.aiwood-strip:hover{border-color:#D4A84B}
.aiwood-strip-logo{font-family:"Bebas Neue",Impact,"Arial Narrow",sans-serif;font-size:24px;letter-spacing:.08em;line-height:1;
  background:#D4A84B;color:#07080B;padding:5px 9px 2px;border-radius:2px}
.aiwood-strip-text{flex:1 1 260px;font-size:15px;line-height:1.4;color:#cfc9bb}
.aiwood-strip-text b{color:#E9E4D8;font-weight:600}
.aiwood-strip-btn{display:inline-flex;align-items:center;min-height:44px;padding:10px 18px;background:#D4A84B;color:#07080B;
  font-weight:600;font-size:14px;border-radius:2px;white-space:nowrap}
.aiwood-strip:hover .aiwood-strip-btn{background:#E2BA62}
a.nav-aiwood{color:#D4A84B !important;font-weight:600}
@media (max-width:640px){.aiwood-strip{margin:12px 12px 0}.aiwood-strip-btn{width:100%;justify-content:center}}
</style>
"""
STRIP = ('\n<a class="aiwood-strip" href="/aiwood/" aria-label="Explore AIwood, the database of AI films and AI actors">'
         '<span class="aiwood-strip-logo" aria-hidden="true">AIWOOD</span>'
         '<span class="aiwood-strip-text"><b>New: AIwood.</b> The database of AI films and AI actors. '
         'Meet FARAH, MIRA and the Void cast, and see their films.</span>'
         '<span class="aiwood-strip-btn">Explore AIwood →</span></a>\n')
if 'id="aiwood-home"' not in s and "</head>" in s:
    s = s.replace("</head>", HOME_CSS + "</head>", 1)
    changed = True
# menu: AIwood moves to the front
nav_ai = re.search(r'<a\b[^>]*href="/aiwood/"[^>]*>\s*AIwood\s*</a>', s)
nav_films = re.search(r'<a\b[^>]*href="#films"[^>]*>\s*Films\s*</a>', s)
if nav_ai and 'nav-aiwood' in nav_ai.group(0):
    same.append("index.html: AIwood is already first in the menu")
elif nav_ai and nav_films and nav_films.start() < nav_ai.start() and nav_ai.start() - nav_films.start() < 1500:
    link = '<a class="nav-aiwood" href="/aiwood/">AIwood</a>'
    s = s[:nav_ai.start()] + s[nav_ai.end():]
    s = s[:nav_films.start()] + link + s[nav_films.start():]
    changed = True
    done.append("index.html: AIwood is now the first link in the menu, in gold")
else:
    warn.append("index.html: couldn't find the menu's Films and AIwood links, so AIwood wasn't moved to the front")
# the thin "Explore AIwood" banner from the first 22 Nov zip is replaced by the new top section below
s2 = re.sub(r'\n?<a class="aiwood-strip"[^>]*>.*?</a>\n?', "\n", s, count=1, flags=re.S)
if s2 != s:
    s, changed = s2, True
    done.append("index.html: old Explore AIwood banner removed (the new top section replaces it)")
# Tools section: AIwood card first
card = re.search(r'<div class="tool-card reveal">\s*<div class="tool-head">\s*<b>AIwood</b>.*?'
                 r'Every AI actor is reviewed before it goes live\.</p>\s*</div>', s, re.S)
tools_at = s.find('id="tools"')
first_card = s.find('<div class="tool-card', tools_at) if tools_at >= 0 else -1
if card and first_card >= 0 and first_card < card.start():
    block = card.group(0)
    s = s[:card.start()] + s[card.end():]
    s = s[:first_card] + block + "\n" + s[first_card:]
    changed = True
    done.append("index.html: AIwood card moved to the front of the Tools section")
elif card:
    same.append("index.html: AIwood card is already first in Tools")
if changed:
    wr(ip, s)

# 3c. home page (22 Nov 2026): the featured-film block (Samudra Manthan) is replaced by a "Start here" section for
#     AIwood, VoidConvert and the tools directory, with new artwork and a button that opens a popup.
s = rd(ip)
START_CSS = """<style id="void-start-css">
.vs{padding:56px 0 40px;border-bottom:1px solid #1B1E24}
.vs-in{display:flex;flex-wrap:wrap;gap:40px;align-items:center}
.vs-text{flex:1 1 380px;display:flex;flex-direction:column;gap:16px}
.vs-text h2{font-size:clamp(40px,4.6vw,66px);line-height:.95;margin:0}
.vs-text .lead{margin:0;max-width:52ch}
.vs-text .ctas{display:flex;gap:12px;flex-wrap:wrap}
.vs-hero{flex:1.25 1 480px;padding:0;border:1px solid #262932;border-radius:4px;overflow:hidden;background:#0F1115;cursor:pointer;position:relative;display:block}
.vs-hero img{display:block;width:100%;height:auto;transition:transform .5s ease}
.vs-hero:hover img{transform:scale(1.02)}
.vs-hero span{position:absolute;right:14px;bottom:14px;background:#D4A84B;color:#07080B;font:600 14px/1 Inter,system-ui,sans-serif;padding:12px 16px;border-radius:2px}
.vs-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:32px}
.vs-card{display:flex;flex-direction:column;border:1px solid #262932;background:#0F1115;border-radius:4px;overflow:hidden;color:#E9E4D8 !important;text-decoration:none;transition:border-color .2s,transform .2s}
.vs-card:hover{border-color:#D4A84B;transform:translateY(-2px)}
.vs-card img{display:block;width:100%;height:auto;aspect-ratio:8/5;object-fit:cover}
.vs-card div{padding:16px 18px 18px;display:flex;flex-direction:column;gap:6px}
.vs-card b{font-size:18px}
.vs-card span{color:#A7A294;font-size:15px;line-height:1.45}
.vs-card i{font-style:normal;color:#D4A84B;font-weight:600;font-size:14px;margin-top:4px}
.vs-pop{border:1px solid #3A3F4A;background:#0B0D10;color:#E9E4D8;border-radius:6px;padding:0;width:min(720px,94vw);max-height:92vh}
.vs-pop::backdrop{background:rgba(4,5,7,.82)}
.vs-pop-in{padding:28px;display:flex;flex-direction:column;gap:16px}
.vs-pop-top{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}
.vs-pop h2{font-size:clamp(36px,5vw,52px);line-height:1;margin:6px 0 0}
.vs-x{background:transparent;border:1px solid #3A3F4A;color:#E9E4D8;width:44px;height:44px;border-radius:50%;font-size:24px;line-height:1;cursor:pointer;flex:none}
.vs-x:hover{border-color:#D4A84B;color:#D4A84B}
.vs-opt{display:flex;gap:16px;align-items:center;border:1px solid #262932;background:#0F1115;border-radius:4px;padding:12px;color:#E9E4D8 !important;text-decoration:none}
.vs-opt:hover{border-color:#D4A84B}
.vs-opt img{width:128px;height:auto;aspect-ratio:8/5;object-fit:cover;border-radius:2px;flex:none}
.vs-opt div{flex:1;display:flex;flex-direction:column;gap:4px;min-width:0}
.vs-opt b{font-size:17px}.vs-opt span{color:#A7A294;font-size:14px;line-height:1.4}
.vs-opt em{font-style:normal;background:#D4A84B;color:#07080B;font-weight:600;font-size:13px;padding:9px 12px;border-radius:2px;white-space:nowrap}
@media (max-width:820px){.vs-cards{grid-template-columns:1fr}.vs{padding-top:32px}}
@media (max-width:560px){.vs-opt{flex-wrap:wrap}.vs-opt img{width:100%}.vs-opt em{width:100%;text-align:center}.vs-pop-in{padding:20px}}
@media (prefers-reduced-motion:reduce){.vs-hero img,.vs-card{transition:none}.vs-hero:hover img{transform:none}.vs-card:hover{transform:none}}
</style>
"""
OPTS = [("/aiwood/", "", "void-start-aiwood.webp", "AIwood", "Explore AIwood",
         "The database of AI films and AI actors. Meet FARAH, MIRA and the Void cast, and see their films."),
        ("https://convert.voidai.studio", ' target="_blank" rel="noopener"', "void-start-convert.webp", "VoidConvert",
         "Open VoidConvert", "Free file converter. PDF to MP3 audiobooks, PDF to Word, text from scans and more. No sign-up."),
        ("/submit.html", "", "void-start-tools.webp", "Tools directory", "Submit your tool",
         "Built an AI tool? List it free in our directory. We check every tool before it goes live.")]
cards = "".join(f'<a class="vs-card" href="{h}"{x}><img src="assets/img/{img}" width="800" height="500" alt="" loading="lazy">'
                f'<div><b>{t}</b><span>{d}</span><i>{c} →</i></div></a>' for h, x, img, t, c, d in OPTS)
opts = "".join(f'<a class="vs-opt" href="{h}"{x}><img src="assets/img/{img}" width="800" height="500" alt="" loading="lazy">'
               f'<div><b>{t}</b><span>{d}</span></div><em>{c}</em></a>' for h, x, img, t, c, d in OPTS)
START = f"""<section id="start" class="vs" aria-labelledby="vs-h">
<div class="wrap">
<div class="vs-in">
<div class="vs-text">
<span class="lbl">Void AI Studios · Free to use</span>
<h2 id="vs-h">Explore AIwood. Convert files. List your tool.</h2>
<p class="lead">Meet the AI actors in our films, turn PDFs into audiobooks or Word files, and list the AI tool you built. All free.</p>
<div class="ctas"><button type="button" class="btn solid" data-vs-open>Start here</button><a class="btn" href="/aiwood/">Explore AIwood</a></div>
</div>
<button type="button" class="vs-hero" data-vs-open aria-label="Start here: AIwood, VoidConvert and the tools directory"><img src="assets/img/void-start-hero.webp" width="1600" height="1000" alt="AIwood's AI actress FARAH, VoidConvert turning a PDF into MP3, Word and text, and the Void tools directory"><span>Start here →</span></button>
</div>
<div class="vs-cards">{cards}</div>
</div>
<dialog class="vs-pop" id="vs-pop" aria-labelledby="vs-pop-h">
<div class="vs-pop-in">
<div class="vs-pop-top"><div><span class="lbl">Start here</span><h2 id="vs-pop-h">What do you want to do?</h2></div><button type="button" class="vs-x" data-vs-close aria-label="Close">×</button></div>
{opts}
</div>
</dialog>
<script>
(function(){{var d=document.getElementById('vs-pop');if(!d)return;
function open(){{if(d.showModal){{if(!d.open)d.showModal()}}else d.setAttribute('open','')}}
function close(){{if(d.close)d.close();else d.removeAttribute('open')}}
[].forEach.call(document.querySelectorAll('[data-vs-open]'),function(b){{b.addEventListener('click',open)}});
d.querySelector('[data-vs-close]').addEventListener('click',close);
d.addEventListener('click',function(e){{if(e.target===d)close()}});}})();
</script>
</section>"""
changed = False
if 'id="void-start-css"' not in s and "</head>" in s:
    s = s.replace("</head>", START_CSS + "</head>", 1)
    changed = True
if 'id="start"' in s:
    same.append("index.html: Start here section already there")
else:
    m = re.search(r'<section id="featured"[^>]*>.*?</section>', s, re.S)
    if m:
        s = s[:m.start()] + START + s[m.end():]
        changed = True
        done.append("index.html: Samudra Manthan block replaced by the Start here section (AIwood, VoidConvert, tools) with popup")
    else:
        mm = re.search(r"<main\b[^>]*>", s)
        if mm:
            s = s[:mm.end()] + "\n" + START + s[mm.end():]
            changed = True
            done.append("index.html: Start here section added at the top (featured block not found)")
        else:
            warn.append("index.html: couldn't place the Start here section")
if changed:
    wr(ip, s)

# 3d. site guide (23 Nov 2026): Miwa (welcome guide) and Nisha (CEO) open from a chat icon, bottom right
s = rd(ip)
if "void-guide.js?v=20261129" in s:
    same.append("index.html: Miwa & Nisha guide already there")
elif re.search(r"void-guide\.js\?v=\w+", s):
    s = re.sub(r"void-guide\.js\?v=\w+", "void-guide.js?v=20261129", s)
    wr(ip, s)
    done.append("index.html: Miwa & Nisha guide updated")
elif "</body>" in s:
    s = s.replace("</body>", '<script src="/assets/js/void-guide.js?v=20261129" defer></script>\n</body>', 1)
    wr(ip, s)
    done.append("index.html: Miwa & Nisha chat guide added (opens from the icon, bottom right)")
else:
    warn.append("index.html: no </body> found, so the Miwa & Nisha guide wasn't added to the home page")

# 3e. home page (23 Nov 2026): Games section, coming soon, with a Notify me sign-up; "Games" in the menu.
#     The points are in GAMES_POINTS: add or change lines there and run the installer again.
GAMES_POINTS = []   # e.g. ["Play as FARAH in a neon city", "Weekly puzzles from the Void films"]
s = rd(ip)
pts = "".join(f"<li>{p}</li>" for p in GAMES_POINTS)
GAMES = f"""<section id="games" class="vg-games" aria-labelledby="games-h">
<div class="wrap">
<span class="lbl">Games · Coming soon</span>
<h2 id="games-h">Play inside the Void.</h2>
<p class="lead">Games set in the Void universe, starring the AIwood cast. We're building them now.</p>
{'<ul class="vg-games-pts">' + pts + '</ul>' if pts else ''}
<form class="vg-games-form" data-topic="soon:games" novalidate><label class="sr-only" for="games-e">Email</label>
<input id="games-e" type="email" placeholder="you@email.com" autocomplete="email" required><button class="btn solid" type="submit">Notify me</button>
<p class="vg-games-note" role="status"></p></form>
</div>
<script>(function(){{var f=document.querySelector('.vg-games-form');if(!f)return;var i=f.querySelector('input'),n=f.querySelector('.vg-games-note'),b=f.querySelector('button');
f.addEventListener('submit',function(e){{e.preventDefault();var v=i.value.trim();if(!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]{{2,}}$/.test(v)){{n.textContent='Enter a valid email address.';i.focus();return}}
b.disabled=true;fetch('/api/aiwood/notify',{{method:'POST',credentials:'same-origin',headers:{{'Content-Type':'application/json','X-Void':'1'}},body:JSON.stringify({{email:v,topic:f.getAttribute('data-topic')}})}})
.then(function(r){{return r.json()}}).then(function(j){{b.disabled=false;n.textContent=j.ok?'You’re on the list. We’ll email you the day the first game opens.':(j.error||'That didn’t work. Try again.');if(j.ok)i.value=''}},
function(){{b.disabled=false;n.textContent='Could not reach the server. Try again.'}})}})}})();</script>
</section>
"""
GAMES_CSS = """<style id="void-games-css">
.vg-games{padding:72px 0;border-top:1px solid #1B1E24;background:radial-gradient(700px 400px at 80% 20%,rgba(61,255,154,.07),transparent 60%)}
.vg-games h2{font-size:clamp(40px,5vw,72px);line-height:.95;margin:10px 0 12px}
.vg-games .lead{max-width:56ch;margin:0 0 18px}
.vg-games-pts{margin:0 0 20px;padding-left:20px;color:#E9E4D8;line-height:1.7}
.vg-games-form{display:flex;flex-wrap:wrap;gap:10px;max-width:520px}
.vg-games-form input{flex:1 1 240px;min-height:46px;background:#0F1115;border:1px solid #262932;color:#E9E4D8;border-radius:2px;padding:0 14px;font:15px Inter,system-ui,sans-serif}
.vg-games-form input:focus{outline:none;border-color:#D4A84B}
.vg-games-note{flex-basis:100%;margin:0;font-size:14px;color:#A7A294;min-height:1.2em}
</style>
"""
changed = False
if 'id="void-games-css"' not in s and "</head>" in s:
    s = s.replace("</head>", GAMES_CSS + "</head>", 1); changed = True
m = re.search(r'<section id="games".*?</section>\n?', s, re.S)
if m:
    if m.group(0) != GAMES:
        s = s[:m.start()] + GAMES + s[m.end():]; changed = True
        done.append("index.html: Games section updated")
    else:
        same.append("index.html: Games section already there")
else:
    at = s.find('<section id="faq"')
    if at < 0:
        at = s.find("</main>")
    if at >= 0:
        s = s[:at] + GAMES + s[at:]; changed = True
        done.append("index.html: Games · Coming soon section added (with Notify me)")
    else:
        warn.append("index.html: couldn't place the Games section")
if 'href="#games"' not in s:
    nm = re.search(r'<a class="nav-aiwood" href="/aiwood/">AIwood</a>', s)
    if nm:
        s = s[:nm.end()] + '<a href="#games">Games</a>' + s[nm.end():]; changed = True
        done.append("index.html: Games added to the menu")
if changed:
    wr(ip, s)

# 3f. home page (28 Nov 2026): Void Video Editor logo on its card in the Tools section
ip = os.path.join(ROOT, "index.html")
if os.path.isfile(ip):
    s = rd(ip)
    if "void-video-editor-logo.svg" in s:
        same.append("index.html: Video Editor logo already on its card")
    elif "<b>Void Video Editor</b>" in s:
        s = s.replace("<b>Void Video Editor</b>", '<b><img src="assets/img/void-video-editor-logo.svg" alt="" width="28" height="28" style="width:28px;height:28px;border-radius:7px;vertical-align:middle;margin-right:8px">' + 'Void Video Editor</b>', 1)
        wr(ip, s)
        done.append("index.html: Video Editor logo added to its card")
    else:
        warn.append("index.html: Video Editor card not found, so its logo wasn't added")

WM_CARD = """<div class="tool-card reveal">
<div class="tool-head">
<b>Void Watermark Studio</b>
<span class="ai-tag">Free tool · New</span>
</div>
<p style="color:var(--mute);margin:0 0 6px;max-width:62ch">Design your own watermark with text, logo and shape layers, then stamp it on all your AI images and videos at once. Works in the browser on Windows, Mac, iPhone and Android, and your files never leave your device.</p>
<div class="ctas">
<a class="btn solid" href="watermark.html">Make my watermark</a>
</div>
</div>"""

# 3g. home page (28 Nov 2026): Void Watermark Studio card, right after the Video Editor card
ip = os.path.join(ROOT, "index.html")
if os.path.isfile(ip):
    s = rd(ip)
    if 'href="watermark.html"' in s:
        if "Design your own watermark with text, logo and shape layers, then stamp it on all your AI art at once. Works in the browser on Windows, Mac, iPhone and Android, and your images never leave your device." in s:
            s = s.replace("Design your own watermark with text, logo and shape layers, then stamp it on all your AI art at once. Works in the browser on Windows, Mac, iPhone and Android, and your images never leave your device.", "Design your own watermark with text, logo and shape layers, then stamp it on all your AI images and videos at once. Works in the browser on Windows, Mac, iPhone and Android, and your files never leave your device.")
            wr(ip, s)
            done.append("index.html: Watermark Studio card now mentions videos")
        else:
            same.append("index.html: Watermark Studio card already there")
    else:
        i = s.find("Void Video Editor</b>")
        j = s.find('<p class="note">MIT licence. Made by Void AI Studios.</p>', i) if i >= 0 else -1
        k = s.find("</div>", j) if j >= 0 else -1
        if k >= 0:
            k += len("</div>")
            s = s[:k] + "\n" + WM_CARD + s[k:]
            wr(ip, s)
            done.append("index.html: Watermark Studio card added to the Tools section")
        else:
            warn.append("index.html: Video Editor card not found; Watermark Studio card not added (link: /watermark.html)")

VOICE_CARD = """<div class="tool-card reveal">
<div class="tool-head">
<b>Void Voice Studio</b>
<span class="ai-tag">Free tool · New</span>
</div>
<p style="color:var(--mute);margin:0 0 6px;max-width:62ch">Type a script, pick a voice and download an MP3 voiceover for your Reels, ads and films. Clone your own voice from a 10-second recording. Free, 5,000 characters a day.</p>
<div class="ctas">
<a class="btn solid" href="voice.html">Make a voiceover</a>
<a class="btn" href="voice.html#clone">Clone my voice</a>
</div>
</div>"""

# 3h. home page (29 Nov 2026): Void Voice Studio card, right after the Watermark Studio card (or the Video Editor card)
ip = os.path.join(ROOT, "index.html")
if os.path.isfile(ip):
    s = rd(ip)
    if 'href="voice.html"' in s:
        same.append("index.html: Voice Studio card already there")
    else:
        k = -1
        i = s.find('href="watermark.html">Make my watermark</a>')
        if i >= 0:
            k = s.find("</div>\n</div>", i)
            k = k + len("</div>\n</div>") if k >= 0 else -1
        if k < 0:
            i = s.find("Void Video Editor</b>")
            j = s.find('<p class="note">MIT licence. Made by Void AI Studios.</p>', i) if i >= 0 else -1
            k = s.find("</div>", j) if j >= 0 else -1
            k = k + len("</div>") if k >= 0 else -1
        if k >= 0:
            s = s[:k] + "\n" + VOICE_CARD + s[k:]
            wr(ip, s)
            done.append("index.html: Voice Studio card added to the Tools section")
        else:
            warn.append("index.html: Tools cards not found; Voice Studio card not added (link: /voice.html)")

# 4. privacy page: accounts and AIwood
pp = os.path.join(ROOT, "privacy.html")
if os.path.isfile(pp):
    s = rd(pp)
    if "Accounts for the tools directory and AIwood" in s:
        same.append("privacy.html: accounts section already there")
    else:
        OLD = re.compile(r"<p>Nothing on purpose\. This site has no analytics.*?</p>", re.S)
        NEW = ('<p>Browsing this site needs no account. We use no analytics, no advertising trackers and no third-party cookies. '
               'The brief form on the home page sends nothing from the site: it only opens your own email app with your message '
               'filled in, and nothing reaches us until you press send there. The fonts and code are served from this site, not '
               'from third parties. Our server keeps standard technical logs (such as IP address and pages requested) to run and '
               'protect the service.</p>\n'
               '<h2>Accounts for the tools directory and AIwood</h2>\n'
               '<p>If you create an account to submit a tool, register an AI actor or submit a film, we store your name, email '
               'address, a scrambled (hashed) version of your password that we can’t read, and what you submit. If you sign in '
               'with Google, Google tells us your name, email address and a Google account ID. We never see your Google password.</p>\n'
               '<p>On AIwood that means the @username, screen name, bio, look-sheet images, the declarations you make, and film '
               'titles, links and details. Selected AI actors and approved films are shown publicly, with their images. Your own '
               'name and email are never shown. You can delete your applications and films at any time from My casting.</p>\n'
               '<p>We set one cookie when you sign in. It keeps you signed in for up to 30 days, and it is deleted when you sign out. '
               'A second, short-lived cookie protects the Google sign-in step.</p>\n'
               '<p>We use your email only for your account: the confirmation link, password resets, and messages about your '
               'submissions (approved or not). No newsletter, and we don’t sell or share your details.</p>\n'
               '<p>The data is stored on our own rented server (Contabo). To delete your account, email us from the address on the account.</p>')
        if OLD.search(s):
            s = OLD.sub(lambda m: NEW, s, count=1)
            s = re.sub(r'<p class="upd">Last updated [^<]*</p>', '<p class="upd">Last updated 19 November 2026</p>', s, count=1)
            s = s.replace("You can ask us to see or delete anything else we hold about you.",
                          "Accounts and AIwood submissions are kept until you delete them or ask us to. You can ask us to see or "
                          "delete anything else we hold about you.", 1)
            wr(pp, s)
            done.append("privacy.html: accounts and AIwood section added")
        else:
            warn.append("privacy.html: the 'Nothing on purpose' paragraph wasn't found, so the accounts section wasn't added. "
                        "The text is in privacy-accounts.txt; paste it under 'What this website collects'.")
            wr(os.path.join(ROOT, "privacy-accounts.txt"), NEW)

# 4b. privacy page: feed photos and AI actors handed to someone (22 Nov 2026)
if os.path.isfile(pp):
    s = rd(pp)
    if "feed photos" in s:
        same.append("privacy.html: feed photos already covered")
    else:
        m = re.search(r"<p>On AIwood that means the @username.*?</p>", s, re.S)
        if m:
            s = s[:m.end()] + ("\n<p>If you manage an AI actor, the description and feed photos you post are shown publicly on its "
                               "profile. If Void AI Studios gives you an AI actor, we create an account for your email address so "
                               "you can manage it, and email you a sign-in link. You can delete your photos at any time from the "
                               "studio page.</p>") + s[m.end():]
            wr(pp, s)
            done.append("privacy.html: feed photos and handed-over AI actors added")
        else:
            warn.append("privacy.html: AIwood paragraph not found, so the feed-photos sentence wasn't added")

# 4c. privacy page: the site guide (23 Nov 2026)
if os.path.isfile(pp):
    s = rd(pp)
    if "leave a brief with Nisha" in s:
        same.append("privacy.html: site guide already covered")
    else:
        m = re.search(r"<p>On AIwood that means the @username.*?</p>", s, re.S)
        if m:
            s = s[:m.end()] + ("\n<p>The chat guide (Miwa and Nisha) only opens when you click its icon, and it stores nothing "
                               "about you while you browse. It remembers your language choice in your own browser. If you leave a "
                               "brief with Nisha, we keep the name, email, company and message you type so our team can reply, and "
                               "use them only for that.</p>") + s[m.end():]
            wr(pp, s)
            done.append("privacy.html: chat guide and Nisha's briefs added")
        else:
            warn.append("privacy.html: AIwood paragraph not found, so the chat guide sentence wasn't added")

# 4d. privacy page: Void Voice Studio and Watermark Studio (29 Nov 2026)
if os.path.isfile(pp):
    s = rd(pp)
    if "Void Voice Studio" in s:
        same.append("privacy.html: Voice Studio already covered")
    else:
        m = re.search(r"<p>The chat guide \(Miwa and Nisha\).*?</p>", s, re.S) or re.search(r"<p>On AIwood that means the @username.*?</p>", s, re.S)
        if m:
            s = s[:m.end()] + ("\n<p>Void Voice Studio makes voiceovers on our own server; your scripts and recordings are not sent "
                               "to any other company. Voiceovers are deleted 24 hours after you make them. If you clone a voice, we keep "
                               "the cleaned recording, its name and your consent answer in your account until you delete it, and only you "
                               "can use it. Void Watermark Studio runs entirely in your browser, so your images and videos never reach "
                               "our server.</p>") + s[m.end():]
            wr(pp, s)
            done.append("privacy.html: Voice Studio and Watermark Studio added")
        else:
            warn.append("privacy.html: no place found for the Voice Studio paragraph")

# 5. sitemap
sp = os.path.join(ROOT, "sitemap.xml")
if os.path.isfile(sp):
    x = rd(sp)
    add = [u for u in ["tools.html", "video-editor.html", "watermark.html", "voice.html", "aiwood/", "aiwood/films.html", "aiwood/actors.html", "aiwood/creators.html", "aiwood/hire.html"]
           if f"https://voidai.studio/{u}<" not in x]
    if add and "</urlset>" in x:
        x = x.replace("</urlset>", "".join(f"  <url><loc>https://voidai.studio/{u}</loc><lastmod>2026-11-19</lastmod></url>\n"
                                           for u in add) + "</urlset>")
        wr(sp, x)
        done.append("sitemap.xml: added " + ", ".join(add))

print("\nDONE:")
for d in done:
    print("  +", d)
if same:
    print("ALREADY IN PLACE:")
    for d in same:
        print("  =", d)
if warn:
    print("CHECK BY HAND:")
    for w in warn:
        print("  !", w)
