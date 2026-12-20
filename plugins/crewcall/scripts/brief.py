"""crewcall brief: what the crew did, decided, and is waiting on the owner for, read straight from the files.

No model and no network. It reads the work logs, the channel, the minutes and each team's report, groups what it finds
by team with the newest first, and remembers when the owner last asked so the next brief starts there."""
import glob, hashlib, json, os, re, time

import crewlib as C

STAMP = re.compile(r"^- (\d\d)-(\d\d) (\d\d):(\d\d) · (.*)$")
POST = re.compile(r"^(\w[\w'-]*) \(([^)]*)\): (.*)$")
MINUTES = re.compile(r"^(\d{4})-(\d\d)-(\d\d)-(\d\d)(\d\d)(?:-\d+)?\.md$")
NOTED = re.compile(r"^(.*) \(noted by ([^)]+)\)$")
FIRST_DAY = 86400
PER_TEAM = 5
OPEN_DAYS = 7


def when(month, day, hour, minute, now):
    """log stamps have no year: take this year's, or last year's when that would be in the future"""
    year = time.localtime(now).tm_year
    t = time.mktime((year, month, day, hour, minute, 0, 0, 0, -1))
    if t > now + 86400:
        t = time.mktime((year - 1, month, day, hour, minute, 0, 0, 0, -1))
    return t


def parse_since(text, now):
    """2h, 3d, 45m, 1w, today, yesterday, 2026-12-19 or 2026-12-19 14:00"""
    s = (text or "").strip().lower()
    m = re.fullmatch(r"(\d+)\s*([mhdw])", s)
    if m:
        return now - int(m.group(1)) * {"m": 60, "h": 3600, "d": 86400, "w": 7 * 86400}[m.group(2)]
    if s in ("today", "yesterday"):
        lt = time.localtime(now)
        midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        return midnight - (86400 if s == "yesterday" else 0)
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return time.mktime(time.strptime(s, fmt))
        except ValueError:
            pass
    raise ValueError(f"'{text}' isn't a time I know. Try 2h, 3d, today, yesterday or 2026-12-19.")


def waiting_in(report, owner):
    """the bullets under the report's 'Waiting on <owner>' heading, without 'none' and 'nothing'"""
    items, inside = [], False
    for line in report.splitlines():
        head = re.match(r"^#{1,3}\s+(.*)$", line)
        if head:
            inside = head.group(1).strip().casefold() == f"waiting on {owner}".casefold()
        elif inside and re.match(r"^\s*[-*]\s+", line):
            item = re.sub(r"^\s*[-*]\s+", "", line).strip()
            if item and not re.match(r"^(none|nothing)\b.{0,8}$", item, re.I):
                items.append(item)
    return items


def kind_of(text, owner):
    """a log line that starts 'Decided:' is a decision; 'Waiting on <owner>:' or 'Needs <owner>:' is waiting"""
    low, who = text.casefold(), re.escape(owner.casefold())
    if re.match(r"^(decided|decision)\b\s*:?", low):
        return "decided", re.sub(r"^(decided|decision)\b\s*:?\s*", "", text, flags=re.I)
    if re.match(rf"^(waiting on|needs|asks?) {who}\b\s*:?", low):
        return "waiting", re.sub(rf"^(waiting on|needs|asks?) {who}\b\s*:?\s*", "", text, flags=re.I)
    return "did", text


