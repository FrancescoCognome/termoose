#!/usr/bin/env python3
import json, os, re, subprocess, time, datetime, threading
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOME = os.path.expanduser("~")
SC = f"{HOME}/kai-ecosystem/scripts"
LOGS = f"{HOME}/kai-ecosystem/logs"
D1_PORT = 8083
D1_CMD = (f"cd {HOME}/llama.cpp && LD_LIBRARY_PATH= ./build/bin/llama-server "
          f"-m models/d1-omni/d1-omni-600M-Q8_0.gguf --mmproj models/d1-omni/mmproj-d1-omni-600M-Q8_0.gguf "
          f"-ngl 0 -t 4 -b 4096 -ub 4096 --port {D1_PORT} --host 127.0.0.1")
THRESHOLD = 0.35
DEFAULT = "chat"
AGENT = "coding"
AGENT_STICKY = 300
UTILITY = ("Here are the first few user messages",)
state = {"last_agent": 0.0}
ROUTES = {
    "agenda": {"port": 8090, "start": f"{SC}/start-gemma-cal.sh", "stop": ["llama-server.*8090"], "wrap": "agenda", "max_tokens": 1500},
    "coding": {"port": 8086, "start": f"{SC}/start-minicpm.sh", "stop": ["llama-server.*8086"]},
    "chat":   {"port": 8087, "start": f"{SC}/start-lfm25.sh", "stop": ["llama-server.*8097", "lfm25-proxy"]},
}
CRITERIA = {
 "agenda": "Creare, spostare o consultare eventi, appuntamenti e impegni in calendario",
 "coding": "Scrivere, correggere o eseguire codice, script, comandi di terminale",
 "matematica": "Calcoli, equazioni, percentuali, conversioni numeriche",
 "traduzione": "Tradurre testi o frasi da una lingua a un'altra",
 "memoria": "Cercare o ricordare note, documenti o conversazioni passate dell'utente",
 "previsioni": "Prevedere l'andamento futuro di dati numerici o serie storiche",
 "chat": "Conversazione generale o domande di cultura generale"}
DIET = {
    "coding": {
        "keep_tools": ["developer__shell", "developer__text_editor"],
        "system": ("Sei un agente esecutore che lavora su un telefono Android in Termux (Linux, shell bash). "
                   "Hai a disposizione gli strumenti shell e text_editor. Esegui il compito con il minor numero di passi: "
                   "non ripetere comandi già eseguiti e non inventare risultati. Quando hai finito, rispondi in italiano "
                   "riferendo fedelmente ciò che hanno restituito i comandi."),
    },
}
CLOUD_DIET = {
    "keep_tools": ["subagent__execute_task"],
    "system": ("Sei l'interlocutore principale dell'utente in un sistema agentico che gira su un telefono Android (Termux). "
               "Non esegui direttamente comandi: per qualsiasi operazione su file, shell o sistema delega a un subagente "
               "con lo strumento subagent__execute_task, dando istruzioni precise e complete (percorsi, comandi attesi, "
               "formato del risultato). Poi verifica che l'esito sia plausibile e riferisci all'utente in italiano, "
               "in modo breve e fedele."),
}
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.environ.get("KAI_CLOUD_MODEL", "openai/gpt-oss-120b")
TPM_BUDGET = 7000

def load_groq_key():
    k = os.environ.get("GROQ_API_KEY")
    if k:
        return k
    path = os.environ.get("KAI_SECRETS", f"{HOME}/goose-xdg/goose/secrets.yaml")
    try:
        for line in open(path, encoding="utf-8"):
            m = re.match(r"\s*GROQ_API_KEY\s*:\s*['\"]?([^'\"\s]+)", line)
            if m:
                return m.group(1)
    except Exception:
        pass
    return None

GROQ_KEY = load_groq_key()
CLOUD_REQ = os.environ.get("KAI_CLOUD") == "1"
CLOUD_ON = CLOUD_REQ and bool(GROQ_KEY)

d1_lock = threading.Lock()
backend_lock = threading.Lock()
usage_lock = threading.Lock()
usage = []

