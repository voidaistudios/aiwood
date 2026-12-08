#!/usr/bin/env python3
"""Void AI Studios · Google Analytics + socials (22 Nov 2026).

For every .html page in the live site (home, privacy, refund, tools, AIwood, everything):
  - adds the Google Analytics tag (GTM-TCSGJTJH) and the Void AI Studios organisation data with all
    the social profiles, right after <head>
  - fixes the YouTube link to youtube.com/@voidai.studios
  - adds Discord next to the X link in the footer
Also updates the privacy page, which used to say the site has no analytics.
Safe to run twice: pages that already have the tag are left alone.
    python3 patch_analytics.py /var/www/voidai.studio
"""
import os
import re
import sys

TAG_ID = "GTM-TCSGJTJH"
YT_OLD = "youtube.com/@voidaistudios"
YT_NEW = "youtube.com/@voidai.studios"
DISCORD = "https://discord.gg/EvSQDyuDD"

HEAD_BLOCK = f'''
<!-- Google tag (Google Analytics) -->
<script async src="https://www.googletagmanager.com/gtm.js?id={TAG_ID}"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
</script>
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"Void AI Studios","url":"https://voidai.studio/","email":"hello@voidai.studio","sameAs":["https://x.com/voidaistudios","https://www.instagram.com/voidaistudios","https://www.youtube.com/@voidai.studios","{DISCORD}"]}}</script>'''

X_LINK = re.compile(r'<a href="https://x\.com/voidaistudios"([^>]*)>X</a>(?!\s*<a href="https://discord)')

PRIV_OLD = "We use no analytics, no advertising trackers and no third-party cookies."
PRIV_NEW = ("We use Google Analytics to count visits and see which pages people read. It sets its own cookies and sends "
            "Google details such as the pages you visit, your device and browser, and your approximate location. We don’t "
            "use it for advertising, and we have no other trackers. You can block it with Google’s opt-out add-on at "
            '<a href="https://tools.google.com/dlpage/gaoptout" rel="noopener">tools.google.com/dlpage/gaoptout</a>.')
PRIV_FONTS_OLD = "The fonts and code are served from this site, not from third parties."
PRIV_FONTS_NEW = "The fonts and our own code are served from this site; only the Google Analytics code comes from Google."


def patch_text(s, is_html):
    changes = []
    if YT_OLD in s:
        s = s.replace(YT_OLD, YT_NEW)
        changes.append("YouTube link")
    if DISCORD not in s:
        s2 = X_LINK.sub(lambda m: m.group(0) + f'<a href="{DISCORD}"{m.group(1)}>Discord</a>', s)
        if s2 != s:
            s = s2
            changes.append("Discord link")
    if is_html and TAG_ID not in s:
        m = re.search(r"<head[^>]*>", s, re.I)
        if m:
            s = s[:m.end()] + HEAD_BLOCK + s[m.end():]
            changes.append("Analytics tag + socials data")
    if is_html and PRIV_OLD in s:
        s = s.replace(PRIV_OLD, PRIV_NEW, 1).replace(PRIV_FONTS_OLD, PRIV_FONTS_NEW, 1)
        s = re.sub(r'<p class="upd">Last updated [^<]*</p>', '<p class="upd">Last updated 22 November 2026</p>', s, count=1)
        changes.append("privacy wording for Google Analytics")
    return s, changes


def run(root):
    done, warn = [], []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            if not (fn.endswith(".html") or fn == "aiwood.js"):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, encoding="utf-8") as f:
                s = f.read()
            new, changes = patch_text(s, fn.endswith(".html"))
            rel = os.path.relpath(p, root)
            if changes:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(new)
                done.append(f"{rel}: " + ", ".join(changes))
            if fn.endswith(".html") and TAG_ID not in new and re.search(r"<head", new, re.I) is None:
                warn.append(f"{rel}: no <head>, so no Analytics tag")
    priv = os.path.join(root, "privacy.html")
    if os.path.isfile(priv):
        with open(priv, encoding="utf-8") as f:
            ps = f.read()
        if "Google Analytics" not in ps:
            warn.append("privacy.html: the 'no analytics' sentence wasn't found. Add a line saying the site uses Google Analytics.")
    return done, warn


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "/var/www/voidai.studio"
    done, warn = run(root)
    print("\nANALYTICS + SOCIALS:")
    for d in done:
        print("  +", d)
    if not done:
        print("  = already in place")
    for w in warn:
        print("  ! CHECK BY HAND:", w)
