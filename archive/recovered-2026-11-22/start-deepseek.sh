#!/data/data/com.termux/files/usr/bin/bash
MODEL="$HOME/llama.cpp/models/gpu-termux/supervisor/DeepSeek-R1-Distill-Llama-8B.Q4_K_M.gguf"
PORT=8082
LOG="$HOME/kai-ecosystem/logs/deepseek.log"
TEMPLATE="$HOME/kai-ecosystem/templates/llama31-template.jinja"

pkill -f "llama-server.*$PORT" 2>/dev/null
sleep 1

cd "$HOME/llama.cpp" && LD_LIBRARY_PATH= ./build/bin/llama-server \
  -m "$MODEL" \
  -ngl 0 -c 4096 -t 4 \
  -ctk q8_0 -ctv q8_0 -fa on \
  --temp 0.6 --top-p 0.9 --top-k 40 \
  --repeat-penalty 1.1 \
  --reasoning-format deepseek \
  --chat-template-file "$TEMPLATE" \
  --port "$PORT" --host 127.0.0.1 > "$LOG" 2>&1 &

echo "DeepSeek in avvio (porta $PORT). Log: $LOG"
for i in $(seq 1 120); do
  if curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$PORT/health" | grep -q "200"; then
    echo "Pronto dopo $((i*2))s"
    exit 0
  fi
  sleep 2
done
echo "Timeout: il modello non è pronto"
exit 1