def gather(config, now):
    """every dated thing in the company folder, and what is waiting on the owner right now"""
    owner = config["owner"]["name"]
    people = C.cards(active_only=False)
    team_of = {c["name"].casefold(): c.get("team") or "" for c in people}
    team_of_name = lambda n: team_of.get((n or "").casefold(), "")
    events, waiting = [], []

    for f in glob.glob(C.path("logs", "*.md")):
        name = os.path.basename(f)[:-3]
        mine = []
        for line in C.read(f).splitlines():
            m = STAMP.match(line)
            if m:
                kind, text = kind_of(m.group(5), owner)
                mine.append({"t": when(*map(int, m.groups()[:4]), now), "team": team_of_name(name), "who": name, "kind": kind, "text": text})
        events += mine
        last = mine[-1] if mine else None  # the file is in the order things happened
        card = next((c for c in people if c["name"].casefold() == name.casefold()), None)
        answered = card and (C.load_json(C.path(".state", f"{card['sessionId']}.json")) or {}).get("turn", 0) >= last["t"] if last else False
        if last and last["kind"] == "waiting" and not answered and now - last["t"] < OPEN_DAYS * 86400:
            waiting.append({"team": last["team"], "who": name, "text": last["text"], "t": last["t"]})

    for line in C.read(C.path("channel.md")).splitlines():
        m = STAMP.match(line)
        p = POST.match(m.group(5)) if m else None
        if p:
            events.append({"t": when(*map(int, m.groups()[:4]), now), "team": team_of_name(p.group(1)), "who": p.group(1), "kind": "post", "text": p.group(3)})

    for f in glob.glob(C.path("meetings", "*.md")):
        m = MINUTES.match(os.path.basename(f))
        if not m:
            continue
        t = os.path.getmtime(f)  # written when the meeting ends, so a brief run during it doesn't skip its decisions
        section = ""
        for line in C.read(f).splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
            elif section in ("Decisions", "Tasks") and line.startswith("- ") and not re.match(r"^- (none|nothing)\b", line, re.I):
                n = NOTED.match(line[2:])
                text, who = (n.group(1), n.group(2)) if n else (line[2:], "")
                owner_of = re.match(r"^(\w[\w'-]*):", text)  # a task is "Linus: measure it", so it goes to Linus's team
                team = (team_of_name(owner_of.group(1)) if owner_of and section == "Tasks" else "") or team_of_name(who) or "hub"
                events.append({"t": t, "team": team, "who": "standup", "kind": "decided" if section == "Decisions" else "task", "text": text})

    for team in ["hub"] + [t["id"] for t in config["teams"]]:
        for item in waiting_in(C.read(C.path("teams", team, "report.md")), owner):
            waiting.append({"team": team, "who": "", "text": item, "t": 0})
    for i, e in enumerate(events):
        e["seq"] = i  # lines from the same minute keep the order they were written in
    return events, waiting


def short_time(t, now):
    return time.strftime("%a %H:%M" if now - t < 6 * 86400 else "%d %b %H:%M", time.localtime(t))


def key(e):
    return hashlib.sha1(f"{e['t']}|{e['who']}|{e['kind']}|{e['text']}".encode()).hexdigest()[:12]