def up(port):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2)
        return True
    except Exception:
        return False

def ensure_d1():
    with d1_lock:
        if up(D1_PORT): return
        os.makedirs(LOGS, exist_ok=True)
        subprocess.Popen(D1_CMD, shell=True, stdout=open(f"{LOGS}/d1-router.log", "w"), stderr=subprocess.STDOUT)
        for _ in range(60):
            if up(D1_PORT): return
            time.sleep(2)
        raise RuntimeError("d1 non parte")

def classify(text):
    ensure_d1()
    p = {"state": 'L\'utente scrive: "' + text[:600] + '"',
         "questions": {"intent": {"type": "choice", "instructions": "Qual è l'intento principale della richiesta?", "criteria": CRITERIA}}}
    r = urllib.request.Request(f"http://127.0.0.1:{D1_PORT}/v1/systemone", data=json.dumps(p).encode(), headers={"Content-Type": "application/json"})
    a = json.load(urllib.request.urlopen(r, timeout=120))["answers"]["intent"]
    choice = a["choice"]; prob = a["probabilities"][choice]
    route = choice if prob >= THRESHOLD else DEFAULT
    if route not in ROUTES: route = DEFAULT
    return route, choice, prob

def stop_all_except(keep):
    for name, cfg in ROUTES.items():
        if name == keep: continue
        for pat in cfg["stop"]:
            subprocess.run(["pkill", "-9", "-f", pat], capture_output=True)

def ensure_backend(route):
    cfg = ROUTES[route]
    if up(cfg["port"]): return True
    if not os.path.exists(cfg["start"]): return False
    stop_all_except(route)
    time.sleep(1)
    print(time.strftime("%H:%M:%S"), "avvio backend", route, flush=True)
    try:
        with open(f"{LOGS}/router-start.log", "a") as lf:
            subprocess.run(["bash", cfg["start"]], timeout=400, stdout=lf, stderr=subprocess.STDOUT)
    except Exception as e:
        print("avvio fallito", route, e, flush=True)
    for _ in range(30):
        if up(cfg["port"]): return True
        time.sleep(1)
    return False

def last_user_text(msgs):
    for m in reversed(msgs):
        if m.get("role") == "user":
            c = m.get("content", "")
            if isinstance(c, list):
                c = " ".join(x.get("text", "") for x in c if isinstance(x, dict))
            return c
    return ""

def wrap_agenda(body, text, cfg):
    now = datetime.datetime.now()
    prompt = ("Current datetime: " + now.strftime("%A, %Y-%m-%dT%H:%M:00") + "\nExisting calendar: (none provided)\n\n"
              "Conversation:\n" + text + "\n\nReturn the ActionPlan JSON now.")
    body["messages"] = [{"role": "user", "content": prompt}]
    for k in ("tools", "tool_choice"): body.pop(k, None)
    body["response_format"] = {"type": "json_object"}
    body["temperature"] = 0
    body["max_tokens"] = max(body.get("max_tokens") or 0, cfg["max_tokens"])

def apply_diet(route, body):
    d = DIET.get(route)
    if not d or not body.get("tools"):
        return
    kept = [t for t in body["tools"] if (t.get("function") or {}).get("name") in d["keep_tools"]]
    if kept:
        body["tools"] = kept
    if d.get("system"):
        rest = [m for m in body.get("messages", []) if m.get("role") != "system"]
        body["messages"] = [{"role": "system", "content": d["system"]}] + rest
    print(time.strftime("%H:%M:%S"), "dieta applicata:", len(body["tools"]), "strumenti,", len(json.dumps(body)), "car", flush=True)

def summarize_sse(acc, line):
    if not line.startswith(b"data: ") or b"[DONE]" in line:
        return
    try:
        j = json.loads(line[6:])
        ch = j["choices"][0]
        dl = ch.get("delta") or {}
    except Exception:
        return
    acc["c"] += dl.get("content") or ""
    acc["r"] += len(dl.get("reasoning_content") or "") + len(dl.get("reasoning") or "")
    for tc in dl.get("tool_calls") or []:
        fn = tc.get("function") or {}
        acc["t"] += (fn.get("name") or "") + (fn.get("arguments") or "")
    if ch.get("finish_reason"):
        acc["f"] = ch["finish_reason"]

