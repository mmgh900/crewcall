import json, os, subprocess, sys, time, unittest

from helpers import SCRIPTS, Company

import agents


class Adapters(unittest.TestCase):
    def test_claude_code_input_passes_through_untouched(self):
        raw = {"session_id": "s1", "cwd": "/x", "transcript_path": "/t", "last_assistant_message": None, "prompt": "hi"}
        self.assertIs(agents.get(None).read(raw), raw)
        self.assertIs(agents.get("claude").read(raw), raw)

    def test_codex_and_gemini_land_on_the_same_fields(self):
        codex = agents.get("codex").read({"session_id": "a", "cwd": "/x", "transcript_path": "/t", "last_assistant_message": None, "stop_hook_active": True})
        self.assertEqual(codex, {"session_id": "a", "cwd": "/x", "last_assistant_message": "", "stop_hook_active": True}, "a missing message isn't looked for in a transcript Crewcall can't read")
        gemini = agents.get("gemini").read({"session_id": "b", "cwd": "/x", "prompt_response": "Done.", "transcript_path": "/t"})
        self.assertEqual(gemini, {"session_id": "b", "cwd": "/x", "last_assistant_message": "Done."})

    def test_an_unknown_agent_is_none(self):
        self.assertIsNone(agents.get("vim"))


