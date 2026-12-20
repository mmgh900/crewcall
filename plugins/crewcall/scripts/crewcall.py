#!/usr/bin/env python3
"""Crewcall: know what your Claude Code sessions did, decided, and need from you.

  crewcall brief     what the crew did, decided and is waiting on you for, since you last asked
  crewcall init      set up the company (the /crewcall:setup skill asks the questions and runs this)
  crewcall join      put this session on the crew, or change its card
  crewcall map       who is here and who reports to whom
  crewcall post      one line for everyone, in the company channel
  crewcall log       one line in your work log
  crewcall retire    take someone off the crew
  crewcall meeting   start a live standup in your browser
  crewcall room      take part in the live standup (for sessions)
  crewcall voice     install or check the natural local voices (Apple silicon)
  crewcall demo      watch a pretend standup, no sessions needed
  crewcall doctor    check the setup
  crewcall install   give Codex or Gemini CLI the hooks (crewcall uninstall takes them out)
  crewcall instructions   the lines to add to AGENTS.md for any other coding agent

crewcall <command> --help shows the options."""
import argparse, json, os, re, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crewlib as C


def need_config():
    config = C.load_config()
    if not config:
        sys.exit(f"No company here yet ({C.path('config.json')} is missing). Run /crewcall:setup in Claude Code, or crewcall init --help.")
    return config


def need_card(name):
    card = C.find(name)
    if not card:
        sys.exit(f"Nobody called {name} is on the crew. crewcall map shows who is.")
    return card


def team_spec(text):
    """id[:Name[:topic, topic]]"""
    tid, _, rest = text.partition(":")
    name, _, topics = rest.partition(":")
    tid = tid.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", tid) or tid == "hub":
        sys.exit(f"'{tid}' can't be a team id: use lowercase letters, digits and dashes ('hub' is taken).")
    topics = [t.strip() for t in topics.split(",") if t.strip()]
    return {"id": tid, "name": name.strip() or tid.replace("-", " ").title(), "topics": topics or [tid.replace("-", " ")]}


def fill(name, config):
    values = {"OWNER": config["owner"]["name"], "COMPANY": config["company"], "HOME": C.HOME, "CLI": C.RUN,
              "TEAMS": "\n".join(f"| {t['name']} | `{t['id']}` | {', '.join(t['topics'])} |" for t in config["teams"])}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], C.read(os.path.join(C.TEMPLATES, name)))


def init(a):
    old = C.load_json(C.path("config.json"))
    if old and not a.force:
        sys.exit(f"A company is already set up in {C.HOME}. Edit config.json there, or pass --force to write a new config (your logs, board and cards stay).")
    folders = [os.path.abspath(os.path.expanduser(f)) for f in a.folder]
    for f in folders:
        if not os.path.isdir(f):
            sys.exit(f"{f} isn't a folder.")
        if os.path.realpath(f) == os.path.realpath(os.path.expanduser("~")):
            sys.exit("Your whole home folder would put every Claude Code session you open on the crew. Pick the folder your projects are in.")
    config = {"version": 1, "company": a.company, "owner": {"name": a.owner, "aliases": a.owner_alias}, "folders": folders,
              "teams": [team_spec(t) for t in a.team]}
    C.write(C.path("config.json"), json.dumps(C.merged(C.DEFAULTS, config), ensure_ascii=False, indent=2) + "\n")
    config = C.load_config()
    for d in ("crew", "logs", "meetings", "photos", ".state"):
        os.makedirs(C.path(d), exist_ok=True)
    for name in ("BOARD.md", "channel.md"):
        if not os.path.exists(C.path(name)):
            C.write(C.path(name), fill(name, config))
    C.write(C.path("HANDBOOK.md"), fill("HANDBOOK.md", config))
    for t in [{"id": "hub"}] + config["teams"]:
        p = C.path("teams", t["id"], "report.md")
        if not os.path.exists(p):
            C.write(p, fill("report.md", config))
    C.write_launcher()
    C.write(C.path("TEAM-MAP.md"), C.team_map(config))
    print(f"{a.company} is set up in {C.HOME}\n"
          f"Sessions under {', '.join(folders)} join when you ask them to (\"join the crew\"). Nothing changes anywhere else.\n"
          f"Command for later: {C.RUN}\n"
          f"To make a session the hub: {C.RUN} join --session <its id> --name <a short name> --team hub --role hub --task \"<a few words>\"\n"
          f"Catch up any time: {C.RUN} brief\n"
          f"Optional, to stop the permission prompts for this one command, allow: Bash({C.CLI}:*)")


