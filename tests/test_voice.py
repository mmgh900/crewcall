import os, stat, sys, tempfile, unittest

from unittest import mock

import helpers  # noqa: F401  (puts the scripts on the path)
import voices

FAKE = """#!{python}
import sys, wave
args = sys.argv[1:]
text = sys.stdin.read()
with open("{seen}", "w") as fh:
    fh.write(" ".join(args) + "\\n" + text)
with wave.open(args[args.index("-w") + 1], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes(b"\\0\\0" * 22050)
"""


class Espeak(unittest.TestCase):
    def test_linux_uses_espeak_ng_when_it_is_there(self):
        with mock.patch.object(voices.sys, "platform", "linux"), mock.patch.object(voices.shutil, "which", lambda n: "/usr/bin/espeak-ng" if n == "espeak-ng" else None):
            self.assertIsInstance(voices.builtin(), voices.Espeak)
            self.assertIsInstance(voices.builtin(False), voices.Browser, "other languages stay with the browser's voices")
        with mock.patch.object(voices.sys, "platform", "linux"), mock.patch.object(voices.shutil, "which", lambda n: None):
            self.assertIsInstance(voices.builtin(), voices.Browser)

    def test_it_speaks_a_line_to_a_wav(self):
        with tempfile.TemporaryDirectory() as d:
            seen = os.path.join(d, "seen")
            exe = os.path.join(d, "espeak-ng")
            with open(exe, "w") as fh:
                fh.write(FAKE.format(python=sys.executable, seen=seen))
            os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
            with mock.patch.dict(os.environ, {"PATH": d + os.pathsep + os.environ["PATH"]}):
                wav, secs = voices.Espeak().speak("The **build** is green: https://x.example", "en-gb+f3")
            self.assertTrue(wav.startswith(b"RIFF"))
            self.assertAlmostEqual(secs, 1.0)
            with open(seen) as fh:
                args, text = fh.read().split("\n", 1)
            self.assertIn("-v en-gb+f3", args)
            self.assertEqual(text, "The build is green:")


if __name__ == "__main__":
    unittest.main()