class Hooks(Company):
    def hook(self, event, sid="s1", cwd=None, agent=None, via_cli=False, raw=None, **more):
        data = raw if raw is not None else {"session_id": sid, "cwd": cwd or self.project, **more}
        cmd = [sys.executable, os.path.join(SCRIPTS, "crewcall.py"), "hook"] if via_cli else [sys.executable, os.path.join(SCRIPTS, "hook.py")]
        cmd += [event] + (["--agent", agent] if agent else [])
        r = subprocess.run(cmd, input=json.dumps(data), capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr, "")
        errors = os.path.join(self.home, ".state", "errors.log")
        self.assertFalse(os.path.exists(errors), open(errors).read() if os.path.exists(errors) else "")
        return r.stdout

    def long_turn(self, sid, agent):
        self.hook("prompt", sid, agent=agent, prompt="go")
        self.state(sid, turn=time.time() - 500)

    def go_live(self, *invited):
        with open(os.path.join(self.home, "meetings", "live.json"), "w") as fh:
            json.dump({"id": "m1", "invited": list(invited), "participants": [], "removed": [], "heartbeat": time.time(), "port": 1, "key": "k"}, fh)

    def test_the_cli_runs_the_same_hook(self):
        self.staff()
        self.assertEqual(self.hook("session-start", "s2", via_cli=True), self.hook("session-start", "s2"))

    def test_a_codex_session_joins_and_works_like_any_other(self):
        self.staff()
        hint = self.hook("prompt", "c1", agent="codex", prompt="fix the footer")
        self.assertIn("crew of coding agent sessions", hint)
        self.assertIn("join --session c1 --agent codex", hint)
        asked = self.hook("prompt", "c1", agent="codex", prompt="join the crew please")
        self.assertIn("join --session c1 --agent codex --name", asked)
        self.cli("join", "--session", "c1", "--agent", "codex", "--name", "Vera", "--team", "web")
        self.assertEqual(json.loads(self.text("crew", "c1.json"))["agent"], "codex")
        self.assertNotIn("agent", json.loads(self.text("crew", "s4.json")), "Claude Code sessions stay as they were")
        start = self.hook("session-start", "c1", agent="codex", source="startup")
        self.assertIn("# Team map", start)
        self.assertIn("| Vera | engineer | Web |", start)
        self.long_turn("c1", "codex")
        self.assertEqual(self.hook("stop", "c1", agent="codex", last_assistant_message="The footer links work on every page now.", stop_hook_active=False), "")
        self.assertIn("· The footer links work on every page now.", self.text("logs", "Vera.md"))
        self.assertIn("Vera: The footer links work", self.cli("brief", "--keep").stdout)
        self.assertIn("also on the crew: sessions in codex", self.cli("doctor", ok=False).stdout)

    def test_a_codex_turn_without_a_message_is_reminded_not_broken(self):
        self.staff()
        self.cli("join", "--session", "c1", "--agent", "codex", "--name", "Vera", "--team", "web")
        self.long_turn("c1", "codex")
        self.assertEqual(self.hook("stop", "c1", agent="codex", last_assistant_message=None, transcript_path=os.path.join(self.tmp.name, "codex.jsonl")), "")
        self.assertIn("left nothing in your work log", self.hook("prompt", "c1", agent="codex", prompt="next"))

    def test_codex_is_brought_into_a_standup_by_its_stop_hook(self):
        self.staff()
        self.cli("join", "--session", "c1", "--agent", "codex", "--name", "Vera", "--team", "web")
        self.go_live("Ada", "Vera")
        told = json.loads(self.hook("after-bash", "c1", agent="codex", tool_name="Bash", tool_input={"command": "ls"}))
        self.assertIn("standup just started", told["hookSpecificOutput"]["additionalContext"])
        hub = json.loads(self.hook("stop", "s1"))["reason"]
        self.assertIn("Vera runs in another coding agent that can't be woken from here", hub)
        self.assertNotIn("haven't come in yet (Vera", hub, "the hub isn't told to message a Codex session")
        stop = json.loads(self.hook("stop", "c1", agent="codex", last_assistant_message="ok"))
        self.assertEqual(stop["decision"], "block")
        self.assertIn("room wait --as Vera", stop["reason"])

    def test_gemini_gets_one_json_object_or_nothing(self):
        self.staff()
        self.assertEqual(self.hook("session-start", "g1", agent="gemini", source="startup"), "", "not on the crew")
        hint = json.loads(self.hook("prompt", "g1", agent="gemini", prompt="hello"))
        self.assertEqual(hint["hookSpecificOutput"]["hookEventName"], "BeforeAgent")
        self.assertIn("--agent gemini", hint["hookSpecificOutput"]["additionalContext"])
        self.cli("join", "--session", "g1", "--agent", "gemini", "--name", "Pip", "--team", "api")
        start = json.loads(self.hook("session-start", "g1", agent="gemini", source="startup"))
        self.assertEqual(start["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("# Team map", start["hookSpecificOutput"]["additionalContext"])
        self.hook("prompt", "g1", agent="gemini", prompt="start")
        self.cli("post", "--as", "Ada", "The API freeze starts Friday.")
        self.go_live("Pip")
        said = self.hook("prompt", "g1", agent="gemini", prompt="next")
        context = json.loads(said)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("API freeze", context)
        self.assertIn("standup is live", context, "the channel and the meeting line come in one object")
        self.assertIn("room wait --as Pip", json.loads(self.hook("stop", "g1", agent="gemini", prompt_response="ok"))["reason"])
        os.remove(os.path.join(self.home, "meetings", "live.json"))
        self.hook("stop", "g1", agent="gemini", prompt_response="ok")
        self.long_turn("g1", "gemini")
        self.assertEqual(self.hook("stop", "g1", agent="gemini", prompt_response="The orders query is fast again after the index.", stop_hook_active=False), "")
        self.assertIn("· The orders query is fast again after the index.", self.text("logs", "Pip.md"))

    def test_an_unknown_agent_or_event_does_nothing(self):
        self.staff()
        self.assertEqual(self.hook("session-start", "s2", agent="vim"), "")
        self.assertEqual(self.hook("teatime", "s2"), "")


class Install(Company):
    def setUp(self):
        super().setUp()
        self.codex = os.path.join(self.tmp.name, "codex home")
        self.user = os.path.join(self.tmp.name, "user")
        os.makedirs(self.codex)
        os.makedirs(self.user)
        self.env.update(CODEX_HOME=self.codex, HOME=self.user)

    def read_json(self, *parts):
        with open(os.path.join(*parts)) as fh:
            return json.load(fh)

    def test_codex_install_merges_and_comes_out_cleanly(self):
        theirs = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "notify-send done"}]}]}, "other": 1}
        with open(os.path.join(self.codex, "hooks.json"), "w") as fh:
            json.dump(theirs, fh)
        with open(os.path.join(self.codex, "AGENTS.md"), "w") as fh:
            fh.write("# My rules\n\nBe brief.\n")
        self.found()
        out = self.cli("install", "codex").stdout
        self.assertIn("/hooks", out)
        self.assertIn("writable_roots", out)
        self.cli("install", "codex")
        hooks = self.read_json(self.codex, "hooks.json")
        self.assertEqual(hooks["other"], 1)
        self.assertEqual(sorted(hooks["hooks"]), ["PostToolUse", "SessionStart", "Stop", "SubagentStart", "UserPromptSubmit"])
        self.assertEqual(len(hooks["hooks"]["Stop"]), 2, "theirs stays, ours appears once however often it's installed")
        self.assertEqual(hooks["hooks"]["PostToolUse"][0]["matcher"], "Bash")
        notes = self.text_at(self.codex, "AGENTS.md")
        self.assertTrue(notes.startswith("# My rules\n\nBe brief.\n"))
        self.assertEqual(notes.count("<!-- crewcall:start -->"), 1)
        self.assertIn("Sam keeps a crew", notes)
        self.assertIn(self.project, notes)
        self.assertTrue(os.path.exists(os.path.join(self.codex, "hooks.json.before-crewcall")))

        command = hooks["hooks"]["Stop"][1]["hooks"][0]["command"]
        self.assertIn("hook stop --agent codex", command)
        self.cli("join", "--session", "c1", "--agent", "codex", "--name", "Vera", "--team", "web")
        r = subprocess.run(["sh", "-c", command.replace("hook stop", "hook session-start")], input=json.dumps({"session_id": "c1", "cwd": self.project, "source": "startup"}),
                           capture_output=True, text=True, env=self.env)
        self.assertIn("# Team map", r.stdout, "the written command runs, even with a space in the path")

        self.cli("uninstall", "codex")
        self.assertEqual(self.read_json(self.codex, "hooks.json"), theirs)
        self.assertEqual(self.text_at(self.codex, "AGENTS.md"), "# My rules\n\nBe brief.\n")

    def test_a_missing_crewcall_never_keeps_the_agent_going(self):
        self.found()
        self.cli("install", "codex")
        command = self.read_json(self.codex, "hooks.json")["hooks"]["Stop"][0]["hooks"][0]["command"]
        with open(os.path.join(self.home, "crewcall"), "w") as fh:
            fh.write('#!/bin/sh\nexec python3 "/nowhere/crewcall.py" "$@"\n')
        r = subprocess.run(["sh", "-c", command], input="{}", capture_output=True, text=True, env=self.env)
        self.assertEqual((r.returncode, r.stdout), (0, ""), "exit 2 would read as 'continue' to Codex and Gemini")

    def test_uninstall_without_install_writes_nothing(self):
        self.cli("uninstall", "codex")
        self.cli("uninstall", "gemini")
        self.assertEqual(os.listdir(self.codex), [])
        self.assertFalse(os.path.exists(os.path.join(self.user, ".gemini")))

    def test_codex_install_warns_about_an_override_file(self):
        with open(os.path.join(self.codex, "AGENTS.override.md"), "w") as fh:
            fh.write("Use tabs.\n")
        self.assertIn("AGENTS.override.md", self.cli("install", "codex").stdout)

    def test_a_broken_hooks_file_is_left_alone(self):
        with open(os.path.join(self.codex, "hooks.json"), "w") as fh:
            fh.write("{ not json")
        r = self.cli("install", "codex", ok=False)
        self.assertIn("isn't plain JSON", r.stderr)
        self.assertEqual(self.text_at(self.codex, "hooks.json"), "{ not json")

    def test_gemini_install_keeps_its_settings(self):
        gemini = os.path.join(self.user, ".gemini")
        os.makedirs(gemini)
        with open(os.path.join(gemini, "settings.json"), "w") as fh:
            json.dump({"theme": "dark"}, fh)
        self.cli("install", "gemini")
        settings = self.read_json(gemini, "settings.json")
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(settings["hooks"]["AfterAgent"][0]["hooks"][0]["timeout"], 10000, "Gemini counts milliseconds")
        self.assertEqual(settings["hooks"]["AfterTool"][0]["matcher"], "run_shell_command")
        self.assertIn("<!-- crewcall:start -->", self.text_at(gemini, "GEMINI.md"))
        self.cli("uninstall", "gemini")
        self.assertEqual(self.read_json(gemini, "settings.json"), {"theme": "dark"})
        self.assertEqual(self.text_at(gemini, "GEMINI.md"), "")

    def test_instructions_for_any_agent(self):
        self.found()
        out = self.cli("instructions", "--agent", "cursor").stdout
        self.assertIn("join --session", out)
        self.assertIn("--agent cursor", out)
        self.assertIn("room update --as", out)
        self.assertNotIn("—", out)

    def text_at(self, *parts):
        with open(os.path.join(*parts), encoding="utf-8") as fh:
            return fh.read()


if __name__ == "__main__":
    unittest.main()
