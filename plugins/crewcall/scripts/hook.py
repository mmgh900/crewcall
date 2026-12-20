#!/usr/bin/env python3
"""Crewcall's hooks: hook.py session-start|prompt|subagent-start|after-bash|stop [--agent claude|codex|gemini], hook JSON on stdin.

They do nothing until a company is set up, and nothing for sessions outside its folders. They fail open: an error here
never blocks a session (set CREWCALL_DEBUG=1 to write errors to .state/errors.log). CREWCALL_OFF=1 turns them off."""
import hashlib, json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents
import crewlib as C

AGENT = agents.get("claude")  # which agent called: hook.py <event> --agent codex
SAID = []  # what the hook says, in order; the agent's adapter writes it out at the end
BOARD_CAP, MAP_CAP, CHANNEL_LINES = 6000, 5000, 12


def state_path(sid):
    return C.path(".state", f"{sid}.json")


def say(text):
    SAID.append(("text", text))


def context(event, text):
    SAID.append(("context", event, text))


def block(reason):
    SAID.append(("block", reason))


def asked_to_join(config, prompt):
    """the person asked this session to join: "join the crew", "you lead web", "you're the hub", /crewcall:join or :hire"""
    teams = [re.escape(w) for t in config["teams"] for w in (t["id"], t.get("name") or "") if w]
    team = f"(?:{'|'.join(teams)})" if teams else r"(?!x)x"
    words = (r"\bjoin (?:the |our |my )?(?:crew|company|crewcall)\b|/crewcall:(?:join|hire)\b|\bcrewcall join\b"
             rf"|\byou(?:'re| are) (?:the |our |my )?(?:hub|{team} lead|lead (?:of|for) (?:the )?{team})\b|\byou lead (?:the )?{team}\b")
    return bool(re.search(words, prompt or "", re.I))


def join_text(config, sid):
    hub = C.hub_of(C.cards())
    teams = ", ".join(f"{t['id']} ({t.get('does') or t.get('name') or ''})" for t in config["teams"]) or "none yet"
    return (f"{config['owner']['name']} runs their {AGENT.crew} in this folder as a small company, {config['company']}, with the Crewcall plugin. "
            f"If {config['owner']['name']} just asked this session to join the crew, join first, then do what you were asked; if not, ignore this:\n"
            f"{C.RUN} join --session {sid}{flag()} --name <one first name nobody has> --team <team> --role <lead|engineer> --lead <your lead's name, if you are an engineer> "
            f"--emoji <one emoji> --task \"<what you work on, a few words>\"\n"
            f"Teams: {teams}. " + (f"The hub is {hub['name']}." if hub else "There is no hub yet: if this session coordinates the others, join with --team hub --role hub.")
            + f" Pick the team your task belongs to; be an engineer unless {config['owner']['name']} or the hub made you a lead. The command prints your session title: set it if you have a tool for that. "
              f"How the company works: {C.path('HANDBOOK.md')}.")


def flag():
    """Claude Code is the default; other agents say who they are when they join"""
    return "" if AGENT.name == "claude" else f" --agent {AGENT.name}"


def hint(config, sid):
    return (f"Crewcall: {config['owner']['name']} keeps a crew of {AGENT.crew} in this folder ({config['company']}). This session isn't on it "
            f"and doesn't need to be; carry on as usual. Only if {config['owner']['name']} asks you to join the crew: {C.RUN} join --session {sid}{flag()} "
            f"(the full command comes when they ask).")


def once(st, label, text, source):
    """in full when the context lacks it, one line when an earlier copy is still there"""
    digest = hashlib.sha1(text.encode()).hexdigest()
    seen = st.setdefault("shown", {})
    same = source == "resume" and seen.get(label) == digest
    seen[label] = digest
    return f"({label} hasn't changed since you last saw it: {C.path(label)})" if same else text


