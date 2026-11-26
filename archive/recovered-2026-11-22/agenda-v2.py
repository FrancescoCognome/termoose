#!/usr/bin/env python3
import argparse, datetime, glob, json, os, re, subprocess, sys, time, uuid

HOME = os.path.expanduser("~")
CFG_PATH = f"{HOME}/kai-ecosystem/agenda.json"
BACKUP_DIR = f"{HOME}/kai-ecosystem/backups/mindwtr"
DEFAULTS = {"backend": "adb", "busy_calendars": [1, 37, 38], "write_calendar": 1,
            "work_start": "08:00", "work_end": "21:00", "min_slot_min": 30,
            "tasks_path": "nextcloud:data.json", "timezone": "Europe/Rome", "device_id": "termux-agent"}
GG = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
KEYS = ["title", "begin", "end", "allDay", "calendar_id", "eventLocation"]
PRIO = {"urgent": 0, "high": 1, "medium": 2, "low": 3}
STATUSES = ("inbox", "next", "waiting", "someday", "reference", "done", "archived")
PRIOS = ("low", "medium", "high", "urgent")

def cfg():
    c = dict(DEFAULTS)
    if os.path.exists(CFG_PATH):
        try:
            c.update(json.load(open(CFG_PATH)))
        except Exception:
            pass
    else:
        os.makedirs(os.path.dirname(CFG_PATH), exist_ok=True)
        json.dump(DEFAULTS, open(CFG_PATH, "w"), indent=2)
    return c

# ---------- Android (calendario) ----------
def android(cmd, c):
    env = None
    if c["backend"] == "rish":
        argv = ["rish", "-c", cmd]
        env = dict(os.environ, RISH_APPLICATION_ID="com.termux")
    else:
        argv = ["adb", "shell", cmd]
        try:
            subprocess.run(["adb", "wait-for-device"], capture_output=True, timeout=25)
        except subprocess.TimeoutExpired:
            pass
    last = ""
    for _ in range(4):
        r = subprocess.run(argv, capture_output=True, text=True, timeout=40, env=env)
        txt = (r.stdout or "") + (r.stderr or "")
        if any(k in txt for k in ("offline", "no devices", "device not found", "unauthorized")):
            last = txt.strip()[:200]
            time.sleep(3)
            continue
        if "Exception" in txt or ("Error" in txt and "Row:" not in (r.stdout or "")):
            raise RuntimeError(txt.strip()[:300])
        return r.stdout
    raise RuntimeError("dispositivo non raggiungibile: " + last)

def parse_rows(text):
    rows = []
    for line in text.splitlines():
        if not line.startswith("Row:"):
            continue
        body = re.sub(r"^Row: \d+ ", "", line)
        parts = re.split(r"(?:^|, )(" + "|".join(KEYS) + r")=", body)
        d = {}
        for i in range(1, len(parts) - 1, 2):
            d[parts[i]] = parts[i + 1]
        rows.append(d)
    return rows

def events(c, t0, t1):
    uri = f"content://com.android.calendar/instances/when/{int(t0 * 1000)}/{int(t1 * 1000)}"
    out = android(f"content query --uri {uri} --projection title:begin:end:allDay:calendar_id:eventLocation", c)
    ev = []
    for d in parse_rows(out):
        try:
            if int(d.get("calendar_id", -1)) not in c["busy_calendars"]:
                continue
            ev.append({"title": d.get("title", ""), "begin": int(d["begin"]) / 1000, "end": int(d["end"]) / 1000,
                       "allDay": d.get("allDay") == "1", "loc": d.get("eventLocation", "")})
        except (KeyError, ValueError):
            continue
    ev.sort(key=lambda e: e["begin"])
    return ev

def today0():
    return datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

def fmt_day(d):
    return f"{d.strftime('%Y-%m-%d')} ({GG[d.weekday()]})"

def hm(s):
    h, m = s.split(":")
    return int(h), int(m)

