# Crewcall with other coding agents

Checked 20 December 2026 against each tool's own documentation. Where a page could not confirm something, the table says so. None of the agents below was run live with a model for this note; Crewcall is built to their documented hook contracts.

Crewcall needs four things from an agent. The first two are enough for the brief.

1. **Context at session start.** The board and the team map for members, one hint line for everyone else.
2. **An after-turn hook that sees the final message.** That is how a work log line gets written without the session running a command.
3. **A stable session id.** A crew card is keyed by it.
4. **A way to keep the agent going after it ends a turn.** Live standups loop a session through `crewcall room wait` this way. Without it, a session can still post a written update to a meeting with `crewcall room update`, but it can't take part in the conversation.

Anything that can run a shell command can use the CLI directly: `crewcall join`, `crewcall log`, `crewcall post`, `crewcall brief`. So every agent here gets the basics through an instructions file and the CLI. The hooks are what make it automatic.

## OpenAI Codex CLI

Sources: [hooks](https://learn.chatgpt.com/docs/hooks), [AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) (the old `developers.openai.com/codex/...` links redirect there).

| Need | What Codex has |
|---|---|
| Context at start | `AGENTS.md`: global `$CODEX_HOME/AGENTS.md` (an `AGENTS.override.md` next to it wins), then one file per folder from the project root down to the cwd, 32 KiB in total by default. A `SessionStart` hook can print plain text or `hookSpecificOutput.additionalContext`. |
| After-turn hook | `Stop`, with `last_assistant_message` (may be null), `stop_hook_active`, `turn_id`. `UserPromptSubmit` has `prompt`; `PostToolUse` matches shell commands as `Bash` with `tool_input.command`. |
| Session id | `session_id` on every event. Subagent hooks get the parent's id. |
| Block or loop | Yes. `Stop` returning `{"decision": "block", "reason": "..."}` continues with `reason` as the next prompt. No cap on consecutive continuations is documented. |
| Config | `$CODEX_HOME/hooks.json` (default `~/.codex/hooks.json`), `.codex/hooks.json` in a trusted project, or `[hooks]` in `config.toml`. Same JSON shape as Claude Code. Timeouts in seconds. |
| Catch | Hooks that aren't managed by an admin must be trusted in `/hooks` before they run. Trust is recorded against the hook's hash, so a changed command needs trusting again. Plain stdout is ignored on `PostToolUse` and invalid on `Stop`. |

Codex's hook contract is close to Claude Code's: same event names, same field names, same `decision: block`. Codex plugins can also bundle `hooks/hooks.json` and get `CLAUDE_PLUGIN_ROOT`, which could one day let the Crewcall plugin install into Codex as it is. That route wasn't checked further.

## Google Gemini CLI

Sources: [hooks reference](https://geminicli.com/docs/hooks/reference/) (says last updated 9 December 2026), [GEMINI.md](https://geminicli.com/docs/cli/gemini-md/), [extensions](https://geminicli.com/docs/extensions/reference/). The site carries a banner about a successor product for some account types; this note covers Gemini CLI only.

| Need | What Gemini CLI has |
|---|---|
| Context at start | `GEMINI.md`, global `~/.gemini/GEMINI.md` and then per folder. `AGENTS.md` only if `context.fileName` lists it. A `SessionStart` hook can return `hookSpecificOutput.additionalContext`. |
| After-turn hook | `AfterAgent`, with `prompt`, `prompt_response` (the final text) and `stop_hook_active`. `BeforeAgent` has `prompt`; `AfterTool` has `tool_name` and `tool_input`. |
| Session id | `session_id`, also `GEMINI_SESSION_ID` in the environment. |
| Block or loop | Yes. `AfterAgent` returning `{"decision": "deny", "reason": "..."}` (`block` is an alias) sends `reason` back as a new prompt. No cap is documented. |
| Config | `hooks` in `~/.gemini/settings.json` or the project's `.gemini/settings.json`. Timeouts in milliseconds. |
| Catch | stdout must be JSON and nothing else. The shell tool's name for `AfterTool` (`run_shell_command`) and its `tool_input.command` field are shown as examples, not stated. Whether `AfterTool` accepts `additionalContext` wasn't confirmed. Crewcall answers `AfterAgent` with `"deny"`, the documented value. |

## Cursor

Sources: `cursor.com/docs/hooks` and `cursor.com/docs/rules`, which redirected on 20 December 2026 to pages on another domain that still describe `.cursor/` paths and `cursor_version`. Treat the details as less certain than the two above.

| Need | What Cursor has |
|---|---|
| Context at start | `AGENTS.md` and `.cursor/rules/*.mdc`. A `sessionStart` hook can return `additional_context`, but the agent doesn't wait for it. |
| After-turn hook | `afterAgentResponse` gets the final `text` and can't answer. `stop` gets `status` and `loop_count`, not the text. |
| Session id | `conversation_id` on most events, `session_id` on `sessionStart`. |
| Block or loop | Yes. `stop` returning `{"followup_message": "..."}` sends it as the next user message, up to `loop_limit` times (5 by default). |
| Config | `.cursor/hooks.json` or `~/.cursor/hooks.json`, `{"version": 1, "hooks": {...}}`. |
| Catch | Two hooks per turn (text from one, loop from the other), and whether the `cursor-agent` CLI runs hooks wasn't confirmed. |

## GitHub Copilot CLI

Source: [hooks configuration](https://docs.github.com/en/copilot/reference/hooks-configuration), [custom instructions](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions).

| Need | What Copilot CLI has |
|---|---|
| Context at start | Reads `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md`. A `sessionStart` hook can return `additionalContext`. |
| After-turn hook | `agentStop`, with `transcriptPath` and `stop_hook_active`. The final message isn't in the payload; it has to be read from the transcript, whose format isn't documented. |
| Session id | `sessionId` (camel case). |
| Block or loop | Yes. `{"decision": "block", "reason": "..."}`; the CLI ends the turn after 8 blocks in a row. |
| Config | `.github/hooks/*.json` or `~/.copilot/hooks/`, `{"version": 1, "hooks": {...}}`. |

## OpenCode

Sources: [rules](https://opencode.ai/docs/rules/), [plugins](https://opencode.ai/docs/plugins/).

| Need | What OpenCode has |
|---|---|
| Context at start | `AGENTS.md` (falls back to `CLAUDE.md`), plus `instructions` in the config. |
| After-turn hook | JavaScript or TypeScript plugins with session events. No documented hook hands over the final message. |
| Session id | `sessionID`. |
| Block or loop | A plugin can send a prompt with `ctx.session.prompt(...)`, so a loop is possible in code. |
| Catch | It needs a plugin written in TypeScript, and the plugin API changed recently. |

## Aider

Sources: [conventions](https://aider.chat/docs/usage/conventions.html), [options](https://aider.chat/docs/config/options.html).

| Need | What Aider has |
|---|---|
| Context at start | No automatic file. `--read AGENTS.md` or `read:` in `.aider.conf.yml`. |
| After-turn hook | None. `--notifications-command` runs when a reply is ready, with no payload and no way back. |
| Session id | None. |
| Block or loop | No. |

## Any MCP client

Source: [MCP lifecycle, 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).

An MCP server can send `instructions` when it starts, but clients don't have to use them. A server can't see the end of a turn, can't add a prompt, and can't keep a session going. So MCP could expose `brief`, `log` and `post` as tools, and nothing an MCP server does can write the log for the session or bring it into a meeting. Every agent above can already run the `crewcall` command, which does the same as those tools would.

## What Crewcall supports

| Agent | Board at start | Log from final message | Commit lines | Live standup | Written meeting update | How to set up |
|---|---|---|---|---|---|---|
| Claude Code | yes | yes | yes | yes | yes | the plugin |
| Codex CLI | yes | yes | yes | yes, by the documented `Stop` contract | yes | `crewcall install codex`, then trust the hooks in `/hooks` |
| Gemini CLI | yes | yes | yes, if the shell tool is named as documented | yes, by the documented `AfterAgent` contract | yes | `crewcall install gemini` |
| Cursor, Copilot CLI, OpenCode, Aider | through `AGENTS.md` | the session runs `crewcall log` | no | no | yes | `crewcall instructions >> AGENTS.md` |

How it is built:

- `hook.py` takes `--agent codex` or `--agent gemini`. The adapter turns that agent's payload into the fields the hooks already use (`session_id`, `cwd`, `prompt`, `tool_input.command`, `last_assistant_message`, `stop_hook_active`) and writes the answer in the shape that agent wants. Without `--agent`, nothing changes: Claude Code's `hooks.json` is the same, and so is every byte the hooks print.
- `crewcall install codex` merges Crewcall's hooks into `$CODEX_HOME/hooks.json` and adds a marked block to `$CODEX_HOME/AGENTS.md`. `crewcall install gemini` does the same in `~/.gemini/settings.json` and `~/.gemini/GEMINI.md`. Both point at `~/.crewcall/crewcall`, which follows plugin updates, so the hook command (and Codex's trust hash) doesn't change when Crewcall does. `crewcall uninstall <agent>` takes both out again.
- Every command written into another agent's settings ends in `|| true`. If the plugin behind `~/.crewcall/crewcall` is gone, `python3` exits 2, and both Codex and Gemini read exit 2 from a stop hook as "keep going".
- Codex's default `workspace-write` sandbox blocks a session's own writes to `~/.crewcall` and its network use, unless the person approves each command or adds `writable_roots` and `network_access`. Crewcall prints the setting and leaves the sandbox alone. Whether hooks run inside the sandbox isn't documented; the tests can't tell.
- A live standup wakes idle sessions through Claude Code's messaging. Codex and Gemini sessions don't get that; the hub is told to ask the person to send them a message, so they end a turn and the hook brings them in.
- `crewcall room wait` can block for up to 90 seconds. Whether Codex and Gemini let a shell command run that long without moving it to the background wasn't checked.

Not built:

- **Cursor.** It would need two hooks per turn and a different output shape, and the docs were the least certain of the lot. Worth doing once someone can test it.
- **Copilot CLI.** The final message is only in a transcript whose format isn't documented.
- **An MCP server.** It would duplicate the CLI and still couldn't do the automatic parts.