def session_start(config, inp, sid, card, st):
    out = []
    C.write_launcher()
    C.write(C.path("TEAM-MAP.md"), C.team_map(config))
    if not card:
        return  # joining is opt-in: a session that isn't on the crew gets nothing here
    source = inp.get("source", "startup")
    board = C.read(C.path("BOARD.md"))[:BOARD_CAP]
    if board.strip():
        out.append(once(st, "BOARD.md", board, source))
    out.append(once(st, "TEAM-MAP.md", C.team_map(config)[:MAP_CAP], source))
    say("\n\n".join(out))


def new_posts(st, card):
    chan = C.path("channel.md")
    size = os.path.getsize(chan) if os.path.exists(chan) else 0
    seen = st.get("channel")
    st["channel"] = size
    if seen is None or size <= seen:
        return ""
    with open(chan, "rb") as fh:
        fh.seek(seen)
        lines = fh.read().decode("utf-8", "ignore").splitlines()
    mine = f" · {card['name']} ("
    lines = [l for l in lines if l.startswith("- ") and mine not in l][-CHANNEL_LINES:]
    return "New in the company channel (channel.md):\n" + "\n".join(lines) if lines else ""


def prompt(config, inp, sid, card, st):
    st["turn"] = time.time()
    if not card:
        if asked_to_join(config, inp.get("prompt")):
            say(join_text(config, sid))
        elif config["rules"]["joinHint"] and not st.get("hinted"):
            say(hint(config, sid))
        st["hinted"] = True
        return
    out = [st.pop("note", "")]
    out.append(new_posts(st, card))
    out = [o for o in out if o]
    if out:
        say("\n\n".join(out))
    m = C.live_meeting()
    if m and card["name"] in m["invited"] + m["participants"] and card["name"] not in m["removed"]:
        say(f"📞 {config['owner']['name']}'s standup is live. Finish what this prompt needs quickly and end your turn; the hook then brings you into the meeting.")


def subagent_start(config, inp, sid, card, st):
    if not card:
        return
    context("SubagentStart", f"You work inside {config['company']}, a small company of {AGENT.crew}. This is who is in it, in case a name comes up. "
                             f"You are a helper, not a member: don't join, log or post.\n\n{C.team_map(config)[:MAP_CAP]}")


def git_target(cmd, cwd):
    """the folder a git commit or push in this command ran in, following cd and git -C"""
    m = re.search(r"\bgit\b[^|;&\n]*?\s(commit|push)\b", cmd)
    if not m:
        return None, None
    unquote = lambda p: os.path.expanduser(os.path.expandvars(p.strip("'\"")))
    where = cwd
    for c in re.finditer(r"(?:^|[;&|(\n]\s*)cd\s+(\"[^\"]+\"|'[^']+'|[^\s;&|)]+)", cmd[:m.start()]):
        where = os.path.normpath(os.path.join(where, unquote(c.group(1))))
    gc = re.search(r"\s-C\s+(\"[^\"]+\"|'[^']+'|\S+)", m.group(0))
    if gc:
        where = os.path.normpath(os.path.join(where, unquote(gc.group(1))))
    return m.group(1), where


def log_git(config, inp, card, st):
    if not config["rules"]["autoLogCommits"]:
        return
    what, where = git_target((inp.get("tool_input") or {}).get("command", ""), inp.get("cwd", ""))
    if not what:
        return
    git = lambda *a: subprocess.run(["git", "-C", where, *a], capture_output=True, text=True, timeout=5).stdout.strip()
    top = git("rev-parse", "--show-toplevel")
    if not top:
        return
    origin = os.path.basename(git("remote", "get-url", "origin"))
    repo = (origin[:-4] if origin.endswith(".git") else origin) or os.path.basename(top)
    branch = git("branch", "--show-current")
    if what == "push":
        C.add_log(card["name"], f"pushed {repo}@{branch}")
        return
    sha, _, rest = git("log", "-1", "--format=%h %ct %s").partition(" ")
    when, _, subject = rest.partition(" ")
    if sha and when.isdigit() and time.time() - int(when) < 300 and st.get("commit") != sha:
        st["commit"] = sha
        C.add_log(card["name"], f"commit {repo}@{branch} {sha} {subject[:100]}")