def brief(config, since, now=None, team=None, full=False, shown=(), as_json=False):
    """the text of the brief, and the keys of what it showed from its last minute.

    Stamps keep only the minute, so the minute of the last brief is read again, and `shown` (what that brief already
    showed from it) is left out."""
    now = now or time.time()
    owner = config["owner"]["name"]
    events, waiting = gather(config, now)
    events = [e for e in events if since - since % 60 <= e["t"] <= now + 60 and key(e) not in shown]
    tail = [key(e) for e in events if e["t"] >= now - now % 60]
    if team:
        events = [e for e in events if e["team"] == team]
        waiting = [w for w in waiting if w["team"] == team]
    teams = {}
    for e in events + waiting:
        teams.setdefault(e["team"], {"events": [], "waiting": []})
    for e in events:
        teams[e["team"]]["events"].append(e)
    for w in waiting:
        teams[w["team"]]["waiting"].append(w)
    latest = lambda k: max([e["t"] for e in teams[k]["events"]] or [0])
    order = sorted(teams, key=lambda k: (-latest(k), C.team_name(config, k) if k else "~"))

    head = f"Since {short_time(since, now)}" if since > 0 else "Everything on file"
    news = [e for e in events if e["kind"] != "waiting"]  # an open question is counted under waiting
    count = f"{len(news)} new" if news else "nothing new"
    out = [f"{head} · {count} · {len(waiting)} waiting on {owner}"]
    def item(e):
        return {"who": e["who"], "text": e["text"], "time": e["t"] or None}

    groups = []
    for k in order:
        block = teams[k]
        lead = next((c["name"] for c in C.cards() if c.get("team") == k and c.get("role") in ("hub", "lead")), "")
        name = C.team_name(config, k) if k else "Not on the crew"
        if as_json:
            group = {"team": k, "name": name, "lead": lead, "waiting": [item(w) for w in block["waiting"]]}
            groups.append(group)
        else:
            out += ["", name + (f" · {lead}" if lead else "")]
        if not as_json and block["waiting"]:
            out.append(f"  Waiting on {owner}")
            out += [f"  - {w['text']}" + (f" ({w['who']}, {short_time(w['t'], now)})" if w["who"] else "") for w in block["waiting"]]
        for kind, label in (("decided", "Decided"), ("task", "Tasks"), ("did", "Done"), ("post", "Posted")):
            rows = sorted([e for e in block["events"] if e["kind"] == kind], key=lambda e: (-e["t"], -e["seq"]))
            if as_json:
                group[label.lower()] = [item(e) for e in rows]
                continue
            if not rows:
                continue
            out.append(f"  {label}")
            shown = rows if full else rows[:PER_TEAM]
            out += [f"  - {short_time(e['t'], now)} {e['who']}: {e['text']}"[:240] for e in shown]
            if len(rows) > len(shown):
                out.append(f"  - and {len(rows) - len(shown)} more: crewcall brief " + (f"--team {k}" if k else "--all"))
    quiet = [C.team_name(config, t["id"]) for t in config["teams"] if t["id"] not in teams and not team]
    if as_json:
        return json.dumps({"owner": owner, "since": since, "teams": groups, "quiet": quiet}, ensure_ascii=False) + "\n", tail
    if quiet:
        out += ["", "Quiet: " + ", ".join(quiet) + "."]
    return "\n".join(out) + "\n", tail


def marker_path():
    return C.path(".state", "brief.json")


def last_seen(config):
    """when the owner last asked, and what that brief showed from its last minute"""
    mark = (C.load_json(marker_path()) or {}).get(config["owner"]["name"].casefold())
    return (mark.get("at"), mark.get("shown") or []) if isinstance(mark, dict) else (None, [])


def mark_seen(config, now, shown):
    data = C.load_json(marker_path()) or {}
    data[config["owner"]["name"].casefold()] = {"at": now, "shown": shown}
    C.write(marker_path(), json.dumps(data) + "\n")


def command(config, a):
    now = time.time()
    team = None
    if a.team:
        want = a.team.strip().casefold()
        known = {"hub": "hub", **{t["id"]: t["id"] for t in config["teams"]}, **{(t.get("name") or "").casefold(): t["id"] for t in config["teams"]}}
        team = known.get(want)
        if not team:
            raise SystemExit(f"There is no team {a.team}. Teams: {', '.join(['hub'] + [t['id'] for t in config['teams']])}.")
    if a.all:
        since = 0
    elif a.since:
        try:
            since = parse_since(a.since, now)
        except ValueError as e:
            raise SystemExit(str(e))
    seen, shown = None, []
    if not (a.all or a.since):
        seen, shown = last_seen(config)
        since = seen if seen else now - FIRST_DAY
    text, tail = brief(config, since, now, team, full=bool(team) or a.all, shown=set(shown), as_json=a.json)
    print(text, end="")
    if not (a.all or a.since or a.team or a.keep):
        same_minute = seen and seen - seen % 60 == now - now % 60
        mark_seen(config, now, sorted(set(tail) | (set(shown) if same_minute else set())))
