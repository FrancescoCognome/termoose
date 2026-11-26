#!/data/data/com.termux/files/usr/bin/bash
# Avvia l'ecosistema (se serve) e dà i compiti a GPT-OSS tramite Goose
command -v termux-wake-lock >/dev/null && termux-wake-lock
if ! curl -s -o /dev/null localhost:8080/status; then
  "$HOME/kai-ecosystem/scripts/router-start.sh" >/dev/null
fi
if [ $# -eq 0 ]; then
  exec "$HOME/kai-ecosystem/scripts/goose-auto.sh" session
else
  exec "$HOME/kai-ecosystem/scripts/goose-auto.sh" run -t "$*"
fi
