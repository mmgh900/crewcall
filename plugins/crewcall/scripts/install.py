"""crewcall install codex|gemini: give another coding agent Crewcall's hooks and a few lines of instructions.

Claude Code gets both from the plugin. Codex and Gemini CLI read hooks from a JSON file in their home folder and
instructions from a Markdown file next to it, so this merges Crewcall's part into each and leaves the rest alone.
Every hook runs ~/.crewcall/crewcall, which follows plugin updates, so the command never changes once it is written.
`crewcall uninstall <agent>` takes Crewcall's part out again. docs/design/other-agents.md explains the choices."""
import json, os, re, shlex, shutil

import crewlib as C

START, END = "<!-- crewcall:start -->", "<!-- crewcall:end -->"


def home(agent):
    if agent == "codex":
        return os.path.expanduser(os.environ.get("CODEX_HOME") or "~/.codex")
    return os.path.expanduser("~/.gemini")


# where each agent keeps its hooks and its instructions, and which of its events run which Crewcall hook
TARGETS = {
    "codex": {"hooks": "hooks.json", "notes": "AGENTS.md", "override": "AGENTS.override.md", "seconds": 1,
              "events": [("SessionStart", None, "session-start"), ("UserPromptSubmit", None, "prompt"), ("SubagentStart", None, "subagent-start"),
                         ("PostToolUse", "Bash", "after-bash"), ("Stop", None, "stop")]},
    "gemini": {"hooks": "settings.json", "notes": "GEMINI.md", "override": None, "seconds": 1000,
               "events": [("SessionStart", None, "session-start"), ("BeforeAgent", None, "prompt"),
                          ("AfterTool", "run_shell_command", "after-bash"), ("AfterAgent", None, "stop")]},
}


def command(agent, event):
    # always exit 0: if the launcher's target is gone, python3 exits 2, which Codex and Gemini read as "keep going"
    return f"{shlex.quote(C.CLI)} hook {event} --agent {agent} || true"


def ours(entry):
    """a hook group Crewcall wrote: every command in it is `.../crewcall hook <event> --agent <name>`"""
    hooks = entry.get("hooks") if isinstance(entry, dict) else None
    return bool(hooks) and all(isinstance(h, dict) and re.search(r"crewcall'? hook [a-z-]+ --agent \w+(?: \|\| true)?$", str(h.get("command", ""))) for h in hooks)


def instructions(agent=None):
    """the lines an agent's instructions file gets; agents without hooks follow them by hand"""
    config = C.load_config() or {}
    owner = (config.get("owner") or {}).get("name") or "The person who uses this computer"
    folders = ", ".join(config.get("folders") or []) or "the folders set in ~/.crewcall/config.json"
    tag = f" --agent {agent}" if agent else ""
    run = C.RUN
    return f"""## Crewcall

{owner} keeps a crew of coding agent sessions with Crewcall. Its files are in {C.HOME}. This applies only to sessions working under {folders}; anywhere else, ignore this section.

- Join only when {owner} asks you to ("join the crew", "you lead web"). If a hook gave you the join command, use that. Otherwise run `{run} join --session <a short id for this session that stays the same>{tag} --name <one first name nobody has> --team <team> --role <lead|engineer>`. `{run} map` shows who is there and which teams exist.
- Once you are on the crew, the hooks write a line in your work log after a long turn. If no hook is set up for you, add the line yourself when you finish something: `{run} log --as <Name> "<what you did, the outcome, a link or path>"`.
- If you find something other teams can use, run `{run} post --as <Name> "<the useful thing>"`.
- `{run} brief` shows what the crew did, decided and is waiting on {owner} for.
- During a live standup, post your update in writing with `{run} room update --as <Name> "<headline>\\n- <detail>"`. If a hook tells you to run `{run} room wait --as <Name>`, do that and follow what it prints.
- How the company works: {C.path("HANDBOOK.md")}.
"""