def join(a):
    config = need_config()
    sid = C.safe_id(a.session)
    if not sid:
        sys.exit("That isn't a session id.")
    card = C.card_of(sid) or {"sessionId": sid, "joined": time.time()}
    people = C.cards()
    others = [c for c in people if c["sessionId"] != sid]
    if a.name:
        if not C.valid_name(a.name):
            sys.exit("A name is one word of letters, up to 24.")
        if a.name.casefold() == config["owner"]["name"].casefold() or C.find(a.name, others):
            sys.exit(f"{a.name} is taken. Pick another name. Here now: {', '.join(c['name'] for c in others) or 'nobody'}.")
        card["name"] = a.name[0].upper() + a.name[1:]
    if not card.get("name"):
        sys.exit("Say your name: --name <Name>")
    role = a.role or card.get("role") or "engineer"
    team = (a.team or ("hub" if role == "hub" else card.get("team")) or "").lower()
    known = ["hub"] + [t["id"] for t in config["teams"]]
    if team not in known:
        sys.exit(f"Say your team: --team {'|'.join(known)}")
    if (role == "hub") != (team == "hub"):
        sys.exit("Only the hub is on team hub, and the hub is on no other team.")
    boss = next((c for c in others if c.get("role") == "hub"), None) if role == "hub" else None
    if boss:
        sys.exit(f"{boss['name']} is already the hub. Join as a lead or an engineer, or retire them first.")
    if role == "lead":
        twin = next((c for c in others if c.get("role") == "lead" and c.get("team") == team), None)
        if twin:
            sys.exit(f"{twin['name']} already leads {C.team_name(config, team)}. Join as an engineer with --lead {twin['name']}.")
    lead = a.lead if a.lead is not None else card.get("lead") or ""
    if lead:
        found = C.find(lead, others)
        if not found:
            sys.exit(f"There is no {lead} to report to. Here now: {', '.join(c['name'] for c in others) or 'nobody'}.")
        if found in C.under(card["name"], people):
            sys.exit(f"{found['name']} reports to you, so you can't report to them.")
        lead = found["name"]
    elif role == "engineer":
        found = next((c for c in others if c.get("role") == "lead" and c.get("team") == team), None)
        lead = found["name"] if found else ""
    elif role == "lead":
        hub = C.hub_of(others)
        lead = hub["name"] if hub else ""
    card.update(role=role, team=team, lead=lead)
    for k in ("task", "emoji", "voice"):
        if getattr(a, k) is not None:
            card[k] = getattr(a, k).strip()
    if a.alias:
        card["aliases"] = a.alias
    if a.agent:
        if a.agent.lower() == "claude":
            card.pop("agent", None)
        else:
            card["agent"] = a.agent.lower()
    card["svg"] = C.face(card["name"], role)
    C.save_card(card)
    C.write(C.path("TEAM-MAP.md"), C.team_map(config))
    title = C.title_of(config, card)
    print(f"You are {title}\nSession title to use: {title}\nYou report to {card['lead'] or config['owner']['name']}. "
          f"Log with {C.RUN} log --as {card['name']} \"...\"; tell everyone something with {C.RUN} post --as {card['name']} \"...\". "
          f"The handbook is {C.path('HANDBOOK.md')}.")


def retire(a):
    config = need_config()
    card = need_card(a.name)
    os.remove(C.path("crew", f"{card['sessionId']}.json"))
    C.write(C.path("TEAM-MAP.md"), C.team_map(config))
    print(f"{card['name']} is off the crew. Their log stays in {C.log_path(card['name'])}.")


def show_map(a):
    print(C.team_map(need_config(), C.cards(active_only=not a.all)), end="")


def post(a):
    config = need_config()
    C.add_post(config, need_card(getattr(a, "as_")), " ".join(a.text))
    print("Posted.")


def log(a):
    need_config()
    C.add_log(need_card(getattr(a, "as_"))["name"], " ".join(a.text))
    print("Logged.")


def brief(a):
    import brief as B
    B.command(need_config(), a)


def meeting(a):
    need_config()
    import room_server
    room_server.main(a)


def demo(a):
    import demo_room
    demo_room.main(a)


def voice(a):
    import voices
    sys.exit(voices.command(a.action))


def agent_name(text):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,23}", text.lower()):
        raise argparse.ArgumentTypeError("one word, like codex or gemini")
    return text.lower()


def setup_agent(a):
    import install
    install.command_line(a)


