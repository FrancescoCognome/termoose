#!/data/data/com.termux/files/usr/bin/bash
# Lead cloud (Groq) per pianificazione e supervisione, worker locale (router) per l'esecuzione
XDG_CONFIG_HOME="$HOME/goose-xdg" \
GOOSE_PROVIDER=kai_router GOOSE_MODEL=kai-router \
GOOSE_LEAD_PROVIDER=groq GOOSE_LEAD_MODEL=openai/gpt-oss-120b GOOSE_LEAD_TURNS=2 \
GOOSE_ENABLE_ROUTER=false GOOSE_MODE=auto GOOSE_CONTEXT_STRATEGY=summarize KAI_ROUTER_KEY=local exec goose "$@"
