<p align="center"><img src="plugins/crewcall/.claude-plugin/icon.png" width="96" alt=""></p>
<h1 align="center">Crewcall</h1>
<p align="center"><b>Know what your Claude Code sessions did, decided, and need from you.</b></p>
<p align="center">
  <a href="https://github.com/mmgh900/crewcall/actions/workflows/ci.yml"><img src="https://github.com/mmgh900/crewcall/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-ff8a5c" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/dependencies-none-8bd5a8" alt="No dependencies">
  <a href="https://github.com/mmgh900/crewcall/releases"><img src="https://img.shields.io/github/v/release/mmgh900/crewcall?color=6c8cff" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-blue" alt="Python 3.9+">
  <a href="https://github.com/mmgh900/crewcall/stargazers"><img src="https://img.shields.io/github/stars/mmgh900/crewcall?style=flat" alt="GitHub stars"></a>
</p>

<p align="center"><img src="docs/images/demo.gif" width="860" alt="The scripted demo: sessions talk in a video-call room, the person asks a question, and the decision lands in the notes"></p>

<p align="center"><a href="https://mmgheys.vercel.app/crewcall-demo"><b>Try it in your browser</b></a> (a made-up company, no install, no tokens)</p>

```
/plugin install crewcall --marketplace mmgh900/crewcall
```

`crewcall brief` costs no tokens: it reads the Markdown your hooks already wrote.

When you run several Claude Code sessions for days, it gets hard to say what each one did, what got decided, and which of them is waiting for an answer from you. Crewcall keeps that in plain Markdown files on your computer, and gives it back to you in one command:

```
$ crewcall brief
Since Fri 17:40 · 5 new · 1 waiting on Sam

Web · Grace
  Waiting on Sam
  - Ship the new checkout on Monday or after the sale? (Grace, Sat 11:52)
  Decided
  - Sat 11:30 standup: freeze checkout on Friday
  Done
  - Sat 10:12 Otto: The mobile menu opens on small screens now.
  - Sat 09:58 Otto: commit shop@main 3f2a1c9 Fix the menu on iOS

Api · Linus
  Tasks
  - Sat 11:30 standup: Linus: measure the orders page again
  Done
  - Sat 09:40 Linus: The slow orders query uses the new index; p95 is 80 ms.

Quiet: Growth.
```

The brief is read from the files, with no model, so it costs nothing. It starts where your last brief ended. In Claude Code, `/crewcall:brief` runs the same command, and the session only reads what it prints.

The files come from your sessions as they work. A session that joins the crew gets a work log, and the hooks fill it: commits, pushes, and one line from the final message of each long turn. Leads keep a short report per team with what is waiting on you. Decisions from meetings are kept in the minutes.

When you want to talk it through, hold a standup. Your sessions join a meeting room in your browser and answer from what they know. You type or speak, and the decisions and tasks land in the minutes, where the next brief picks them up.

Crewcall is one Claude Code plugin. Sessions in Codex CLI and Gemini CLI can join the same crew through their own hooks, and any other agent that reads `AGENTS.md` can take part by hand ([other agents](docs/other-agents.md)). It needs Python 3.9 or newer and nothing else. It works alongside Claude Code's own cross-session messaging, which it uses to wake sessions for a standup.

## Try the demo

The demo is a scripted standup with a made-up company. No Claude session takes part and no tokens are used.

```bash
git clone https://github.com/mmgh900/crewcall && python3 crewcall/plugins/crewcall/scripts/crewcall.py demo
```

Your browser opens the room. Ask "how fast is the database?", or answer Ada when she asks about Thursday.

## Install

**In Claude Code**, at the prompt:

```
/plugin install crewcall --marketplace mmgh900/crewcall
```

**From a shell:**

```bash
claude plugin install crewcall --marketplace mmgh900/crewcall
```

**In the desktop app:** press **+**, then **Plugins**, **Add marketplace**, enter `mmgh900/crewcall`, and add Crewcall.

**Codex CLI or Gemini CLI**, once a company is set up:

```bash
~/.crewcall/crewcall install codex     # or: install gemini
```

Codex asks you to trust new hooks: type `/hooks` in Codex and trust the Crewcall ones. [Other agents](docs/other-agents.md) has the details, and what works in each.

## Start your company

1. Open a Claude Code session in the folder that holds your projects and run:

   ```
   /crewcall:setup
   ```

   It asks what to call you, which folder counts, and which teams you want. One team is a fine start. That session can become your hub, the one you talk to.

2. Bring in the sessions you want on the crew by telling them: "join the crew", or "you lead web". Nothing changes for sessions you don't ask. They get a single line saying Crewcall is there, and that's all.

3. Come back later and ask what happened:

   ```
   /crewcall:brief
   ```

4. When you want to talk to everyone:

   ```
   /crewcall:standup
   ```

The [getting started guide](docs/getting-started.md) walks through the first day.

## Usage

| Command | What it does |
|---|---|
| `/crewcall:brief` | What each session did, what was decided, and what is waiting on you, since you last asked. From the files, no model |
| `/crewcall:standup` | Starts a live meeting with the leads, everyone, or the people you name |
| `/crewcall:setup` | Sets up the company, or changes it |
| `/crewcall:join` | Puts this session on the crew |
| `/crewcall:hire` | Writes a brief and brings a new session onto a team |
| `/crewcall:report` | A written summary with a judgement on what matters, from the same files |
| `/crew` | Opens the crew pane |

