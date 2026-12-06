# Schnittmeister — Claude edits talking-head videos in six jobs

A Claude Code skill that turns raw talking-head footage into a finished video with
motion graphics — and gets better with every video, because every note you give it
rewrites one of its rules.

It never asks Claude for a finished video in one shot. That is where AI edits go
wrong: too many decisions at once, so bad decisions. Instead it hands Claude six jobs,
one at a time, each with its own check:

| # | Job | What happens |
|---|---|---|
| 1 | **Script** | Finds videos that beat their own channel's median views, pulls their transcripts, and builds a hook-and-format library to write your script from |
| 2 | **Cut** | Transcribes locally (whisper.cpp, audio never leaves your machine), keeps the **last clean take of every line**, removes false starts, restarts, stutters and dead air, and lists everything it removed |
| 3 | **Design** | Breaks down reference videos (stills at scene changes, 10 fps motion strips, measured palette), then plans a beat map: every idea in the script and what is on screen while it is said — *one idea, one graphic, on screen long enough to read* |
| 4 | **Motion graphics** | Builds a [HyperFrames](https://github.com/heygen-com/hyperframes) project from the beat map. The camera lives *inside* the composition: full frame, shrunk into a card, a round bubble in the corner, a punch-in, or gone. Titles appear word by word as they are spoken. Custom graphics are written by cheaper sub-agents in parallel. Storyboard first, then a half-size draft, full size only after you approve |
| 5 | **Review** | Samples **10 frames per second** and hunts the six classic mistakes, then makes Claude look at contact sheets like a person would |
| 6 | **Notes** | Every note you give goes in as a note, gets fixed, and then Claude finds the rule that *should have prevented it* and rewrites it. A note cannot be closed until a rule file changed. `lernlog.md` keeps the history |

The approach is inspired by Duncan Rogoff's video
["I taught Claude how to edit videos and it's INSANE"](https://www.youtube.com/watch?v=REAOFI534lk).
This is an independent implementation, not affiliated with him.

## The six mistakes Job 5 looks for

| Mistake | How it is measured |
|---|---|
| An animation plays twice | opacity of every element of every graphic, sampled from the composition's timeline |
| A graphic flashes for a split second | visible runs shorter than 0.5 s |
| Text lands too late or leaves too early to read | reading time vs. visible time, distance to the spoken anchor word |
| A graphic sits on the face | graphic rectangles vs. the detected face, transformed through the camera's card/bubble geometry |
| A word said twice in a row | the finished audio is transcribed again; duplicate words, word pairs, repeated sentences |
| Lips drift away from the voice | audio and picture of the cut are located against the raw footage at 40 points (cross-correlation / frame matching, ms-exact); the render must match the cut frame for frame |

Plus: WCAG contrast of all text against the real background (`hyperframes check`),
single-frame glitches across every frame, black frames. Then Claude views one contact
sheet per beat and writes a verdict for each beat — a green report is not "done".

## Requirements

Tested on Linux (Arch). You need:

- Python 3.10+ with `numpy`
- `ffmpeg`/`ffprobe`, `yt-dlp`, Node.js 22+ (for HyperFrames via `npx`), Chromium or Chrome
- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) with the models `ggml-large-v3.bin` and `ggml-small.bin`
- `uv` (optional, used to create the small OpenCV venv for face detection)

## Install

```bash
git clone https://github.com/bestuserever121/schnittmeister ~/.claude/skills/schnittmeister
python3 ~/.claude/skills/schnittmeister/scripts/sm.py einrichten --holen
```

`einrichten` checks everything and installs nothing except, with `--holen`, the fonts
(Poppins, Instrument Serif, JetBrains Mono — OFL, from google/fonts), GSAP (from
jsdelivr) and the OpenCV venv. Paths that differ on your machine go into
`~/.config/schnittmeister/config.json`:

```json
{
  "whisper": "~/src/whisper.cpp/build/bin/whisper-cli",
  "modelle": "~/.local/share/whisper-models",
  "whisper_gpu": "~/src/whisper.cpp/build-vk/bin/whisper-cli",
  "whisper_gpu_geraet": "1",
  "hyperframes": "~/src/hyperframes/packages/cli/bin/hyperframes.mjs",
  "jobs": "~/Videos/schnittmeister"
}
```

Without `hyperframes`, the skill runs exactly the version it was tested with:
`npx hyperframes@0.8.4`.

## Use

In Claude Code, say "schneide mein Video" / "edit my raw footage", or run `/schnittmeister`.
By hand:

```bash
sm=~/.claude/skills/schnittmeister/scripts/sm.py
python3 $sm neu ~/Videos/raw.mp4 my-video --sprache en --vokabular "Claude,HyperFrames"
python3 $sm schnitt my-video            # job 2, then read schnitt/schnittbericht.md
python3 $sm beatmap my-video entwurf    # job 3: fill beatmap.json, then:
python3 $sm beatmap my-video pruefen
python3 $sm bauen my-video && python3 $sm storyboard my-video   # job 4
python3 $sm rendern my-video            # half-size draft, at most 4 renders at once
python3 $sm pruefen my-video            # job 5
python3 $sm notiz my-video "the title flashes at 1:23" --bei 1:23   # job 6
python3 $sm rendern my-video --final
```

Claude stops twice to show you something — the storyboard and the draft — and drives
everything else on its own.

## Language

The instructions (`SKILL.md`, `regeln/`) and the command names are German. Claude reads
them fine whatever language you talk to it in, and the videos can be in any language
whisper understands.

## Layout

```
SKILL.md          the six jobs, the two approvals, the model split
regeln/           the rulebook, one file per job; rules carry IDs like [4-01]
lernlog.md        every note or review finding that changed a rule
bibliothek/       hook library, design guide + style, reusable graphics
scripts/sm.py     the command line; everything else in scripts/ is called from it
```

## License

MIT. Fonts (SIL Open Font License) and GSAP (its own license) are downloaded by
`sm.py einrichten --holen` and are not part of this repository.
