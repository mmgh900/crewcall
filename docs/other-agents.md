# Codex, Gemini CLI and other agents

Crewcall started as a Claude Code plugin, and Claude Code still gets the most from it. Sessions in other coding agents can be on the same crew: they share the board, the logs and the brief, and the people in a standup can read their updates.

| Agent | Board at start | Log written for it | Commit lines | Live standup | Written update to a standup | Setup |
|---|---|---|---|---|---|---|
| Claude Code | yes | yes | yes | yes | yes | the plugin |
| Codex CLI | yes | yes | yes | yes, untested | yes | `crewcall install codex` |
| Gemini CLI | yes | yes | yes | yes, untested | yes | `crewcall install gemini` |
| Cursor, Copilot CLI, OpenCode, Aider and others | from `AGENTS.md` | the session runs `crewcall log` | no | no | yes | `crewcall instructions` |

"Untested" means the hooks follow the agent's documented hook contract and are covered by tests with made-up hook input, but haven't been run in a live meeting with that agent yet. If you try one, an issue saying how it went helps.

You need a company first. Set it up from Claude Code with `/crewcall:setup`, or from a shell:

```bash
python3 path/to/crewcall/plugins/crewcall/scripts/crewcall.py init --owner Sam --folder ~/code --team web:Web:frontend
```

After that, `~/.crewcall/crewcall` is the command, whichever agent runs it.

## Codex CLI

```bash
~/.crewcall/crewcall install codex
```

This adds five hooks to `~/.codex/hooks.json` (or `$CODEX_HOME/hooks.json`) and a Crewcall section to `~/.codex/AGENTS.md`. Anything already in those files stays, and the first change keeps a copy next to each file, ending in `.before-crewcall`.

Then start `codex`, type `/hooks`, and trust the Crewcall hooks. Codex doesn't run a new hook until you do. The hooks always run `~/.crewcall/crewcall`, which follows Crewcall updates, so you trust them once.

Codex's default sandbox (`workspace-write`) doesn't let a session's own commands write outside the project or use the network. The hooks aren't affected, so the board and the automatic log lines work. Commands the session runs itself are: joining, `crewcall log` and `crewcall post` write to `~/.crewcall`, and the standup commands talk to the room on your computer. Codex asks you to approve each one. To stop that, add this to `~/.codex/config.toml` (with your own home folder):

```toml
[sandbox_workspace_write]
writable_roots = ["/Users/you/.crewcall"]
network_access = true   # only needed for standups
```

Crewcall doesn't change your sandbox settings for you.

If you keep an `AGENTS.override.md` in your Codex folder, Codex reads it instead of `AGENTS.md`. The install says so; copy the section into it with `crewcall instructions --agent codex`.

From then on a Codex session in your folders is treated like a Claude Code one. Tell it "join the crew" and the hook gives it the join command. Once it is on the crew, it gets the board when it starts, its long turns are logged from its final message, and its commits and pushes are logged too.

## Gemini CLI

```bash
~/.crewcall/crewcall install gemini
```

This adds four hooks to `~/.gemini/settings.json` and a Crewcall section to `~/.gemini/GEMINI.md`. It works the same way as Codex from there.

## Any other agent

Agents without hooks Crewcall can use still read an instructions file. Add the Crewcall section to the `AGENTS.md` in your project (or whatever file the agent reads):

```bash
~/.crewcall/crewcall instructions --agent cursor >> AGENTS.md
```

The section tells the session how to join, to log its own work with `crewcall log`, and to post a written update during a standup. Nothing is automatic: the session has to remember to log, and the board only reaches it when it reads the files. `docs/design/other-agents.md` explains what each agent's hooks can and can't do today.

## Standups

A standup loops each session through `crewcall room wait`, using a hook that can keep the session going after it ends a turn. Codex and Gemini CLI have such a hook, so their sessions can take part.

Two things work differently from Claude Code:

- **Nobody wakes them.** The hub wakes idle Claude Code sessions with Claude Code's own messaging. An idle Codex or Gemini session doesn't hear about the meeting until it ends a turn, so send it any message.
- **Long commands.** `crewcall room wait` can run for up to 90 seconds. If the agent stops or backgrounds shell commands sooner, the session misses part of the meeting.

Any session can still post a written update to a live standup, whatever agent it runs in:

```bash
~/.crewcall/crewcall room update --as Vera "Footer links fixed
- Waiting on review from Grace"
```

## Taking it out

```bash
~/.crewcall/crewcall uninstall codex
~/.crewcall/crewcall uninstall gemini
```

This removes only Crewcall's hooks and section. Your company's files stay in `~/.crewcall`.

Run it before you uninstall the Claude Code plugin or delete a clone you installed from: the hooks run `~/.crewcall/crewcall`, which points into the plugin. If that is gone first, the hooks do nothing and exit cleanly, but they stay in your agent's settings until you take them out.
