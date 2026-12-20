import json, os, re, subprocess, sys, threading, time, unittest, urllib.error, urllib.parse, urllib.request

from unittest import mock

from helpers import SCRIPTS, Company

import crewlib as C
import voices
from room import Room

PEOPLE = [{"name": "Ada", "role": "hub", "team": "hub"}, {"name": "Grace", "role": "lead", "team": "web", "aliases": ["گریس"]}, {"name": "Linus", "role": "lead", "team": "api"},
          {"name": "Will", "role": "engineer", "team": "web", "lead": "Grace"}]
CONFIG = C.merged(C.DEFAULTS, {"owner": {"name": "Sam"}, "teams": [{"id": "web", "topics": ["checkout"]}, {"id": "api", "topics": ["database", "پرداخت"]}]})


class Manners(unittest.TestCase):
    """who answers whom, without sound or a server"""

    def setUp(self):
        self.r = Room(CONFIG, PEOPLE, ["Ada", "Grace", "Linus", "Will"], voices.Text())
        for n in ("Ada", "Grace", "Linus", "Will"):
            self.r.inside[n] = {"waiting": False}
            self.r.cursor[n] = 0

    def asked(self, text):
        self.r.asks.clear()
        self.r.owner_says(text)
        return sorted(n for n, a in self.r.asks.items() if any(x["kind"] == "owner" for x in a))

    def heard(self, who, text):
        self.r.add(who, text, "written")

    def test_the_owner_reaches_the_right_person(self):
        self.assertEqual(self.asked("Grace, is it done?"), ["Grace"])
        self.assertEqual(self.asked("گریس تموم شد؟"), ["Grace"])
        self.assertEqual(self.asked("how is the database?"), ["Linus"])
        self.assertEqual(self.asked("پرداخت چی شد"), ["Linus"])
        self.assertEqual(self.asked("what a nice morning"), ["Ada"])
        self.assertEqual(self.asked("everyone, any worries?"), ["Ada", "Grace", "Linus", "Will"])
        self.assertEqual(self.asked("it will be fine"), ["Ada"], "'will' is a word, 'Will' is a person")

    def test_an_answer_goes_to_whoever_asked(self):
        self.heard("Linus", "Shall we launch on Thursday?")
        self.assertEqual(self.asked("yes, if the checkout is ready"), ["Linus"])

    def test_typed_ok_counts_but_whisper_noise_does_not(self):
        self.assertIsNone(self.r.owner_says("Thank you.", "voice"))
        self.assertEqual(self.r.owner_says("ok", "chat"), "said")

    def test_nobody_talks_out_of_turn(self):
        self.assertFalse(self.r.say("Will", "I have thoughts")["ok"])
        self.assertTrue(self.r.say("Will", "Grace, your page broke my menu")["ok"])
        self.r.call("Linus", "floor")
        self.r.wait("Linus", 0)
        self.assertTrue(self.r.say("Linus", "The load test passed")["ok"])
        self.assertTrue(self.r.say("Ada", "Next topic")["ok"], "the host never waits for a turn")

    def test_a_question_with_a_name_on_it_stays_with_that_person(self):
        self.r.owner_says("Linus, is the database ready?")
        self.r.asks.pop("Will", None)
        self.assertIn("theirs to answer", self.r.say("Will", "I think it is")["error"])

    def test_answers_to_the_owner_come_first(self):
        self.r.say("Will", "Grace, one")
        self.r.owner_says("Linus, two?")
        self.r.wait("Linus", 0)
        self.r.say("Linus", "two")
        self.assertEqual([self.r.lines[i - 1]["who"] for i in self.r.pending], ["Linus", "Will"])

    def test_the_host_handing_over_twice_does_not_get_two_answers(self):
        self.r.owner_says("Linus, is it fast?")
        self.r.wait("Linus", 0)
        self.r.say("Linus", "Yes, four times")
        self.r.call("Linus")
        self.assertEqual([a for a in self.r.asks["Linus"] if not a["done"]], [])
        self.r.call("Grace")
        self.assertEqual(len([a for a in self.r.asks["Grace"] if not a["done"]]), 1)

    def test_the_same_note_is_written_once(self):
        self.r.note("Ada", "decision", "Ship it on Thursday.")
        self.r.note("Grace", "decision", "ship it on Thursday")
        self.r.note("Grace", "task", "Ship it on Thursday")
        self.assertEqual(len(self.r.notes), 2)

    def test_the_rules_come_in_full_once(self):
        self.assertTrue(self.r.wait("Grace", 0)["first"])
        self.assertFalse(self.r.wait("Grace", 0)["first"])

    def test_only_the_owner_ends_it(self):
        self.r.say("Ada", "Let's end the meeting")
        self.assertFalse(self.r.finishing)
        self.assertEqual(self.r.owner_says("ok let's end the meeting"), "end")
        self.assertTrue(self.r.finishing)

    def test_the_host_cannot_be_removed_and_removed_people_stay_out(self):
        self.r.beat = lambda: None
        self.assertIn("can't be removed", self.r.remove("Ada", "Sam"))
        self.assertIsNone(self.r.remove("will", "Sam"))
        self.assertTrue(self.r.wait("Will", 0)["removed"])