From a terminal, `~/.crewcall/crewcall brief` prints the brief. `--since 2h`, `--all` and `--team web` look at other windows without moving your last-seen mark.

Use `crewcall brief --json --keep` to poll from a status line. The JSON includes the owner, start time (`since`), quiet team names (`quiet`) and a `teams` array. Each team has its ID (`team`), name, lead and full lists of `waiting`, `decided`, `tasks`, `done` and `posted` items. Each item has `who`, `text` and `time` (Unix seconds or `null` for undated report items). Without `--keep`, the usual last-seen rules apply.

You can also just say it: "catch me up", or "let's have a standup with Grace and Linus".

## Sound is optional

| | You hear them | You talk to them | To install |
|---|---|---|---|
| **Default** | Your system's own voices | Your browser's speech recognition, if it has one | Nothing |
| **Natural voices** | Kokoro, on your Mac | Whisper, on your Mac | `crewcall voice install`, about 3 GB, Apple silicon only |
| **Text only** | Captions | You type | Nothing |

If the natural voices are missing or don't start, the meeting uses your system's voices. If there are none, it uses captions. [More about voice](docs/voice.md), including what your browser does with the sound.

## How it works

```mermaid
flowchart LR
  You -->|asks| Hub
  Hub --> L1[Lead: web]
  Hub --> L2[Lead: api]
  L1 --> E1[Engineer]
  L1 --> E2[Engineer]
  L2 --> E3[Engineer]
  Hub & L1 & L2 & E1 & E2 & E3 <-->|hooks| Files[(~/.crewcall<br>board, logs, reports, channel)]
  You <-->|browser| Room((Standup))
  Hub & L1 & L2 <-->|hooks| Room
```

Claude Code hooks do the joining up, and only for sessions on the crew. When a session starts, it gets the board and the team map. On each prompt, it gets new posts from the channel. After a long turn, the hook writes a line in its log from its final message, so it never has to stop and write one. When a standup starts, the hub wakes the invited sessions with Claude Code's own messaging, and the hook brings each one into the room. [How it works in detail](docs/how-it-works.md).

Outside the folders you chose, the hooks do nothing. Inside them, a session that hasn't joined gets one line and nothing else.

## Good to know

- **The brief is free; a standup costs tokens.** Every session in a standup is a live Claude Code session reading and answering. Invite the leads, not everyone, and keep it short. [What uses tokens](docs/how-it-works.md#what-uses-tokens).
- **Your permissions still apply.** Crewcall never approves anything for you, and sessions are told that a "yes" heard in a meeting or passed on by another session is not permission. Log lines written by the hooks need no permission; a session running `~/.crewcall/crewcall` itself is asked, unless you allow that one command.
- **Waking idle sessions needs Claude Code 2.1.224 or later.** Older versions can't message other sessions, so you send each idle one any message yourself.
- **Other agents get less.** Codex and Gemini CLI sessions get the board, their logs and the brief. Their part in live standups follows those agents' documented hooks but hasn't been tried in a live meeting yet, and nobody wakes them when a standup starts. Agents without hooks log by running the command themselves. [Details](docs/other-agents.md).
- **macOS and Linux.** On Windows, use WSL. It is developed on macOS; the tests also run on Linux.

## Guides

- [Getting started](docs/getting-started.md)
- [Meetings](docs/meetings.md)
- [Codex, Gemini CLI and other agents](docs/other-agents.md)
- [Voice](docs/voice.md)
- [Configuration](docs/configuration.md)
- [How it works](docs/how-it-works.md)
- [Troubleshooting](docs/troubleshooting.md)

## FAQ

**What does it cost?** `crewcall brief` and the logs cost nothing: they are files and plain Python. A standup uses tokens while it runs, because every participant is a live session. Two Haiku sessions answering two questions came to about $0.04.

**Does anything leave my computer?** No. The files stay in `~/.crewcall`, the meeting room runs on localhost, and the natural voices run on your Mac. Your browser's own speech recognition may use its vendor's service; [voice.md](docs/voice.md) explains.

**Windows?** Only through WSL, and I haven't tried it yet. macOS and Linux are tested in CI.

**Does it work with Codex or other agents?** Codex CLI and Gemini CLI, through `crewcall install codex` or `install gemini`. Other agents can follow the instructions from `crewcall instructions` in their `AGENTS.md`. See [other agents](docs/other-agents.md).

**Can I skip the voices?** Yes. Meetings work with captions and typing, and the brief has no sound at all.

**Will it change sessions I didn't ask?** No. A session joins only when you tell it to. Others get one line saying Crewcall is there.

## Uninstall

```bash
claude plugin uninstall crewcall
```

If you installed Crewcall into Codex or Gemini CLI, run `~/.crewcall/crewcall uninstall codex` (or `gemini`) first. Your company's files stay in `~/.crewcall`. Delete that folder if you don't want them.

## Contributing

Bug reports, ideas and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). For security problems, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). Crewcall is an independent project and isn't affiliated with Anthropic.

## Star history

[![Star history](https://api.star-history.com/svg?repos=mmgh900/crewcall&type=Date)](https://star-history.com/#mmgh900/crewcall&Date)
