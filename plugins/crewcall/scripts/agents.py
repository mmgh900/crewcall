"""How each coding agent hands its hook input to Crewcall, and how it wants the answer back.

The hooks in hook.py are written against Claude Code's fields: session_id, cwd, source, prompt, tool_input.command,
last_assistant_message, transcript_path and stop_hook_active. An adapter turns another agent's input into those fields,
and turns what the hooks say into that agent's output. Claude Code's adapter changes nothing either way.

The hooks say three kinds of thing: ("text", s) is plain context, ("context", event, s) is context for an event that only
takes JSON, and ("block", reason) keeps the agent going with reason as its next prompt."""
import json


class Claude:
    name, label = "claude", "Claude Code"
    crew = "Claude Code sessions"  # what the people in a company are called, in the hook's own words

    def read(self, raw):
        return raw

    def write(self, event, said):
        for kind, *rest in said:
            if kind == "text":
                print(rest[0])
            elif kind == "context":
                print(json.dumps({"hookSpecificOutput": {"hookEventName": rest[0], "additionalContext": rest[1]}}))
            elif kind == "block":
                print(json.dumps({"decision": "block", "reason": rest[0]}))


class Codex(Claude):
    """Codex CLI: the same event and field names as Claude Code (learn.chatgpt.com/docs/hooks, checked 2026-12-20).
    Its last_assistant_message may be null, and its transcript isn't Claude Code's, so a missing message stays missing."""
    name, label = "codex", "Codex"
    crew = "coding agent sessions"

    def read(self, raw):
        inp = dict(raw)
        inp.pop("transcript_path", None)
        if not isinstance(inp.get("last_assistant_message"), str):
            inp["last_assistant_message"] = ""
        return inp


class Gemini(Claude):
    """Gemini CLI (geminicli.com/docs/hooks/reference, checked 2026-12-20): the final text is prompt_response, and stdout
    must be one JSON object or nothing"""
    name, label = "gemini", "Gemini CLI"
    crew = "coding agent sessions"
    EVENTS = {"session-start": "SessionStart", "prompt": "BeforeAgent", "after-bash": "AfterTool", "stop": "AfterAgent"}

    def read(self, raw):
        inp = dict(raw)
        inp.pop("transcript_path", None)
        text = inp.pop("prompt_response", None)
        inp["last_assistant_message"] = text if isinstance(text, str) else ""
        return inp

    def write(self, event, said):
        block = [rest[0] for kind, *rest in said if kind == "block"]
        if block:
            print(json.dumps({"decision": "deny", "reason": block[0]}))  # Gemini's word for "not done: here is your next prompt"
            return
        text = "\n\n".join(rest[-1] for kind, *rest in said if kind in ("text", "context"))
        if text:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": self.EVENTS.get(event, event), "additionalContext": text}}))


AGENTS = {a.name: a for a in (Claude(), Codex(), Gemini())}


def get(name):
    return AGENTS.get((name or "claude").lower())