def doctor(a):
    import voices
    ok = True

    def line(good, text, fix=""):
        nonlocal ok
        ok = ok and good
        print(f"{'ok ' if good else 'FIX'}  {text}" + (f"\n     {fix}" if fix and not good else ""))
    line(sys.version_info >= (3, 9), f"Python {sys.version.split()[0]}", "Crewcall needs Python 3.9 or newer as python3.")
    raw = C.path("config.json")
    config = C.load_config()
    line(bool(config), f"company config ({raw})", "It isn't valid JSON." if os.path.exists(raw) else "Run /crewcall:setup in Claude Code.")
    if config:
        line(bool(config["folders"]), f"folders: {', '.join(config['folders']) or 'none'}", "Add a folder to \"folders\" in config.json, or no session can join.")
        for f in config["folders"]:
            if not os.path.isdir(os.path.expanduser(f)):
                line(False, f"folder {f}", "It doesn't exist.")
        people = C.cards()
        line(True, f"{len(people)} on the crew" + (f", hub {C.hub_of(people)['name']}" if C.hub_of(people) else ", no hub yet"))
        others = sorted({c["agent"] for c in people if c.get("agent")})
        if others:
            print("--   also on the crew: sessions in " + ", ".join(others))
        line(os.path.exists(C.CLI), f"command {C.RUN}", "Start a Claude Code session in one of the folders; it writes the command.")
    print("--   " + voices.describe())
    print("--   ffmpeg " + ("found: meetings can be recorded" if shutil.which("ffmpeg") else "not found: only needed to record meetings"))
    m = C.live_meeting()
    print("--   " + (f"a standup is live at http://127.0.0.1:{m['port']}/" if m else "no standup is live"))
    sys.exit(0 if ok else 1)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "hook":  # before argparse: a usage error would exit 2, which some agents read as "keep going"
        import hook
        return hook.run(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "room":
        import room_client
        return room_client.main(sys.argv[2:])
    ap = argparse.ArgumentParser(prog="crewcall", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", metavar="command")

    p = sub.add_parser("brief", help="what the crew did, decided and needs from you, since you last asked")
    p.add_argument("--since", help="2h, 3d, today, yesterday or 2026-12-19 instead of since your last brief")
    p.add_argument("--all", action="store_true", help="everything on file")
    p.add_argument("--team", help="one team, in full")
    p.add_argument("--keep", action="store_true", help="don't move your last-seen mark")
    p.add_argument("--json", action="store_true", help="print the brief as JSON")
    p.set_defaults(run=brief)

    p = sub.add_parser("init", help="set up the company")
    p.add_argument("--owner", required=True, help="what sessions call you")
    p.add_argument("--owner-alias", action="append", default=[], help="another spelling of your name (repeatable)")
    p.add_argument("--company", default="My company")
    p.add_argument("--folder", action="append", required=True, help="sessions working under this folder may join the crew (repeatable)")
    p.add_argument("--team", action="append", default=[], required=True, help="id:Name:topic, topic  for example  web:Web:frontend, css (repeatable)")
    p.add_argument("--force", action="store_true", help="replace an existing config")
    p.set_defaults(run=init)

    p = sub.add_parser("join", help="join the crew or change your card")
    p.add_argument("--session", required=True)
    p.add_argument("--name")
    p.add_argument("--team")
    p.add_argument("--role", choices=C.ROLES)
    p.add_argument("--lead")
    p.add_argument("--task", help="what you work on, a few words")
    p.add_argument("--emoji")
    p.add_argument("--voice", help="a voice for meetings; picked for you when left out")
    p.add_argument("--alias", action="append", default=[], help="another spelling people may use for you (repeatable)")
    p.add_argument("--agent", type=agent_name, help="the coding agent this session runs in, when it isn't Claude Code: codex, gemini, cursor, ...")
    p.set_defaults(run=join)

    p = sub.add_parser("retire", help="take someone off the crew")
    p.add_argument("name")
    p.set_defaults(run=retire)

    p = sub.add_parser("map", help="who is here")
    p.add_argument("--all", action="store_true", help="also people not seen for a week")
    p.set_defaults(run=show_map)

    for name, run, text in (("post", post, "one line for everyone"), ("log", log, "one line in your work log")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--as", dest="as_", required=True, metavar="NAME")
        p.add_argument("text", nargs="+")
        p.set_defaults(run=run)

    p = sub.add_parser("meeting", help="start a live standup")
    p.add_argument("action", choices=["start"], nargs="?", default="start")
    p.add_argument("--invite", default="leads", help="leads (the hub and every lead), all, or names: Ada,Grace")
    p.add_argument("--voice", choices=["auto", "natural", "system", "browser", "off"], help="override the config")
    p.add_argument("--record", action="store_true", default=None, help="keep the audio next to the minutes (needs ffmpeg)")
    p.add_argument("--port", type=int)
    p.add_argument("--no-browser", action="store_true", help="print the link instead of opening it")
    p.set_defaults(run=meeting)

    sub.add_parser("room", help="take part in the live standup (crewcall room --help)")

    p = sub.add_parser("voice", help="natural local voices (Apple silicon)")
    p.add_argument("action", choices=["install", "check"])
    p.set_defaults(run=voice)

    p = sub.add_parser("demo", help="watch a pretend standup")
    p.add_argument("--voice", choices=["auto", "natural", "system", "browser", "off"], default="auto")
    p.add_argument("--port", type=int, default=47640)
    p.add_argument("--no-browser", action="store_true")
    p.set_defaults(run=demo)

    sub.add_parser("doctor", help="check the setup").set_defaults(run=doctor)

    for name, text in (("install", "give Codex or Gemini CLI Crewcall's hooks and instructions"), ("uninstall", "take them out again")):
        p = sub.add_parser(name, help=text)
        p.add_argument("agent", choices=["codex", "gemini"])
        p.set_defaults(run=setup_agent, action=name)
    p = sub.add_parser("instructions", help="print the Crewcall section for AGENTS.md or another agent's instructions file")
    p.add_argument("--agent", type=agent_name, help="put --agent <name> in the join command it shows")
    p.set_defaults(run=setup_agent, action="instructions")

    a = ap.parse_args()
    if not a.command:
        ap.print_help()
        return
    a.run(a)


if __name__ == "__main__":
    main()
