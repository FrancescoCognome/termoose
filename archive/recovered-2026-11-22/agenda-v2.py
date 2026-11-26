#!/usr/bin/env python3
import json, os, re, subprocess, sys, datetime

HOME = os.path.expanduser("~")
CFG_PATH = f"{HOME}/kai-ecosystem/agenda.json"
DEFAULTS = {"backend": "adb", "busy_calendars": [1, 37, 38], "write_calendar": 1,
            "work_start": "08:00", "work_end": "21:00", "min_slot_min": 30,
            "tasks_path": "nextcloud:data.json", "timezone": "Europe/Rome"}
GG = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
KEYS = ["title", "begin", "end", "allDay", "calendar_id", "eventLocation"]
PRIO = {"urgent": 0, "high": 1, "medium": 2, "low": 3}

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

def android(cmd, c):
    env = None
    if c["backend"] == "rish":
        argv = ["rish", "-c", cmd]
        env = dict(os.environ, RISH_APPLICATION_ID="com.termux")
    else:
        argv = ["adb", "shell", cmd]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=40, env=env)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError(((r.stderr or r.stdout) or "errore").strip()[:300])
    return r.stdout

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

def cmd_cal(c, days):
    d0 = today0()
    ev = events(c, d0.timestamp(), (d0 + datetime.timedelta(days=days)).timestamp())
    if not ev:
        print("Nessun evento nei prossimi", days, "giorni.")
    for e in ev:
        if e["allDay"]:
            d = datetime.datetime.utcfromtimestamp(e["begin"])
            print(f"{fmt_day(d)} tutto il giorno: {e['title']}")
        else:
            b = datetime.datetime.fromtimestamp(e["begin"]); f = datetime.datetime.fromtimestamp(e["end"])
            loc = f" @ {e['loc']}" if e["loc"] and e["loc"] != "NULL" else ""
            print(f"{fmt_day(b)} {b.strftime('%H:%M')}-{f.strftime('%H:%M')}: {e['title']}{loc}")

def hm(s):
    h, m = s.split(":")
    return int(h), int(m)

def cmd_free(c, days):
    d0 = today0()
    ev = [e for e in events(c, d0.timestamp(), (d0 + datetime.timedelta(days=days)).timestamp()) if not e["allDay"]]
    now = datetime.datetime.now()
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

def cmd_tasks(c):
    r = subprocess.run(["rclone", "cat", c["tasks_path"]], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:300])
    d = json.loads(r.stdout)
    proj = {p.get("id"): p.get("title", "") for p in d.get("projects", [])}
    ts = [t for t in d.get("tasks", []) if not t.get("deletedAt") and t.get("status") not in ("done", "archived")]
    ts.sort(key=lambda t: (not t.get("isFocusedToday"), t.get("dueDate") or "9999", PRIO.get(t.get("priority"), 9)))
    if not ts:
        print("Nessun compito attivo.")
    for t in ts:
        parts = [f"[{t.get('status', '?')}] {t.get('title', '')}"]
        if t.get("isFocusedToday"): parts.append("in evidenza oggi")
        if t.get("dueDate"): parts.append("scadenza " + t["dueDate"][:10])
        if t.get("startTime"): parts.append("inizio " + t["startTime"][:16].replace("T", " "))
        if t.get("timeEstimate"): parts.append("stima " + str(t["timeEstimate"]))
        if t.get("priority"): parts.append("priorità " + t["priority"])
        if t.get("projectId") in proj: parts.append("progetto " + proj[t["projectId"]])
        print("- " + " | ".join(parts))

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

def main():
    c = cfg()
    a = [x for x in sys.argv[1:] if x != "--force"]
    force = "--force" in sys.argv
    if not a or a[0] == "config":
        print(json.dumps(c, indent=2, ensure_ascii=False)); return
    try:
        if a[0] == "cal":
            cmd_cal(c, int(a[1]) if len(a) > 1 else 7)
        elif a[0] == "free":
            cmd_free(c, int(a[1]) if len(a) > 1 else 3)
        elif a[0] == "tasks":
            cmd_tasks(c)
        elif a[0] == "add" and len(a) >= 3:
            cmd_add(c, a[1], a[2], int(a[3]) if len(a) > 3 else 60, force)
        else:
            print('Uso: agenda cal [giorni] | free [giorni] | tasks | add "titolo" "AAAA-MM-GG HH:MM" [minuti] [--force] | config')
    except SystemExit:
        raise
    except Exception as e:
        print("ERRORE:", e); sys.exit(1)

main()