def after_bash(config, inp, sid, card, st):
    if not card:
        return
    log_git(config, inp, card, st)
    m = C.live_meeting()
    name = card["name"]
    if m and name in m["invited"] and name not in m["participants"] + m["removed"] and st.get("told") != m["id"]:
        st["told"] = m["id"]
        context("PostToolUse", f"📞 {config['owner']['name']}'s standup just started and you're invited. Finish the step you're on, start nothing new, leave your work "
                               "where you can pick it up, then end your turn; the hook brings you into the meeting and sends you back afterwards.")


def stop_for_meeting(config, card, st):
    """while a meeting is live, ending a turn means going (back) into the room; once it's over, going back to work"""
    raw = C.load_json(C.LIVE) or {}
    m, name, mine = C.live_meeting(), card["name"], st.get("meeting") or {}
    removed = bool(m and name in m["removed"])
    if m and name in m["invited"] + m["participants"] and not removed:
        if mine.get("id") != m["id"]:
            mine = {"id": m["id"], "since": time.time()}
        if time.time() - mine["since"] > 3 * 3600:
            return False
        first = not mine.get("joined")
        mine["joined"] = True
        st["meeting"] = mine
        owner = config["owner"]["name"]
        run = f"{C.RUN} room wait --as {name}"
        if first:
            reason = (f"📞 {owner}'s standup is live and you're invited. Join now: run `{run}`, as written and on its own. It shows what's been said and tells you when it's your turn. "
                      f"Leave other work until the meeting ends; the hook sends you back to it.")
            if card.get("role") == "hub":
                idle = [n for n in m["invited"] if n != name and n not in m["participants"] + m["removed"]]
                people = C.cards()
                elsewhere = [n for n in idle if (C.find(n, people) or {}).get("agent")]  # Claude Code's messaging can't reach other agents
                idle = [n for n in idle if n not in elsewhere]
                if elsewhere:
                    reason += (f" {', '.join(elsewhere)} run{'s' if len(elsewhere) == 1 else ''} in another coding agent that can't be woken from here: "
                               f"tell {owner} to send {'it' if len(elsewhere) == 1 else 'each'} any message.")
                if idle:
                    reason += (f" Before that, wake the invited sessions that haven't come in yet ({', '.join(idle)}): if you have ListAgents and SendMessage, "
                               f"send each one this line: \"{owner}'s standup is live. End your turn and the Crewcall hook brings you in.\" "
                               f"Without those tools, tell {owner} which sessions to send any message to.")
            if card.get("role") in ("hub", "lead"):
                reason += f" First get current on everyone who reports to you: read their logs in {C.path('logs')} and your team's report with your Read tool."
        else:
            reason = (f"📞 You're in {owner}'s standup. Run `{run}` now. It returns when something new is said, when it's your turn, or when the meeting ends. "
                      f"Then answer, take a note, or say nothing, and end your turn. No other work until it's over.")
        block(reason)
        return True
    if mine.get("joined"):
        st["meeting"] = {}
        minutes = raw.get("minutes") if raw.get("id") == mine.get("id") else None
        what = "You were removed from the standup" if removed else "The standup is over" + (f" (minutes: {minutes})" if minutes else "")
        block(f"📞 {what}. Go back to what you were doing before it. If you had nothing in progress, end your turn.")
        return True
    return False


def final_message(inp):
    """the text Claude ended the turn with: Stop gives it as last_assistant_message; older versions only have the transcript"""
    text = inp.get("last_assistant_message")
    if isinstance(text, str):
        return text
    p = inp.get("transcript_path") or ""
    if not os.path.isfile(p):
        return ""
    with open(p, "rb") as fh:
        fh.seek(max(0, os.path.getsize(p) - 256 * 1024))
        lines = fh.read().decode("utf-8", "ignore").splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "assistant":
            continue
        msg = entry.get("message")
        if isinstance(msg, dict):
            content = msg.get("content")
            parts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"] if isinstance(content, list) else [content or ""]
            if "".join(parts).strip():
                return "\n".join(parts)
    return ""


def plain(line):
    line = re.sub(r"^\s*(?:#+|>|[-*+]|\d+[.)])\s*", "", line)
    line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
    return " ".join(line.replace("**", "").replace("__", "").replace("`", "").split())


