#!/data/data/com.termux/files/usr/bin/bash
# Riavvia il router (con il cloud acceso se KAI_CLOUD=1, predefinito)
pkill -f "scripts/router.py" 2>/dev/null; sleep 1
KAI_CLOUD="${KAI_CLOUD:-1}" nohup python3 "$HOME/kai-ecosystem/scripts/router.py" > "$HOME/kai-ecosystem/logs/router.log" 2>&1 &
sleep 2
head -1 "$HOME/kai-ecosystem/logs/router.log"
curl -s localhost:8080/status; echo