class Sound(unittest.TestCase):
    """the page speaks when nothing is installed; without a page that can, lines still move on"""

    def room(self):
        r = Room(CONFIG, PEOPLE, ["Ada", "Grace"], voices.Browser())
        r.voice_ready = True
        self.addCleanup(setattr, r, "ended", True)
        threading.Thread(target=r.play, daemon=True).start()
        return r

    def until(self, what):
        for _ in range(100):
            if what():
                return True
            time.sleep(0.05)
        return False

    def test_the_page_reads_a_line_and_says_when_it_is_done(self):
        r = self.room()
        r.state(0, page_speaks=True)
        r.say("Ada", "Morning. The `build` is green")
        self.assertTrue(self.until(lambda: r.current))
        now = r.state(0, page_speaks=True)["current"]
        self.assertEqual(now["speak"]["text"], "Morning. The build is green")
        self.assertIn(now["speak"]["voice"], voices.Browser.voices)
        r.spoken(99)
        time.sleep(0.5)
        self.assertTrue(r.current, "only the line being read can be finished")
        r.spoken(now["id"])
        self.assertTrue(self.until(lambda: not r.current))

    def test_nobody_listening(self):
        r = self.room()
        r.say("Ada", "Hi")
        self.assertTrue(self.until(lambda: r.current))
        self.assertIsNone(r.state(0)["current"]["speak"])
        self.assertTrue(self.until(lambda: not r.current))

    def test_nothing_is_required(self):
        with mock.patch.object(voices, "installed", lambda: False):
            for system, english, other in (("linux", voices.Espeak, voices.Browser), ("darwin", voices.System, voices.Browser)):
                with mock.patch.object(voices.sys, "platform", system), mock.patch.object(voices.shutil, "which", lambda n: "/usr/bin/" + n):
                    self.assertIs(type(voices.pick("auto")), english)
                    self.assertIs(type(voices.pick("natural")), english, "asking for what isn't there falls back")
                    self.assertIs(type(voices.pick("auto", "Persian")), other)
                    self.assertIs(type(voices.pick("off")), voices.Text)
        with mock.patch.object(voices, "installed", lambda: True):
            self.assertIs(type(voices.pick("auto")), voices.Natural)
            self.assertIsNot(type(voices.pick("auto", "Persian")), voices.Natural, "the natural voices speak English")


