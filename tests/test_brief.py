import json, os, time, unittest

from helpers import Company
import brief as B


class Brief(Company):
    def setUp(self):
        super().setUp()
        self.staff()

    def minutes(self, name, body):
        with open(os.path.join(self.home, "meetings", name), "w") as fh:
            fh.write(body)

    def test_it_says_what_was_done_decided_and_is_waiting(self):
        self.cli("log", "--as", "Otto", "menu opens on phones")
        self.cli("log", "--as", "Grace", "Decided: checkout freezes Friday")
        self.cli("log", "--as", "Grace", "Waiting on Sam: pick the launch date")
        self.cli("post", "--as", "Linus", "the staging key moved")
        self.minutes(time.strftime("%Y-%m-%d-%H%M") + ".md", "# Standup\n\n## Decisions\n- ship on Monday (noted by Ada)\n\n## Tasks\n- none\n")
        with open(os.path.join(self.home, "teams", "api", "report.md"), "w") as fh:
            fh.write("# Report\n\n## Waiting on Sam\n- approve the pricing page\n- none\n\n## Risks\n- the disk\n")
        out = self.cli("brief").stdout
        self.assertIn("2 waiting on Sam", out)
        for part in ("Otto: menu opens on phones", "Grace: checkout freezes Friday", "- pick the launch date (Grace", "standup: ship on Monday",
                     "Linus: the staging key moved", "- approve the pricing page"):
            self.assertIn(part, out)
        self.assertNotIn("the disk", out, "only what waits on the owner")
        self.assertNotIn("- none", out)
        web = out[out.index("Web · Grace"):]
        self.assertLess(web.index("Waiting on Sam"), web.index("Decided"))
        self.assertLess(web.index("Decided"), web.index("Done"))

    def test_json_groups_the_same_sections_and_respects_the_mark(self):
        self.cli("log", "--as", "Grace", "Decided: ship Friday")
        self.cli("log", "--as", "Grace", "Waiting on Sam: approve the date")
        self.cli("log", "--as", "Otto", "fixed café menu")
        self.cli("post", "--as", "Linus", "API ready")
        self.minutes(time.strftime("%Y-%m-%d-%H%M") + ".md", "## Tasks\n- Otto: check menu\n")
        data = json.loads(self.cli("brief", "--json", "--keep").stdout)
        self.assertEqual(data["owner"], "Sam")
        teams = {t["team"]: t for t in data["teams"]}
        web = teams["web"]
        self.assertEqual(web["waiting"][0]["text"], "approve the date")
        self.assertEqual(web["decided"][0]["text"], "ship Friday")
        self.assertEqual(web["tasks"][0]["text"], "Otto: check menu")
        self.assertEqual(web["done"][0]["text"], "fixed café menu")
        self.assertEqual(teams["api"]["posted"][0]["who"], "Linus")
        self.assertEqual(json.loads(self.cli("brief", "--json", "--team", "Web").stdout)["teams"], [web])
        self.assertEqual(json.loads(self.cli("brief", "--json").stdout)["teams"], data["teams"])
        self.assertNotIn("fixed café menu", self.cli("brief").stdout)

    def test_the_next_brief_starts_where_the_last_one_ended(self):
        self.cli("log", "--as", "Otto", "first thing")
        self.assertIn("first thing", self.cli("brief").stdout)
        again = self.cli("brief").stdout
        self.assertNotIn("first thing", again)
        self.assertIn("nothing new", again)
        self.assertIn("first thing", self.cli("brief", "--all").stdout, "--all looks back but doesn't move the mark")
        self.assertIn("first thing", self.cli("brief", "--since", "1h").stdout)
        self.assertIn("first thing", self.cli("brief", "--since", "today").stdout)
        self.assertNotIn("first thing", self.cli("brief").stdout, "the windowed briefs left the mark alone")
        marks = json.loads(self.text(".state", "brief.json"))
        self.assertEqual(list(marks), ["sam"])

    def test_one_team_in_full(self):
        for i in range(8):
            self.cli("log", "--as", "Otto", f"step {i}")
        self.cli("log", "--as", "Linus", "api thing")
        out = self.cli("brief", "--keep").stdout
        self.assertIn("and 3 more: crewcall brief --team web", out)
        web = self.cli("brief", "--team", "Web").stdout
        self.assertIn("step 0", web)
        self.assertNotIn("api thing", web)
        self.assertIn("There is no team", self.cli("brief", "--team", "sales", ok=False).stderr)
        self.assertIn("isn't a time", self.cli("brief", "--since", "soon", ok=False).stderr)

    def test_newest_team_first_and_the_quiet_ones_named(self):
        with open(os.path.join(self.home, "logs", "Linus.md"), "w") as fh:
            fh.write("# Linus\n\n" + time.strftime("- %m-%d %H:%M", time.localtime(time.time() - 3600)) + " · older\n")
        self.cli("log", "--as", "Otto", "newer")
        out = self.cli("brief").stdout
        self.assertLess(out.index("Web · Grace"), out.index("Api · Linus"))
        self.cli("log", "--as", "Otto", "more")
        self.assertIn("Quiet: Api.", self.cli("brief").stdout)

    def test_people_who_left_still_count(self):
        self.cli("log", "--as", "Otto", "last day")
        self.cli("retire", "Otto")
        self.assertIn("Not on the crew", self.cli("brief").stdout)


class Times(unittest.TestCase):
    def test_a_stamp_from_december_read_in_january_is_last_year(self):
        jan = time.mktime((2027, 1, 3, 9, 0, 0, 0, 0, -1))
        self.assertEqual(time.localtime(B.when(12, 30, 17, 5, jan)).tm_year, 2026)
        self.assertEqual(time.localtime(B.when(1, 2, 17, 5, jan)).tm_year, 2027)

    def test_since(self):
        now = time.mktime((2026, 12, 20, 15, 0, 0, 0, 0, -1))
        self.assertEqual(B.parse_since("2h", now), now - 7200)
        self.assertEqual(B.parse_since("3d", now), now - 3 * 86400)
        self.assertEqual(time.localtime(B.parse_since("yesterday", now))[:4], (2026, 12, 19, 0))
        self.assertEqual(time.localtime(B.parse_since("2026-12-01 08:30", now))[:5], (2026, 12, 1, 8, 30))
        with self.assertRaises(ValueError):
            B.parse_since("later", now)

    def test_waiting_in_a_report(self):
        report = "# R\n## Now\n- a\n## Waiting on sam\n- one\n* two\n- Nothing\n## Risks\n- three\n"
        self.assertEqual(B.waiting_in(report, "Sam"), ["one", "two"])


if __name__ == "__main__":
    unittest.main()
