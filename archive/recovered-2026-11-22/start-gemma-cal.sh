#!/data/data/com.termux/files/usr/bin/bash
MODEL="$HOME/llama.cpp/models/agenda/gemma-cal-e4b-Q4_K_M.gguf"
PORT=8090
LOG="$HOME/kai-ecosystem/logs/gemma-cal.log"
pkill -f "llama-server.*$PORT" 2>/dev/null
sleep 1
cd "$HOME/llama.cpp" && LD_LIBRARY_PATH= ./build/bin/llama-server \
  -m "$MODEL" -ngl 99 -c 4096 -t 4 --jinja \
  --port "$PORT" --host 127.0.0.1 > "$LOG" 2>&1 &
echo "gemma-cal in avvio (porta $PORT)"
for i in $(seq 1 120); do
  if curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$PORT/health" | grep -q "200"; then
    echo "Pronto dopo $((i*2))s"; exit 0
  fi
  sleep 2
done
echo "Timeout"; exit 1