class Live(Company):
    """a whole standup over HTTP with the real command and the real hooks"""

    def setUp(self):
        super().setUp()
        self.staff()
        self.proc = subprocess.Popen([sys.executable, os.path.join(SCRIPTS, "crewcall.py"), "meeting", "--voice", "off", "--no-browser", "--port", "47700"],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self.env)
        self.addCleanup(self.proc.stdout.close)
        self.addCleanup(self.proc.wait)
        self.addCleanup(self.proc.kill)
        self.link = self.proc.stdout.readline().split()[-1]
        self.live = json.loads(self.text("meetings", "live.json"))

    def http(self, path, body=None, key=None, **headers):
        req = urllib.request.Request(f"http://127.0.0.1:{self.live['port']}{path}", data=None if body is None else json.dumps(body).encode(), headers=headers)
        if key is not False:
            req.add_header("X-Crewcall-Key", key or self.live["key"])
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_strangers_stay_out(self):
        self.assertEqual(os.stat(os.path.join(self.home, "meetings", "live.json")).st_mode & 0o777, 0o600)
        for path, body in (("/api/state", None), ("/api/crew", None), ("/api/chat", {"text": "delete everything"}), ("/audio/1", None)):
            self.assertEqual(self.http(path, body, key=False)[0], 403, path)
            self.assertEqual(self.http(path, body, key="guess")[0], 403, path)
        self.assertEqual(self.http("/api/chat?k=" + self.live["key"], {"text": "x"}, key=False)[0], 403, "a key in the address works for pictures and sound only")
        self.assertEqual(self.http("/api/state", Host="evil.example")[0], 403, "a rebinding trick fails")
        self.assertNotIn(self.live["key"].encode(), self.http("/", key=False)[1])
        self.assertEqual(self.http("/photo/..%2F..%2Fconfig.json")[0], 404)

    def test_the_page_says_it_can_speak(self):
        with open(os.path.join(SCRIPTS, "room.html")) as fh:
            flag = re.search(r"'&(\w+=\w+)' : ''", fh.read()).group(1)
        self.assertEqual(flag, "speaks=1")
        self.assertIn("speaks", urllib.parse.parse_qs("since=0&" + flag))

    def test_from_the_invitation_to_the_minutes(self):
        self.assertIn("standup just started", self.hook("after-bash", "s2", tool_input={"command": "ls"}))
        self.assertEqual(self.hook("stop", "s4"), "", "Otto isn't invited")
        for sid, name in (("s1", "Ada"), ("s2", "Grace"), ("s3", "Linus")):
            reason = json.loads(self.hook("stop", sid))["reason"]
            self.assertIn(f"room wait --as {name}", reason)
            self.assertEqual("SendMessage" in reason, name == "Ada", "the hub wakes whoever is idle")
            out = self.cli("room", "wait", "--as", name).stdout
            self.assertIn("First post your update in writing", out)
            self.assertEqual("You run this standup" in out, name == "Ada")
        self.cli("room", "update", "--as", "Grace", "Checkout is ready\n- Done: one page")
        self.http("/api/chat", {"text": "Linus, is the database fast now?"})
        out = self.cli("room", "wait", "--as", "Linus").stdout
        self.assertIn("It names you", out)
        self.cli("room", "say", "--as", "Linus", "Yes. One slow query, fixed yesterday.")
        self.assertIn("only Ada does that", self.cli("room", "call", "--as", "Grace", "Linus", ok=False).stdout)
        self.cli("room", "note", "--as", "Ada", "task", "Linus: measure it again")
        self.assertIn("measure it again", self.cli("room", "notes").stdout)
        time.sleep(3)
        self.http("/api/end", {})
        self.assertIn("ended the meeting", self.cli("room", "wait", "--as", "Ada").stdout)
        self.cli("room", "say", "--as", "Ada", "Thanks all.")
        self.proc.wait(30)
        self.assertIn("The standup is over", json.loads(self.hook("stop", "s2"))["reason"])
        self.assertEqual(self.hook("stop", "s2"), "", "sent back once, then left alone")
        minutes = self.text("meetings", next(f for f in os.listdir(os.path.join(self.home, "meetings")) if f.endswith(".md")))
        for part in ("There: Ada, Grace, Linus.", "Linus: measure it again (noted by Ada)", "Checkout is ready", "**Sam**: Linus, is the database fast now?", "One slow query", "Thanks all."):
            self.assertIn(part, minutes)

    def test_a_meeting_that_dies_lets_people_go(self):
        self.hook("stop", "s2")
        self.proc.kill()
        self.proc.wait()
        p = os.path.join(self.home, "meetings", "live.json")
        m = json.loads(self.text("meetings", "live.json"))
        m["heartbeat"] -= 60
        with open(p, "w") as fh:
            json.dump(m, fh)
        self.assertIn("The standup is over", json.loads(self.hook("stop", "s2"))["reason"])
        self.assertEqual(self.hook("stop", "s2"), "")
        self.assertIn("No standup is live", self.cli("room", "wait", "--as", "Grace").stdout)


class Speech(unittest.TestCase):
    def test_what_is_read_aloud(self):
        self.assertEqual(voices.spoken("Web: ready\n- Done: `login` see https://a.b/c\n- Next: api#12 tests"), "Web: ready. Done: login see. Next: tests")


if __name__ == "__main__":
    unittest.main()
