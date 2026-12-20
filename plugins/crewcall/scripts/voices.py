"""How a meeting sounds. Nothing here has to be installed: the voices that came with the computer are the default,
natural ones (Kokoro and Whisper on Apple silicon) are an extra, and text alone always works."""
import io, json, os, platform, re, secrets, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.parse, urllib.request, wave

import crewlib as C

MARK = C.path("voice", "installed.json")
SERVER = os.path.join(C.SCRIPTS, "voice_server.py")
NATURAL = ["bf_emma", "af_bella", "am_onyx", "af_nova", "bm_george", "am_michael", "af_sarah", "bm_lewis", "am_echo", "bf_isabella",
           "am_eric", "af_jessica", "bm_daniel", "af_river", "am_liam", "bf_lily", "am_adam", "af_aoede"]


def apple_silicon():
    return sys.platform == "darwin" and platform.machine() == "arm64"


def spoken(text):
    """what is read aloud: bullets become sentences; links, code marks and ticket numbers stay on screen"""
    t = re.sub(r"https?://\S+", "", text)
    t = re.sub(r"\s*\n+\s*[-•*]?\s*", ". ", t.strip())
    t = re.sub(r"([.!?:])\.\s", r"\1 ", t)
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\b[\w-]+#\d+\b|#\d+", "", t)
    t = re.sub(r"[*_#>]+(?=\S)|(?<=\S)[*_]+", "", t)
    return re.sub(r"\s+", " ", t).strip()


def seconds(wav):
    with wave.open(io.BytesIO(wav)) as w:
        return w.getnframes() / float(w.getframerate() or 1)


class Text:
    name, hears, in_page = "text only", False, False
    voices = []

    def start(self, log):
        pass

    def stop(self):
        pass

    def speak(self, text, voice):
        # nothing to hear, so lines follow each other quickly but stay readable
        return None, min(2.5, 0.4 + len(text) / 120)


class Browser(Text):
    """the page reads the lines with the voices of the person's own system, on any system and in any language it speaks"""
    name, in_page = "your system's voices", True
    voices = [str(i) for i in range(12)]  # the page turns a number into one of the voices it finds

    def speak(self, text, voice):
        return None, 1.5 + len(spoken(text)) / 13


class System(Text):
    """macOS `say`"""
    name = "the Mac's built-in voices"

    def start(self, log):
        listing = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
        found = [m.group(1).strip() for m in re.finditer(r"^(.+?)\s+en[_-]\w+\s+#", listing, re.M)]
        plain = ["Samantha", "Daniel", "Karen", "Moira", "Rishi", "Tessa", "Fred", "Kathy", "Ralph", "Junior"]
        self.voices = [v for v in plain if v in found] or found[:8]

    def speak(self, text, voice):
        fd, out = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            cmd = ["say", "-o", out, "--file-format=WAVE", "--data-format=LEI16@22050"] + (["-v", voice] if voice else [])
            subprocess.run(cmd, input=spoken(text) or "…", text=True, check=True, timeout=120)
            with open(out, "rb") as fh:
                wav = fh.read()
            return wav, seconds(wav)
        finally:
            os.remove(out)


class Espeak(System):
    """espeak-ng on Linux, when it is installed; robotic, but it needs no browser support"""
    name = "espeak-ng"
    voices = ["en-us+m3", "en-gb+f3", "en-us+m1", "en-gb+m4", "en-us+f2", "en-gb+m2", "en-us+f4", "en-gb+m7"]

    def start(self, log):
        pass

    def speak(self, text, voice):
        fd, out = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            # -w writes a whole file, so its header carries the real length
            subprocess.run(["espeak-ng", "--stdin", "-s", "165", "-w", out] + (["-v", voice] if voice else []),
                           input=spoken(text) or "…", text=True, check=True, timeout=120, capture_output=True)
            with open(out, "rb") as fh:
                wav = fh.read()
            return wav, seconds(wav)
        finally:
            os.remove(out)


class Natural(Text):
    name, hears, voices = "natural voices", True, NATURAL

    def __init__(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.key, self.proc = secrets.token_urlsafe(24), None

    def ask(self, path, body=None, timeout=180):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, headers={"X-Crewcall-Key": self.key})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

    def start(self, log):
        fh = open(log, "a")
        self.proc = subprocess.Popen(["uv", "run", "--quiet", "--script", SERVER, str(self.port)], stdout=fh, stderr=subprocess.STDOUT,
                                     start_new_session=True, env=dict(os.environ, CREWCALL_VOICE_KEY=self.key))
        for _ in range(240):
            if self.proc.poll() is not None:
                raise RuntimeError(f"the voice server stopped; see {log}")
            try:
                self.ask("/health", timeout=2)
                return
            except OSError:
                time.sleep(1)
        self.stop()
        raise RuntimeError(f"the voice server took too long; see {log}")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(self.proc.pid, sig)
                    self.proc.wait(5)
                    return
                except (OSError, subprocess.TimeoutExpired):
                    continue

    def speak(self, text, voice):
        wav = self.ask("/speak", json.dumps({"text": spoken(text) or ".", "voice": voice, "speed": 1.05}).encode())
        return wav, seconds(wav)

    def transcribe(self, wav, prompt):
        return json.loads(self.ask("/transcribe?" + urllib.parse.urlencode({"prompt": prompt}), wav, 60)).get("text", "")


def installed():
    return apple_silicon() and os.path.exists(MARK) and bool(shutil.which("uv"))


def pick(setting, language="English"):
    """natural voices speak English only, so other languages go to the system's own"""
    if setting == "off":
        return Text()
    english = language.strip().lower() in ("english", "en")
    if setting == "natural" and not installed():
        print("The natural voices aren't installed (crewcall voice install), so this meeting uses your system's.", flush=True)
    if installed() and (setting == "natural" or (setting == "auto" and english)):
        return Natural()
    return builtin(english and setting != "browser")


def builtin(english=True):
    """the computer's own voice: say on a Mac, espeak-ng on Linux when it is on the PATH, else the browser's"""
    if english and sys.platform == "darwin" and shutil.which("say"):
        return System()
    if english and sys.platform.startswith("linux") and shutil.which("espeak-ng"):
        return Espeak()
    return Browser()


def describe():
    if installed():
        return "voice: natural voices are installed"
    return "voice: your system's own voices, nothing to install" + (". Optional, more natural: crewcall voice install" if apple_silicon() else "")


def command(action):
    if action == "check":
        print(describe())
        return 0
    if not apple_silicon():
        print("The natural voices run on Apple silicon Macs only. Meetings use your system's own voices without them.")
        return 1
    if not shutil.which("uv"):
        print("The natural voices need uv, which keeps their Python packages away from yours: https://docs.astral.sh/uv/getting-started/installation/\nInstall it, then run this again.")
        return 1
    print("Downloading the voice packages and models (about 3 GB, once). This takes a few minutes.", flush=True)
    r = subprocess.run(["uv", "run", "--script", SERVER, "--prepare"])
    if r.returncode:
        print("The voices didn't install. The error is above; docs/voice.md has the usual causes. Meetings keep using your system's own voices.")
        return 1
    C.write(MARK, json.dumps({"at": time.time()}) + "\n")
    print("Natural voices are ready. The next standup uses them.")
    return 0
