# AIwood · Void AI Studios

The code behind [AIwood](https://voidai.studio/aiwood/), Void AI Studios' home for AI films and AI actors, and the tools on [voidai.studio](https://voidai.studio) (tools directory, accounts, Void Voice, Watermark Studio, Video Editor page).

**We want your suggestions.** Open an [issue](../../issues/new/choose) with an idea or a bug, or send a pull request. See [CONTRIBUTING.md](CONTRIBUTING.md).

## What's here

| Folder | What it is |
|---|---|
| `site/` | Static pages, CSS and JS. `site/aiwood/` is AIwood (films, actors, series, casting, creators, studio, admin review). |
| `voidtools-server/` | The Python API behind sign-in, submissions, AIwood and admin review (`app.py`), the Void Voice engine (`voice_engine.py`), the `void-admin` command-line tool, tests and systemd units. |
| `install.sh`, `patch_*.py` | Install and update scripts used on the server. |

## Run it on your computer

```bash
cd voidtools-server
# 1. the API (data goes to voidtools-server/data; with no SMTP set, emails go to an outbox folder)
VT_SITE_URL=http://localhost:8899 VT_INSECURE_COOKIES=1 VT_ADMIN_EMAILS=you@example.com python3 app.py
# 2. in a second terminal: the site, with /api forwarded to the API
python3 devserver.py ../site 8899 8810
```
Then open http://localhost:8899. Settings are environment variables; see `voidtools.env.example` for all of them.
Tests: `python3 -m pytest` (or run each `test_*.py`).

## Security

Never commit real passwords, tokens or `.env` files. Found a security problem? Please don't open a public issue: email **support@voidai.studio**.

## License

MIT, see [LICENSE](LICENSE). The AI actor photos and Void character names (Nisha, Farah and others) are Void AI Studios' own and aren't covered by the code license.

Also from Void: [Void Video Editor](https://github.com/voidaistudios/void-video-editor).
