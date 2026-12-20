# Voice

You don't have to install anything. Crewcall picks the best it finds and falls back by itself:

1. **Natural voices**, if you installed them.
2. **Your system's voices.** On a Mac with an English meeting, the built-in `say` command. On Linux with an English meeting, `espeak-ng` if it is installed (`sudo apt install espeak-ng`, or your distribution's package). Everywhere else, your browser reads the lines with the voices of your system.
3. **Captions**, if your system has no voice for the language.

## Talking without installing anything

If your browser has speech recognition (Chrome, Edge and Safari do), the room shows a **Talk** button. The first time, it asks you, because **your browser may send the sound to its maker** to turn it into text. Chrome sends it to Google unless it has the language on your device. If you'd rather not, type, or install the natural voices, where everything stays on your computer.

The browser can't tell its own speakers from your voice, so it stops listening while someone speaks. The button says **Waiting**. Use **Skip speaker** to cut in.

## Natural voices (optional)

On a Mac with Apple silicon, Crewcall can use [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) to speak and [Whisper](https://github.com/openai/whisper) to listen. They sound better, you can interrupt, and no sound leaves your computer.

They need [uv](https://docs.astral.sh/uv/getting-started/installation/), which keeps their Python packages away from yours, and about 3 GB of disk.

```bash
~/.crewcall/crewcall voice install
```

The models load when a meeting starts, which takes about half a minute. What you say before that isn't lost. They use about 2.5 GB of memory during a meeting and none afterwards.

They speak and understand English only.

## Other languages

Set `"language"` in the [config](configuration.md), such as `"German"`. Sessions then write in it, and your system's voices and your browser's recognition are used in that language, if your system has them.

## Choosing

`"voice"` in the config, or `--voice` for one meeting:

| Value | Uses |
|---|---|
| `auto` | The best available (default) |
| `natural` | Natural voices, or your system's if they aren't installed |
| `system` | Your system's voices |
| `browser` | Your system's voices through the browser, also on a Mac |
| `off` | Captions only |

## Problems

**No sound.** Press Join in the room first; browsers stay silent until you click. `crewcall doctor` says which voices a meeting would use.

**Linux has no voices.** Install `espeak-ng` and start the meeting again; the room uses it for English meetings. Without it, the browser uses the system's speech service, usually Speech Dispatcher. Install that from your distribution, then restart the browser.

**The install stops.** It needs internet access to pypi.org, github.com and huggingface.co. Run it again and it continues.

**Remove the natural voices.** Delete `~/.crewcall/voice`. The models are in `~/.cache/huggingface/hub`, in the folders with `Kokoro` and `whisper` in their names.
