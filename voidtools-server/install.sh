#!/usr/bin/env bash
# Install or update the Void AI tools directory API on the Contabo server (Ubuntu 24.04). Run as root:
#   cd /root && unzip -o voidtools-server.zip -d voidtools-server && bash voidtools-server/install.sh
# Safe to run again for updates: settings (/etc/voidtools.env) and the database are kept.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CADDY=/etc/caddy/Caddyfile

echo "== user and folders"
id voidtools >/dev/null 2>&1 || useradd --system --home /var/lib/voidtools --shell /usr/sbin/nologin voidtools
install -d -o voidtools -g voidtools -m 750 /var/lib/voidtools
install -d -m 755 /opt/voidtools
install -m 644 "$HERE/app.py" /opt/voidtools/app.py
install -m 644 "$HERE/void_admin.py" /opt/voidtools/void_admin.py
install -m 755 "$HERE/void-admin" /usr/local/bin/void-admin   # terminal admin: run `void-admin`
install -d -m 755 /opt/voidtools/seed
install -m 644 "$HERE"/seed/* /opt/voidtools/seed/   # AIwood starter images (FARAH, film posters)

echo "== Pillow (logo resizing)"
python3 -c "import PIL" 2>/dev/null || apt-get install -y python3-pil >/dev/null || echo "   Pillow not installed: logos stay as uploaded (PNG/JPG only)"

echo "== settings"
if [ ! -f /etc/voidtools.env ]; then
  install -m 600 "$HERE/voidtools.env.example" /etc/voidtools.env
  echo "   created /etc/voidtools.env  -> add the Gmail app password (and Google keys) there, then:"
  echo "   systemctl restart voidtools"
else
  echo "   keeping existing /etc/voidtools.env"
fi

echo "== service"
install -m 644 "$HERE/voidtools.service" /etc/systemd/system/voidtools.service
systemctl daemon-reload
systemctl enable --now voidtools >/dev/null
systemctl restart voidtools
sleep 1
curl -fsS http://127.0.0.1:8810/api/health && echo "   API is up"

echo "== Nisha's profile picture (28 Nov 2026, once)"
FLAG=/var/lib/voidtools/.nisha-pic-20261128
if [ -f "$FLAG" ]; then
  echo "   already set earlier; keeping whatever picture @nisha has now"
else
  install -d -o voidtools -g voidtools -m 750 /var/lib/voidtools/media
  install -o voidtools -g voidtools -m 640 "$HERE/seed/nisha-headshot.jpg" /var/lib/voidtools/media/seed-nisha-headshot.jpg
  if python3 - <<'PY'
import sqlite3, sys, time
c = sqlite3.connect("/var/lib/voidtools/tools.db"); t = int(time.time()); n = 0
for table, col, key in (("creators", "logo", "handle"), ("actors", "headshot", "username")):
    try:
        n += c.execute(f"UPDATE {table} SET {col}='seed-nisha-headshot.jpg', updated_at=? WHERE {key}='nisha'", (t,)).rowcount
    except sqlite3.OperationalError:
        pass
c.commit()
sys.exit(0 if n else 1)
PY
  then touch "$FLAG"; echo "   @nisha's AIwood picture updated (also used in the site guide chat)"
  else echo "   !! no @nisha profile on AIwood yet. Create it, then run this installer again"; fi
fi

echo "== Caddy: send voidai.studio/api/* to the API"
if grep -q "127.0.0.1:8810" "$CADDY"; then
  echo "   already configured"
else
  cp -a "$CADDY" "$CADDY.bak.$(date +%s)"
  # add the line right after the voidai.studio site address (the block that serves /var/www/voidai.studio)
  if grep -qE '^\s*(https://)?voidai\.studio(:443)?\s*(,[^{]*)?\{' "$CADDY"; then
    sed -i -E '0,/^\s*(https:\/\/)?voidai\.studio(:443)?\s*(,[^{]*)?\{/s//&\n\treverse_proxy \/api\/* 127.0.0.1:8810/' "$CADDY"
    if caddy validate --config "$CADDY" --adapter caddyfile >/dev/null 2>&1; then
      systemctl reload caddy && echo "   added and reloaded"
    else
      echo "   !! Caddy didn't accept the change; restoring the backup"
      cp -a "$(ls -t $CADDY.bak.* | head -1)" "$CADDY"
      echo "   Add this line inside the voidai.studio { ... } block by hand, then: systemctl reload caddy"
      echo "       reverse_proxy /api/* 127.0.0.1:8810"
    fi
  else
    echo "   !! couldn't find the 'voidai.studio {' block. Add this line inside it by hand, then reload Caddy:"
    echo "       reverse_proxy /api/* 127.0.0.1:8810"
  fi
fi

echo "== daily database backup (keeps 14 days in /var/backups/voidtools)"
cat > /etc/cron.daily/voidtools-backup <<'EOF'
#!/bin/sh
set -e
mkdir -p /var/backups/voidtools
python3 -c "import sqlite3,sys; s=sqlite3.connect('/var/lib/voidtools/tools.db'); d=sqlite3.connect(sys.argv[1]); s.backup(d); d.close()" "/var/backups/voidtools/tools-$(date +%F).db"
tar -czf "/var/backups/voidtools/logos-$(date +%F).tgz" -C /var/lib/voidtools logos 2>/dev/null || true
tar -czf "/var/backups/voidtools/media-$(date +%F).tgz" -C /var/lib/voidtools media 2>/dev/null || true
find /var/backups/voidtools -type f -mtime +14 -delete
EOF
chmod 755 /etc/cron.daily/voidtools-backup

echo
echo "Done. Check: curl -s https://voidai.studio/api/health  and  curl -s https://voidai.studio/api/aiwood/home | head -c 200"
echo "Logs:  journalctl -u voidtools -f"