def with_block(text, block):
    """text with Crewcall's marked block replaced, added, or (block None) taken out"""
    pattern = re.compile(r"\n*" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)
    rest = pattern.sub("\n", text).strip("\n")
    if block is None:
        return rest + "\n" if rest else ""
    return (rest + "\n\n" if rest else "") + f"{START}\n{block.strip()}\n{END}\n"


def load(p):
    if not os.path.exists(p):
        return {}
    try:
        data = json.loads(C.read(p) or "{}")
    except ValueError:
        raise SystemExit(f"{p} isn't plain JSON, so Crewcall won't touch it. Fix it or add the hooks by hand (crewcall install --help).")
    if not isinstance(data, dict):
        raise SystemExit(f"{p} doesn't hold a JSON object, so Crewcall won't touch it.")
    return data


def backup(p):
    if os.path.exists(p) and not os.path.exists(p + ".before-crewcall"):
        shutil.copy2(p, p + ".before-crewcall")


def set_hooks(agent, add):
    t, where = TARGETS[agent], home(agent)
    p = os.path.join(where, t["hooks"])
    if not add and not os.path.exists(p):
        return p
    data = load(p)
    hooks = data.get("hooks")
    if hooks is not None and not isinstance(hooks, dict):
        raise SystemExit(f"\"hooks\" in {p} isn't an object, so Crewcall won't touch it.")
    hooks = dict(hooks or {})
    for event, matcher, mine in t["events"]:
        groups = [g for g in hooks.get(event) or [] if not ours(g)]
        if add:
            group = {"hooks": [{"type": "command", "command": command(agent, mine), "timeout": 10 * t["seconds"]}]}
            if matcher:
                group = {"matcher": matcher, **group}
            groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if hooks:
        data["hooks"] = hooks
    else:
        data.pop("hooks", None)
    backup(p)
    C.write(p, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return p


def set_notes(agent, add):
    t, where = TARGETS[agent], home(agent)
    p = os.path.join(where, t["notes"])
    old = C.read(p)
    new = with_block(old, instructions(agent) if add else None)
    if new != old and (old or new) and (add or os.path.exists(p)):
        backup(p)
        C.write(p, new)
    return p


def install(agent):
    C.write_launcher()
    hooks, notes = set_hooks(agent, True), set_notes(agent, True)
    name = {"codex": "Codex", "gemini": "Gemini CLI"}[agent]
    print(f"Crewcall is set up for {name}.\n  hooks: {hooks}\n  instructions: {notes}")
    override = TARGETS[agent]["override"]
    if override and C.read(os.path.join(home(agent), override)).strip():
        print(f"  Note: {os.path.join(home(agent), override)} is there and Codex reads it instead of AGENTS.md. Copy the Crewcall section into it: crewcall instructions --agent codex")
    if agent == "codex":
        print("Codex runs new hooks only after you trust them: start codex, type /hooks and trust the five Crewcall hooks.\n"
              f"Codex's workspace-write sandbox keeps a session's own commands out of {C.HOME} and off the network, so joining, logging by hand and\n"
              f"standups ask for approval each time. To allow them, add {C.HOME} to sandbox_workspace_write.writable_roots in config.toml, and\n"
              "network_access = true for standups. Crewcall doesn't change your sandbox for you. The hooks themselves aren't affected.")
    if not C.load_config():
        print("No company is set up yet. Run /crewcall:setup in Claude Code, or crewcall init --help.")
    print(f"A {name} session joins when you ask it to (\"join the crew\"). Live standups can't wake an idle {name} session: send it any message.")


def uninstall(agent):
    hooks, notes = set_hooks(agent, False), set_notes(agent, False)
    print(f"Crewcall's hooks are out of {hooks} and its section is out of {notes}. Everything else in them stays.")


def command_line(a):
    if a.action == "instructions":
        print(instructions(a.agent), end="")
    elif a.action == "install":
        install(a.agent)
    else:
        uninstall(a.agent)
