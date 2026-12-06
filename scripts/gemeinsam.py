"""Gemeinsame Helfer fuer alle Schnittmeister-Befehle.

Nur Standardbibliothek. numpy wird dort importiert, wo es gebraucht wird.
"""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SKRIPTE = SKILL / "scripts"
VORLAGEN = SKRIPTE / "vorlagen"
REGELN = SKILL / "regeln"
BIBLIOTHEK = SKILL / "bibliothek"
LERNLOG = SKILL / "lernlog.md"

# Einstellungen je Rechner: Umgebungsvariable > ~/.config/schnittmeister/config.json > Automatik.
#   {"jobs": "~/Videos/schnittmeister", "whisper": "/pfad/whisper-cli",
#    "whisper_gpu": "/pfad/build-vk/bin/whisper-cli", "whisper_gpu_geraet": "1",
#    "modelle": "~/.local/share/whisper-models", "hyperframes": "/pfad/hyperframes.mjs",
#    "chromium": "chromium"}
KONFIG_DATEI = Path(os.environ.get("SCHNITTMEISTER_KONFIG",
                                   Path.home() / ".config" / "schnittmeister" / "config.json"))
try:
    KONFIG = json.loads(KONFIG_DATEI.read_text(encoding="utf-8")) if KONFIG_DATEI.exists() else {}
except json.JSONDecodeError:
    KONFIG = {}


def einstellung(schluessel, umgebung, standard=None):
    wert = os.environ.get(umgebung) or KONFIG.get(schluessel)
    if isinstance(wert, str):
        wert = os.path.expanduser(wert)
    return wert if wert not in (None, "") else standard


def _whisper_finden():
    for kand in (shutil.which("whisper-cli"), Path.home() / ".local/src/whisper.cpp/build/bin/whisper-cli",
                 "/usr/local/bin/whisper-cli"):
        if kand and Path(kand).exists():
            return Path(kand)
    return Path("whisper-cli")


JOBS = Path(einstellung("jobs", "SCHNITTMEISTER_JOBS", Path.home() / "Videos" / "schnittmeister"))
WHISPER_CPU = Path(einstellung("whisper", "SCHNITTMEISTER_WHISPER", _whisper_finden()))
WHISPER_GPU = Path(einstellung("whisper_gpu", "SCHNITTMEISTER_WHISPER_GPU", "/nicht/gesetzt"))
WHISPER_GPU_GERAET = einstellung("whisper_gpu_geraet", "SCHNITTMEISTER_WHISPER_GPU_GERAET")
MODELLE = Path(einstellung("modelle", "SCHNITTMEISTER_MODELLE", Path.home() / ".local/share/whisper-models"))
# HyperFrames: lokaler Klon, wenn angegeben, sonst genau die gepruefte Fassung ueber npx
HF_LOKAL = einstellung("hyperframes", "SCHNITTMEISTER_HF")
HF_FASSUNG = "0.8.4"
HF = Path(HF_LOKAL) if HF_LOKAL else None
CHROMIUM = einstellung("chromium", "CHROMIUM") or next(
    (c for c in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable") if shutil.which(c)),
    "chromium")
VENV_PY = Path.home() / ".cache/schnittmeister/venv/bin/python"

# Hoechstens so viele Renders gleichzeitig. Neun parallele Renders haben im
# Vorbild den Rechner ausgereizt und sich gegenseitig abgebrochen.
MAX_RENDER = int(os.environ.get("SCHNITTMEISTER_MAX_RENDER", "4"))

VIDEO_ENDUNGEN = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi"}


def fehler(text, code=1):
    print(f"FEHLER: {text}", file=sys.stderr)
    sys.exit(code)


def lauf(cmd, pruefen=True, **kw):
    """Befehl ausfuehren; bei Fehler mit dem Ende von stderr abbrechen."""
    cmd = [str(c) for c in cmd]
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if pruefen and p.returncode != 0:
        fehler(f"{' '.join(cmd[:5])} ... (Code {p.returncode})\n{(p.stderr or p.stdout or '')[-1500:]}")
    return p


def hf_befehl(*args):
    """HyperFrames-Aufruf: lokaler Klon oder `npx hyperframes@0.8.4` (die hier gepruefte
    Fassung; neuere haben andere Render-Optionen). Die Umgebung (hf_umgebung) entfernt
    GEMINI_API_KEY: `snapshot` schickt sonst Bilder an Gemini."""
    if HF:
        return ["node", str(HF), *[str(a) for a in args]]
    return ["npx", "--yes", f"hyperframes@{HF_FASSUNG}", *[str(a) for a in args]]


def hf_umgebung():
    env = dict(os.environ)
    env.pop("GEMINI_API_KEY", None)
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    env["DO_NOT_TRACK"] = "1"
    env["CHROMIUM"] = CHROMIUM
    return env


def ffprobe_json(pfad):
    p = lauf(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
              "-show_streams", pfad])
    return json.loads(p.stdout)