def log_done(route, acc):
    print(time.strftime("%H:%M:%S"), "<-", route, acc["f"], "| ragionamento:", acc["r"], "car | strumenti:",
          acc["t"][:150], "| testo:", acc["c"][-120:].replace("\n", " "), flush=True)

def est_tokens(body):
    return int(len(json.dumps(body)) / 3.3) + 300

def throttle(tokens):
    while True:
        with usage_lock:
            now = time.time()
            usage[:] = [(t, n) for t, n in usage if now - t < 60]
            used = sum(n for t, n in usage)
            if used + tokens <= TPM_BUDGET or not usage:
                usage.append((now, tokens))
                return
            wait = 60 - (now - usage[0][0]) + 0.5
        print(time.strftime("%H:%M:%S"), "throttle: attendo", round(wait, 1), "s", flush=True)
        time.sleep(max(wait, 1))

def cloud_request(body):
    data = json.dumps(body).encode()
    for _ in range(4):
        throttle(est_tokens(body))
        req = urllib.request.Request(GROQ_URL, data=data, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + GROQ_KEY, "User-Agent": "kai-router/1.0"})
        try:
            return urllib.request.urlopen(req, timeout=300)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")
            if e.code == 429:
                m = re.search(r"try again in ([0-9.]+)s", msg)
                wait = float(m.group(1)) + 1 if m else 15
                print(time.strftime("%H:%M:%S"), "429 Groq, riprovo tra", round(wait, 1), "s", flush=True)
                time.sleep(wait)
                continue
            raise RuntimeError("Groq " + str(e.code) + ": " + msg[:300])
    raise RuntimeError("Groq: troppi 429")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def relay(self, resp, stream, xr, route):
        ctype = resp.headers.get("Content-Type", "application/json")
        acc = {"c": "", "t": "", "r": 0, "f": None}
        if stream:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("X-Route", xr)
            self.end_headers()
            while True:
                line = resp.readline()
                if not line:
                    break
                self.wfile.write(line)
                self.wfile.flush()
                summarize_sse(acc, line)
            log_done(route, acc)
        else:
            data = resp.read()
            try:
                d = json.loads(data)
                for ch in d.get("choices", []):
                    m = ch.get("message") or {}
                    c = m.get("content")
                    if isinstance(c, str) and "</think>" in c:
                        m["content"] = c.split("</think>", 1)[1].strip()
                ch0 = (d.get("choices") or [{}])[0]
                m0 = ch0.get("message") or {}
                acc = {"c": m0.get("content") or "", "t": json.dumps(m0.get("tool_calls") or [], ensure_ascii=False),
                       "r": len(m0.get("reasoning_content") or ""), "f": ch0.get("finish_reason")}
                log_done(route, acc)
                data = json.dumps(d, ensure_ascii=False).encode()
            except Exception:
                pass
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Route", xr)
            self.end_headers()
            self.wfile.write(data)
    def cloud(self, body):
        state["last_agent"] = time.time()
        body["model"] = GROQ_MODEL
        keep = CLOUD_DIET["keep_tools"]
        body["tools"] = [t for t in body.get("tools", []) if (t.get("function") or {}).get("name") in keep]
        rest = [m for m in body.get("messages", []) if m.get("role") != "system"]
        body["messages"] = [{"role": "system", "content": CLOUD_DIET["system"]}] + rest
        if not body.get("max_tokens") and not body.get("max_completion_tokens"):
            body["max_tokens"] = 1500
        print(time.strftime("%H:%M:%S"), "-> cloud", GROQ_MODEL, "| strumenti:", len(body["tools"]), "| token stimati:", est_tokens(body), flush=True)
        try:
            resp = cloud_request(body)
        except Exception as e:
            print(time.strftime("%H:%M:%S"), "errore cloud:", str(e)[:200], flush=True)
            return self._json(502, {"error": {"message": str(e)}})
        self.relay(resp, bool(body.get("stream")), "cloud:main", "cloud")
    def do_GET(self):
        if self.path.startswith("/v1/models"):
            self._json(200, {"object": "list", "data": [{"id": "kai-router", "object": "model"}]})
        elif self.path.startswith("/status"):
            self._json(200, {"d1": up(D1_PORT), "cloud": CLOUD_ON, "backends": {n: up(c["port"]) for n, c in ROUTES.items()}})
        else:
            self._json(200, {"status": "ok"})
    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/route":
                route, choice, prob = classify(body.get("text", ""))
                port = ROUTES[route]["port"]
                return self._json(200, {"route": route, "d1": choice, "prob": round(prob, 2), "port": port, "backend_up": up(port)})
            if not self.path.endswith("/chat/completions"):
                return self._json(404, {"error": "not found"})
            msgs = body.get("messages", [])
            text = last_user_text(msgs)
            tools = body.get("tools") or []
            names = [(t.get("function") or {}).get("name", "") for t in tools]
            agentic = bool(tools) or (bool(msgs) and msgs[-1].get("role") == "tool")
            is_main = "subagent__execute_task" in names
            if agentic:
                sysm = next((m.get("content") for m in msgs if m.get("role") == "system"), "")
                if isinstance(sysm, list):
                    sysm = " ".join(x.get("text", "") for x in sysm if isinstance(x, dict))
                print(time.strftime("%H:%M:%S"), "FP: principale =", is_main, "| strumenti:", len(tools), "| sistema:",
                      len(str(sysm)), "car |", str(sysm)[:70].replace("\n", " "), flush=True)
            if agentic and is_main and CLOUD_ON:
                return self.cloud(body)
            utility = (not agentic) and any(text.lstrip().startswith(u) for u in UTILITY)
            if agentic:
                route, choice, prob = AGENT, "agent", 1.0
                state["last_agent"] = time.time()
            elif utility or time.time() - state["last_agent"] < AGENT_STICKY:
                route, choice, prob = AGENT, "sticky", 1.0
            else:
                route, choice, prob = classify(text)
            print(time.strftime("%H:%M:%S"), "->", route, choice, round(prob, 2), "| strumenti:", len(tools),
                  "| car:", len(json.dumps(body)), "| stream:", bool(body.get("stream")), "|", text[:50].replace("\n", " "), flush=True)
            with backend_lock:
                note = ""
                ok = ensure_backend(route)
                if not ok and route != DEFAULT and not agentic:
                    route, note = DEFAULT, "-fallback"
                    ok = ensure_backend(route)
                if not ok:
                    return self._json(503, {"error": {"message": f"Nessun backend disponibile (d1: {choice} {prob:.2f})"}})
                cfg = ROUTES[route]
                if cfg.get("wrap") == "agenda":
                    wrap_agenda(body, text, cfg)
                apply_diet(route, body)
                if not body.get("max_tokens") and not body.get("max_completion_tokens"):
                    body["max_tokens"] = 200 if utility else 2048
                if choice == "sticky":
                    body["chat_template_kwargs"] = {"enable_thinking": False}
                req = urllib.request.Request(f"http://127.0.0.1:{cfg['port']}/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
                try:
                    resp = urllib.request.urlopen(req, timeout=3600)
                except urllib.error.HTTPError as e:
                    return self._json(e.code, {"error": {"message": e.read().decode(errors="replace")[:500]}})
                self.relay(resp, bool(body.get("stream")), f"{route}{note}:{choice}:{prob:.2f}", route)
        except Exception as e:
            try:
                self._json(500, {"error": {"message": str(e)}})
            except Exception:
                pass

if __name__ == "__main__":
    print("router avviato | cloud richiesto:", CLOUD_REQ, "| chiave Groq trovata:", bool(GROQ_KEY), "| cloud attivo:", CLOUD_ON, flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8080), H).serve_forever()