def summary(text, cap=200):
    """the first real sentence of the final message, and its closing question if it ends on one; no model"""
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    lines = [plain(l) for l in text.splitlines()]
    lines = [l for l in lines if len(l) >= 12 and not l.endswith(":")]
    if not lines:
        return "", ""
    first = re.split(r"(?<=[.!?])\s+", lines[0])[0]
    cut = lambda t: t if len(t) <= cap else t[:cap - 1].rsplit(" ", 1)[0] + "…"
    last = re.split(r"(?<=[.!?])\s+", lines[-1])[-1]
    question = cut(last) if last.endswith("?") and len(last) >= 12 and last != first else ""
    return cut(first), question


def auto_log(config, inp, card):
    """write the turn's log line from its final message, so the session needn't run a command for it"""
    did, question = summary(final_message(inp))
    if not did:
        return False
    C.add_log(card["name"], did)
    if question and card.get("role") in ("hub", "lead"):  # engineers ask their lead, not the owner
        C.add_log(card["name"], f"Waiting on {config['owner']['name']}: {question}")
    return True


def remind(config, st, text):
    """a missing log line or report: a note at the start of the next prompt, or, with rules.logBlocking, held now"""
    if config["rules"]["logBlocking"]:
        block(text + " Then end your turn.")
    else:
        st["note"] = text + " Do it alongside what you're asked next; it needn't hold anything up."


def stop(config, inp, sid, card, st):
    if not card or stop_for_meeting(config, card, st) or inp.get("stop_hook_active"):
        return
    rules, start = config["rules"], st.get("turn")
    if not start or time.time() - start < rules["longTurnSeconds"]:
        return
    fresh = lambda p: os.path.exists(p) and os.path.getmtime(p) >= start
    name = card["name"]
    if rules["log"] and not fresh(C.log_path(name)) and not (rules["autoLog"] and auto_log(config, inp, card)):
        remind(config, st, f"Crewcall: your last long turn left nothing in your work log. Add one line: {C.RUN} log --as {name} \"<what you did, the outcome, a link or path>\". "
                           f"If you found something other teams can use, also run {C.RUN} post --as {name} \"<the useful thing>\".")
        return
    report = C.path("teams", card.get("team") or "", "report.md")
    if rules["report"] and card.get("role") in ("hub", "lead") and os.path.exists(report) and not fresh(report):
        remind(config, st, f"Crewcall: you lead this team and {report} wasn't touched in your last long turn. Make it match: drop what's done or decided, add what's new, and keep "
                           f"'Waiting on {config['owner']['name']}' to open decisions.")


EVENTS = {"session-start": session_start, "prompt": prompt, "subagent-start": subagent_start, "after-bash": after_bash, "stop": stop}


def main(argv=None):
    global AGENT
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--agent" in argv:
        i = argv.index("--agent")
        AGENT = agents.get(argv[i + 1] if i + 1 < len(argv) else "")
        del argv[i:i + 2]
    if os.environ.get("CREWCALL_OFF") or not argv or not AGENT or argv[0] not in EVENTS:
        return
    config = C.load_config()
    if not config:
        return
    inp = AGENT.read(json.load(sys.stdin))
    sid = C.safe_id(inp.get("session_id", ""))
    if not sid or not C.in_scope(config, inp.get("cwd", "")):
        return
    card = C.card_of(sid)
    if card:
        os.utime(C.path("crew", f"{sid}.json"))
    st = C.load_json(state_path(sid)) or {}
    try:
        EVENTS[argv[0]](config, inp, sid, card, st)
    finally:
        AGENT.write(argv[0], SAID)
    C.write(state_path(sid), json.dumps(st))


def run(argv=None):
    """fails open: an error here never blocks a session"""
    try:
        main(argv)
    except Exception as e:
        if os.environ.get("CREWCALL_DEBUG"):
            try:
                C.append_line(C.path(".state", "errors.log"), f"{C.stamp()} {sys.argv[1:]} {type(e).__name__}: {e}")
            except OSError:
                pass


if __name__ == "__main__":
    run()
