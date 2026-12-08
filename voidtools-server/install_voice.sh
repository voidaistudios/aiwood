#!/usr/bin/env bash
# Void Voice engine (Kyutai Pocket TTS) · install or update on the Contabo server. Run as root. Safe to run again.
# Called by install.sh; on its own:  bash voidtools-server/install_voice.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
VENV=/opt/voidvoice/venv
PIP="$VENV/bin/pip"

echo "== voice: system packages (ffmpeg, python venv)"
need=""
command -v ffmpeg >/dev/null || need="$need ffmpeg"
python3 -c "import ensurepip" 2>/dev/null || need="$need python3-venv"
if [ -n "$need" ]; then
  apt-get update -qq >/dev/null 2>&1
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $need >/dev/null 2>&1 && echo "   installed:$need" || echo "   !! couldn't install:$need"
else
  echo "   already there"
fi

echo "== voice: swap file (safety net for memory)"
if swapon --show 2>/dev/null | grep -q .; then
  echo "   swap already on"
else
  if [ ! -f /swapfile ]; then fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none; fi
  chmod 600 /swapfile && mkswap /swapfile >/dev/null 2>&1 && swapon /swapfile && echo "   2 GB swap file on"
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== voice: folders and engine"
id voidtools >/dev/null 2>&1 || useradd --system --home /var/lib/voidtools --shell /usr/sbin/nologin voidtools
install -d -m 755 /opt/voidvoice
install -m 644 "$HERE/voice_engine.py" /opt/voidvoice/voice_engine.py
install -d -o voidtools -g voidtools -m 750 /var/lib/voidvoice /var/lib/voidvoice/hf
install -d -o voidtools -g voidtools -m 750 /var/lib/voidtools/voice
for d in out refs previews tmp; do install -d -o voidtools -g voidtools -m 750 "/var/lib/voidtools/voice/$d"; done
[ -f /etc/voidvoice.env ] || install -m 600 "$HERE/voidvoice.env.example" /etc/voidvoice.env

echo "== voice: Python packages (first time: about 300 MB, a few minutes)"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$PIP" install -q --upgrade pip >/dev/null 2>&1
if ! "$VENV/bin/python" -c "import torch" 2>/dev/null; then
  "$PIP" install -q torch --index-url https://download.pytorch.org/whl/cpu || { echo "   !! torch install failed"; exit 1; }
fi
"$PIP" install -q --upgrade pocket-tts --extra-index-url https://download.pytorch.org/whl/cpu || { echo "   !! pocket-tts install failed"; exit 1; }
"$VENV/bin/python" -c "import pocket_tts, torch; print('   pocket-tts ready, torch', torch.__version__)"

echo "== voice: service"
install -m 644 "$HERE/voidvoice.service" /etc/systemd/system/voidvoice.service
systemctl daemon-reload
systemctl enable voidvoice >/dev/null 2>&1
systemctl restart voidvoice
ok=""
for i in $(seq 1 30); do curl -fsS http://127.0.0.1:8820/health >/dev/null 2>&1 && { ok=1; break; }; sleep 1; done
[ -n "$ok" ] || { echo "   !! the voice engine didn't start. See: journalctl -u voidvoice -n 50"; exit 1; }

echo "== voice: test voice (first time downloads the model, up to a few minutes)"
T=/var/lib/voidtools/voice/tmp/install-test.wav
rm -f "$T"
R=$(curl -sS -m 900 -X POST http://127.0.0.1:8820/speak -H 'Content-Type: application/json' \
      -d "{\"text\":\"Void Voice Studio is ready.\",\"voice\":\"alba\",\"out\":\"$T\"}")
echo "   $R"
if [ -s "$T" ]; then
  echo "   test voice made: $(du -h "$T" | cut -f1)"
  rm -f "$T"
else
  echo "   !! the test voice failed. See: journalctl -u voidvoice -n 80"
fi
H=$(curl -fsS http://127.0.0.1:8820/health 2>/dev/null)
if echo "$H" | grep -q '"cloning": true'; then
  echo "   voice cloning: ON"
else
  echo "   voice cloning: OFF (Void voices work; to switch cloning on, see /etc/voidvoice.env for the Hugging Face token, then: systemctl restart voidvoice)"
fi