def cmd_cal(c, days):
    d0 = today0()
    ev = events(c, d0.timestamp(), (d0 + datetime.timedelta(days=days)).timestamp())
    if not ev:
        print("Nessun evento nei prossimi", days, "giorni.")
    for e in ev:
        if e["allDay"]:
            d = datetime.datetime.fromtimestamp(e["begin"], datetime.timezone.utc)
            print(f"{fmt_day(d)} tutto il giorno: {e['title']}")
        else:
            b = datetime.datetime.fromtimestamp(e["begin"]); f = datetime.datetime.fromtimestamp(e["end"])
            loc = f" @ {e['loc']}" if e["loc"] and e["loc"] != "NULL" else ""
            print(f"{fmt_day(b)} {b.strftime('%H:%M')}-{f.strftime('%H:%M')}: {e['title']}{loc}")

def cmd_free(c, days):
    d0 = today0()
    ev = [e for e in events(c, d0.timestamp(), (d0 + datetime.timedelta(days=days)).timestamp()) if not e["allDay"]]
    now = datetime.datetime.now()
    print(f"({len(ev)} eventi considerati)")
    for k in range(days):
        d = d0 + datetime.timedelta(days=k)
        start = d.replace(hour=hm(c["work_start"])[0], minute=hm(c["work_start"])[1])
        end = d.replace(hour=hm(c["work_end"])[0], minute=hm(c["work_end"])[1])
        if k == 0:
            m = (now.minute // 15 + 1) * 15
            start = max(start, now.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(minutes=m))
        s0, e0 = start.timestamp(), end.timestamp()
        busy = sorted((max(e["begin"], s0), min(e["end"], e0)) for e in ev if e["end"] > s0 and e["begin"] < e0)
        free, cur = [], s0
        for b, f in busy:
            if b - cur >= c["min_slot_min"] * 60:
                free.append((cur, b))
            cur = max(cur, f)
        if e0 - cur >= c["min_slot_min"] * 60:
            free.append((cur, e0))
        txt = ", ".join(f"{datetime.datetime.fromtimestamp(a).strftime('%H:%M')}-{datetime.datetime.fromtimestamp(b).strftime('%H:%M')} ({int((b - a) / 60)} min)" for a, b in free)
        print(f"{fmt_day(d)}: {txt or 'nessuna fascia libera'}")

def cmd_add(c, title, when, minutes, force):
    start = datetime.datetime.strptime(when, "%Y-%m-%d %H:%M")
    t0 = start.timestamp(); t1 = t0 + minutes * 60
    conf = [e for e in events(c, t0, t1) if not e["allDay"] and e["end"] > t0 and e["begin"] < t1]
    if conf and not force:
        print("NON CREATO: si sovrappone a:", "; ".join(f"{e['title']} ({datetime.datetime.fromtimestamp(e['begin']).strftime('%H:%M')})" for e in conf))
        print("Usa --force per creare comunque.")
        sys.exit(2)
    tt = title.replace("'", " ")
    android("content insert --uri content://com.android.calendar/events "
            f"--bind calendar_id:i:{c['write_calendar']} --bind title:s:'{tt}' "
            f"--bind dtstart:l:{int(t0 * 1000)} --bind dtend:l:{int(t1 * 1000)} "
            f"--bind eventTimezone:s:{c['timezone']} --bind hasAlarm:i:0", c)
    print(f"Evento creato: {title} il {when} per {minutes} minuti (calendario {c['write_calendar']}).")

# ---------- Mindwtr (snapshot data.json su Nextcloud) ----------
def now_iso():
    n = datetime.datetime.now(datetime.timezone.utc)
    return n.strftime("%Y-%m-%dT%H:%M:%S.") + f"{n.microsecond // 1000:03d}Z"

def parse_date(s):
    s = s.strip().lower()
    today = datetime.date.today()
    if s in ("oggi", "today"):
        return today.isoformat()
    if s in ("domani", "tomorrow"):
        return (today + datetime.timedelta(days=1)).isoformat()
    if s == "dopodomani":
        return (today + datetime.timedelta(days=2)).isoformat()
    m = re.fullmatch(r"\+(\d+)", s)
    if m:
        return (today + datetime.timedelta(days=int(m.group(1)))).isoformat()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        datetime.date.fromisoformat(s)
        return s
    raise ValueError("data non valida: " + s + " (usa AAAA-MM-GG, oggi, domani, +N)")

def read_snapshot(c):
    r = subprocess.run(["rclone", "cat", c["tasks_path"]], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError("lettura Nextcloud fallita: " + r.stderr.strip()[:200])
    return json.loads(r.stdout), r.stdout

def backup(raw):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    p = f"{BACKUP_DIR}/data-{time.strftime('%Y%m%d-%H%M%S')}.json"
    open(p, "w", encoding="utf-8").write(raw)
    for f in sorted(glob.glob(f"{BACKUP_DIR}/data-*.json"))[:-30]:
        os.remove(f)
    return p

def upload(c, path):
    r = subprocess.run(["rclone", "copyto", path, c["tasks_path"]], capture_output=True, text=True, timeout=90)
    if r.returncode != 0:
        raise RuntimeError("scrittura Nextcloud fallita: " + r.stderr.strip()[:200])

def verified(d2, kind, tid, rev):
    for e in d2.get(kind, []):
        if e.get("id") == tid:
            return (e.get("rev") or 0) >= rev
    return False

def mutate(c, fn):
    data, raw = read_snapshot(c)
    backup(raw)
    info = fn(data)
    tmp = f"{BACKUP_DIR}/_upload.json"
    open(tmp, "w", encoding="utf-8").write(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    upload(c, tmp)
    time.sleep(2)
    d2, _ = read_snapshot(c)
    ok = all(verified(d2, k, i, r) for k, i, r, m in info)
    for k, i, r, m in info:
        print(m)
    print("Verifica su Nextcloud:", "ok" if ok else "FALLITA (riprova, oppure agenda restore)")
    print("L'app Mindwtr vedrà la modifica alla prossima sincronizzazione.")

def est_text(v):
    if isinstance(v, str) and v.startswith("custom:"):
        return v[7:] + " min"
    return str(v)

def short(t):
    return (t.get("id") or "")[:8]

def active(t):
    return not t.get("deletedAt") and not t.get("purgedAt")

def find_tasks(data, q):
    ql = q.strip().lower()
    return [t for t in data.get("tasks", []) if active(t) and ((t.get("id") or "").lower().startswith(ql) or ql in (t.get("title") or "").lower())]

def unique_task(data, q):
    m = find_tasks(data, q)
    if not m:
        raise ValueError("nessun compito trovato per: " + q)
    if len(m) > 1:
        raise ValueError("più compiti corrispondono, usa l'id: " + "; ".join(f"{t.get('title')} ({short(t)})" for t in m[:6]))
    return m[0]

def project_id(data, name):
    ql = name.strip().lower()
    m = [p for p in data.get("projects", []) if not p.get("deletedAt") and (p.get("title") or "").strip().lower() == ql]
    if not m:
        raise ValueError("progetto non trovato: " + name + " (vedi: agenda task projects)")
    return m[0]["id"]

def cmd_tasks(c):
    d, _ = read_snapshot(c)
    proj = {p.get("id"): p.get("title", "") for p in d.get("projects", [])}
    ts = [t for t in d.get("tasks", []) if active(t) and t.get("status") not in ("done", "archived")]
    ts.sort(key=lambda t: (not t.get("isFocusedToday"), t.get("dueDate") or "9999", PRIO.get(t.get("priority"), 9)))
    if not ts:
        print("Nessun compito attivo.")
    for t in ts:
        parts = [f"[{t.get('status', '?')}] {t.get('title', '')} (id {short(t)})"]
        if t.get("isFocusedToday"): parts.append("in evidenza oggi")
        if t.get("dueDate"): parts.append("scadenza " + t["dueDate"][:10])
        if t.get("startTime"): parts.append("inizio " + t["startTime"][:16].replace("T", " "))
        if t.get("timeEstimate"): parts.append("stima " + est_text(t["timeEstimate"]))
        if t.get("priority"): parts.append("priorità " + t["priority"])
        if t.get("projectId") in proj: parts.append("progetto " + proj[t["projectId"]])
        if t.get("contexts"): parts.append("contesti " + " ".join(t["contexts"]))
        print("- " + " | ".join(parts))

def apply_opts(data, t, a, c):
    ch = False
    if getattr(a, "title", None):
        t["title"] = a.title; ch = True
    if getattr(a, "status", None):
        if a.status not in STATUSES: raise ValueError("stato non valido: " + a.status)
        t["status"] = a.status
        if a.status == "done": t["completedAt"] = now_iso()
        else: t.pop("completedAt", None)
        ch = True
    if getattr(a, "due", None):
        if a.due.lower() == "none": t.pop("dueDate", None)
        else: t["dueDate"] = parse_date(a.due)
        ch = True
    if getattr(a, "start", None):
        if a.start.lower() == "none": t.pop("startTime", None)
        else: t["startTime"] = parse_date(a.start)
        ch = True
    if getattr(a, "est", None):
        if a.est.lower() == "none": t.pop("timeEstimate", None)
        else: t["timeEstimate"] = "custom:" + str(int(a.est))
        ch = True
    if getattr(a, "priority", None):
        if a.priority.lower() == "none": t.pop("priority", None)
        else:
            if a.priority not in PRIOS: raise ValueError("priorità non valida: " + a.priority)
            t["priority"] = a.priority
        ch = True
    if getattr(a, "project", None):
        if a.project.lower() == "none": t.pop("projectId", None)
        else: t["projectId"] = project_id(data, a.project)
        ch = True
    if getattr(a, "note", None):
        t["description"] = a.note; ch = True
    if getattr(a, "focus", False):
        t["isFocusedToday"] = True; ch = True
    if getattr(a, "unfocus", False):
        t["isFocusedToday"] = False; ch = True
    for ctx in (getattr(a, "context", None) or []):
        if ctx not in t.setdefault("contexts", []): t["contexts"].append(ctx); ch = True
    for tag in (getattr(a, "tag", None) or []):
        if tag not in t.setdefault("tags", []): t["tags"].append(tag); ch = True
    return ch

def bump(t, c):
    t["rev"] = (t.get("rev") or 0) + 1
    t["revBy"] = c["device_id"]
    t["updatedAt"] = now_iso()

def task_cmd(c, a):
    if a.tcmd == "projects":
        d, _ = read_snapshot(c)
        ps = [p for p in d.get("projects", []) if not p.get("deletedAt")]
        for p in ps:
            print(f"- {p.get('title')} [{p.get('status')}] (id {(p.get('id') or '')[:8]})")
        if not ps: print("Nessun progetto.")
    elif a.tcmd == "find":
        d, _ = read_snapshot(c)
        m = find_tasks(d, a.query)
        for t in m:
            print(f"- [{t.get('status')}] {t.get('title')} (id {short(t)})" + (f" | scadenza {t['dueDate'][:10]}" if t.get("dueDate") else ""))
        if not m: print("Nessun compito trovato.")
    elif a.tcmd == "add":
        def fn(data):
            if not a.force:
                for t in data.get("tasks", []):
                    if active(t) and t.get("status") not in ("done", "archived") and (t.get("title") or "").strip().lower() == a.title.strip().lower():
                        raise ValueError(f"esiste già un compito attivo con questo titolo (id {short(t)}); usa --force per crearlo comunque")
            n = now_iso()
            t = {"id": str(uuid.uuid4()), "title": a.title, "status": a.status or "inbox", "taskMode": "task",
                 "tags": [], "contexts": [], "isFocusedToday": False, "pushCount": 0,
                 "createdAt": n, "updatedAt": n, "rev": 1, "revBy": c["device_id"]}
            if t["status"] not in STATUSES: raise ValueError("stato non valido: " + t["status"])
            a.status = None
            apply_opts(data, t, a, c)
            t["rev"] = 1; t["updatedAt"] = n
            data.setdefault("tasks", []).append(t)
            return [("tasks", t["id"], 1, f"Compito creato: {t['title']} (id {short(t)}, stato {t['status']})")]
        mutate(c, fn)
    elif a.tcmd in ("done", "update"):
        def fn(data):
            t = unique_task(data, a.query)
            if a.tcmd == "done":
                a.status = "done"
            if not apply_opts(data, t, a, c):
                raise ValueError("nessuna modifica richiesta")
            bump(t, c)
            return [("tasks", t["id"], t["rev"], f"Compito aggiornato: {t['title']} (id {short(t)}, stato {t['status']})")]
        mutate(c, fn)
    else:
        print("Uso: agenda task find|projects|add|done|update ...")

def cmd_restore(c, file):
    files = sorted(glob.glob(f"{BACKUP_DIR}/data-*.json"))
    if not file:
        print("Backup disponibili (dal più vecchio):")
        for f in files[-10:]:
            print(" ", os.path.basename(f), os.path.getsize(f), "byte")
        return
    path = file if os.path.exists(file) else f"{BACKUP_DIR}/{file}"
    json.load(open(path, encoding="utf-8"))
    d, raw = read_snapshot(c)
    backup(raw)
    upload(c, path)
    print("Ripristinato", os.path.basename(path), "su Nextcloud. Sincronizza l'app per vederlo.")

def main():
    c = cfg()
    p = argparse.ArgumentParser(prog="agenda", description="Calendario Android e compiti Mindwtr")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("config")
    s = sub.add_parser("cal"); s.add_argument("days", nargs="?", type=int, default=7)
    s = sub.add_parser("free"); s.add_argument("days", nargs="?", type=int, default=3)
    sub.add_parser("tasks")
    s = sub.add_parser("add"); s.add_argument("title"); s.add_argument("when"); s.add_argument("minutes", nargs="?", type=int, default=60); s.add_argument("--force", action="store_true")
    s = sub.add_parser("restore"); s.add_argument("file", nargs="?")
    t = sub.add_parser("task")
    ts = t.add_subparsers(dest="tcmd")
    ts.add_parser("projects")
    s = ts.add_parser("find"); s.add_argument("query")
    def opts(s):
        s.add_argument("--status"); s.add_argument("--due"); s.add_argument("--start"); s.add_argument("--est")
        s.add_argument("--priority"); s.add_argument("--project"); s.add_argument("--note")
        s.add_argument("--focus", action="store_true"); s.add_argument("--context", action="append"); s.add_argument("--tag", action="append")
    s = ts.add_parser("add"); s.add_argument("title"); opts(s); s.add_argument("--force", action="store_true")
    s = ts.add_parser("done"); s.add_argument("query")
    s = ts.add_parser("update"); s.add_argument("query"); s.add_argument("--title"); opts(s); s.add_argument("--unfocus", action="store_true")
    a = p.parse_args()
    try:
        if a.cmd in (None, "config"):
            print(json.dumps(c, indent=2, ensure_ascii=False)); return
        if a.cmd == "cal": cmd_cal(c, a.days)
        elif a.cmd == "free": cmd_free(c, a.days)
        elif a.cmd == "tasks": cmd_tasks(c)
        elif a.cmd == "add": cmd_add(c, a.title, a.when, a.minutes, a.force)
        elif a.cmd == "restore": cmd_restore(c, a.file)
        elif a.cmd == "task": task_cmd(c, a)
    except SystemExit:
        raise
    except Exception as e:
        print("ERRORE:", e); sys.exit(1)

main()
