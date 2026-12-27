#!/data/data/com.termux/files/usr/bin/bash
# Avvia MiniCPM5-2B come server OpenAI-compatibile (junior coder)
# Uso: ./start-minicpm.sh [--no-think]
#   --no-think  disattiva il thinking (risposte dirette, più veloci)
MODEL="$HOME/llama.cpp/models/gpu-termux/coding/MiniCPM5-2B-Q8_0.gguf"
PORT=8086
LOG="$HOME/kai-ecosystem/logs/minicpm.log"
THINK_KWARGS=""

if [[ "$1" == "--no-think" ]]; then
  THINK_KWARGS='"chat_template_kwargs": {"enable_thinking": false},'
  echo "Modalità: No-Think (risposte dirette)"
else
  THINK_KWARGS='"chat_template_kwargs": {"enable_thinking": true},'
  echo "Modalità: Think (ragionamento attivo)"
fi

pkill -f "llama-server.*$PORT" 2>/dev/null
sleep 1

cd "$HOME/llama.cpp" && LD_LIBRARY_PATH=/vendor/lib64 ./build/bin/llama-server \
  -m "$MODEL" \
  -ngl 99 --load-mode none \
  -c 4096 -t 4 \
  -ctk f16 -ctv f16 -fa off \
  --temp 0.9 --top-p 0.95 --min-p 0.0 --repeat-penalty 1.1 \
  --jinja \
  --port "$PORT" --host 127.0.0.1 > "$LOG" 2>&1 &

echo "MiniCPM5 in avvio (porta $PORT). Log: $LOG"
for i in $(seq 1 90); do
  if curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$PORT/health" | grep -q "200"; then
    echo "Pronto dopo $((i*2))s"
    exit 0
  fi
  sleep 2
done
echo "Timeout: il modello non è pronto"
exit 1
