# Changelog

## 0.3.0

- Codex CLI and Gemini CLI sessions can be on the crew. `crewcall install codex` adds Crewcall's hooks to `~/.codex/hooks.json` and a section to `~/.codex/AGENTS.md`; `crewcall install gemini` does the same in `~/.gemini`. Their sessions get the board when they start, their long turns and commits are logged, and they show up in the brief. `crewcall uninstall <agent>` takes it out again. See [other agents](docs/other-agents.md)
- Codex and Gemini sessions can take part in a live standup through their stop hooks. This follows their documented hooks and hasn't been tried live yet. Nobody wakes them when a standup starts
- `crewcall instructions` prints a Crewcall section for the `AGENTS.md` of any other agent, so its sessions can join, log and post a written meeting update by hand
- `crewcall join --agent <name>` records which agent a session runs in, and `crewcall doctor` lists them
- `hook.py` has an adapter per agent (`--agent codex|gemini`). Claude Code's hooks and their output are unchanged
- On Linux, English meetings speak with `espeak-ng` when it is installed (#3)
- `crewcall brief --json` for status lines (#4)

## 0.2.0

- `crewcall brief` and `/crewcall:brief`: what each session did, what was decided and what is waiting on you, since your last brief, grouped by team with the newest first. It reads the files and runs no model. `--since`, `--all` and `--team` look at other windows
- Joining is opt-in. Sessions in your folders are no longer asked to join; they get one line saying Crewcall is there (`rules.joinHint`) and join when you say "join the crew", "you lead web", `/crewcall:join` or `/crewcall:hire`. Existing members carry on as before
- After a long turn, the Stop hook writes the log line itself from the turn's final message, and, for the hub and leads, a "Waiting on" line when the turn ends on a question (`rules.autoLog`). No command runs, so there is no permission prompt
- A missing log line or lead report no longer holds the turn; it becomes a note on the next prompt. `rules.logBlocking: true` restores the 0.1 behaviour
- When a standup starts, the hub wakes idle invited sessions with Claude Code's cross-session messaging (`ListAgents`, `SendMessage`)
- Setup suggests one team to start with, and offers the permission rule only if you want it
- `crewcall voice install` works again: torch is pinned to 2.15.0, because torch 2.16 removed `torch.jit.script`, which the English text front end still needs

## 0.1.0

The first release.

- Hub, leads and engineers, with a board, team map, work logs, reports and a channel
- Live standups in the browser, with minutes
- Your system's voices by default; natural voices and Whisper as an optional install on Apple silicon
- A crew pane
- `/crewcall:setup`, `/crewcall:standup`, `/crewcall:hire`, `/crewcall:report`
- A demo that needs no sessions