def medien_info(pfad):
    """Dauer, Bildmasse (gedreht beruecksichtigt), Bildrate, Ton ja/nein."""
    d = ffprobe_json(pfad)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    info = {"dauer": float(d["format"].get("duration", 0) or 0), "ton": a is not None}
    if v:
        b, h = int(v["width"]), int(v["height"])
        drehung = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                drehung = int(float(sd["rotation"]))
        if "rotate" in (v.get("tags") or {}):
            drehung = int(v["tags"]["rotate"])
        if abs(drehung) % 180 == 90:
            b, h = h, b
        def rate(txt):
            n, dd = (txt or "0/1").split("/")
            return float(n) / float(dd) if float(dd) else 0.0
        fps = rate(v.get("r_frame_rate"))
        if not (1 < fps <= 61):
            fps = rate(v.get("avg_frame_rate")) or 30.0
        # Auf die NAECHSTE gaengige Rate schnappen (nicht die erste in der Liste:
        # sonst wurde aus 30/1 der Wert 29,97 und alle 33 s fiel ein Bild weg)
        gaengig = (23.976, 24, 25, 29.97, 30, 50, 59.94, 60)
        nah = min(gaengig, key=lambda z: abs(fps - z))
        if abs(fps - nah) < 0.02 * nah:
            fps = nah
        if fps > 61:
            fps = 30.0
        info.update({"breite": b, "hoehe": h, "fps": fps})
    return info


def dauer(pfad):
    return medien_info(pfad)["dauer"]


def zeit_text(s):
    s = max(0.0, float(s))
    m, r = divmod(s, 60)
    return f"{int(m):02d}:{r:05.2f}"


def zeit_lesen(t):
    """'83.2', '1:23.2', '01:23' -> Sekunden."""
    t = str(t).strip()
    teile = t.split(":")
    s = 0.0
    for x in teile:
        s = s * 60 + float(x)
    return s


def bildraster(t, fps, runden="nah"):
    s = 1.0 / fps
    if runden == "ab":
        return math.floor(t / s + 1e-6) * s
    if runden == "auf":
        return math.ceil(t / s - 1e-6) * s
    return round(t / s) * s


def json_lesen(pfad, sonst=None):
    pfad = Path(pfad)
    if not pfad.exists():
        return sonst
    return json.loads(pfad.read_text(encoding="utf-8"))


def json_schreiben(pfad, daten):
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(pfad.suffix + ".tmp")
    tmp.write_text(json.dumps(daten, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(pfad)


# --- Jobordner -------------------------------------------------------------

class Job:
    """Ein Video = ein Ordner. Alles, was zu einem Video gehoert, liegt darin."""

    def __init__(self, ordner):
        self.o = Path(ordner).expanduser().resolve()
        if not (self.o / "job.json").exists():
            fehler(f"kein Jobordner: {self.o} (job.json fehlt). Anlegen mit: sm.py neu <video> <name>")
        self.cfg = json_lesen(self.o / "job.json")

    def speichern(self):
        json_schreiben(self.o / "job.json", self.cfg)

    def p(self, *teile):
        return self.o.joinpath(*teile)

    @property
    def roh(self):
        dateien = sorted(f for f in (self.o / "roh").iterdir() if f.suffix.lower() in VIDEO_ENDUNGEN)
        if not dateien:
            fehler(f"kein Rohmaterial in {self.o / 'roh'}")
        return dateien[0]

    @property
    def hochformat(self):
        return self.cfg.get("format") == "9x16"

    @property
    def masse(self):
        return (1080, 1920) if self.hochformat else (1920, 1080)


def job_finden(arg):
    """Name, Pfad oder '.' -> Job."""
    p = Path(arg).expanduser()
    if (p / "job.json").exists():
        return Job(p)
    if (JOBS / arg / "job.json").exists():
        return Job(JOBS / arg)
    fehler(f"Job nicht gefunden: {arg} (gesucht in . und {JOBS})")


def werkzeuge_pruefen(*namen):
    fehlt = [n for n in namen if not shutil.which(n)]
    if fehlt:
        fehler(f"fehlt: {', '.join(fehlt)}")
