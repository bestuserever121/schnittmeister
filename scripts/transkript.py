"""Job 2a: Transkription mit Wortzeiten. Genau einmal je Rohdatei.

whisper.cpp large-v3, lokal, kostenlos. Der Ton verlaesst den Rechner nicht.

Zwei Dinge sind fuer den Rohschnitt entscheidend:
  * Wortzeiten: --max-len 1 nur zusammen mit --split-on-word, sonst zerfaellt
    der Text in Subwort-Stuecke ("Pr üf ungs"). Gegen das Signal gemessen liegen
    die Zeiten auf ~50 ms; nur das erste Wort nach langer Stille wird zu frueh
    gestempelt (es schluckt die Stille) - deshalb misst der Schnitt Pausen am Ton.
  * Namen und Fachwoerter ("Claude", "HyperFrames") in job.json unter
    "vokabular" eintragen - sie gehen in den Prompt. Sonst hoert whisper "quad".
  * Versprecher muessen im Text STEHEN BLEIBEN. whisper glaettet gern: ein
    abgebrochener Satzanfang verschwindet aus der Abschrift, obwohl er im Ton ist.
    Ein Anfangsprompt mit Stotterern ("ich– ich wollte, äh") haelt whisper beim
    woertlichen Abschreiben. -mc 0 verhindert Wiederholschleifen bei langem Ton.
"""
import re
import tempfile
from pathlib import Path

from gemeinsam import (MODELLE, WHISPER_CPU, WHISPER_GPU, WHISPER_GPU_GERAET, fehler,
                       json_lesen, json_schreiben, lauf, medien_info)

PROMPT = {
    "de": "Ähm, also, ich– ich wollte, äh, sagen, dass– dass das so nicht geht. Okay, nochmal.",
    "en": "Um, so, I– I wanted to, uh, say that– that it doesn't work like that. Okay, again.",
}
GPU_AB_SEKUNDEN = 150.0   # darunter lohnt der Shader-Anlauf (~150 s) der GPU nicht


def sprache_erkennen(wav: Path) -> str:
    modell = MODELLE / "ggml-small.bin"
    if not modell.exists():
        modell = MODELLE / "ggml-large-v3.bin"
    p = lauf([WHISPER_CPU, "-m", modell, "-f", wav, "-l", "auto", "-dl", "-np"], pruefen=False)
    m = re.search(r"auto-detected language:\s*(\w+)", (p.stderr or "") + (p.stdout or ""))
    return m.group(1) if m else "de"


def whisper(wav: Path, sprache: str, gpu: bool, modell="ggml-large-v3.bin", vokabular=None):
    pfad = MODELLE / modell
    if not pfad.exists():
        fehler(f"whisper-Modell fehlt: {pfad}")
    exe = WHISPER_GPU if gpu and WHISPER_GPU.exists() else WHISPER_CPU
    if not exe.exists():
        fehler(f"whisper-cli fehlt: {exe}")
    with tempfile.TemporaryDirectory(dir=wav.parent) as tmp:      # nicht /tmp (tmpfs)
        aus = Path(tmp) / "t"
        cmd = [exe, "-m", pfad, "-f", wav, "-l", sprache, "-np",
               "--max-len", "1", "--split-on-word", "-mc", "0", "-oj", "-of", aus]
        # -dtw liefert in diesem Build bei --max-len 1 nur t_dtw=-1: weggelassen.
        prompt = " ".join(x for x in (PROMPT.get(sprache, ""), ", ".join(vokabular or [])) if x)
        if prompt:
            cmd += ["--prompt", prompt, "--carry-initial-prompt"]
        if exe == WHISPER_GPU and WHISPER_GPU_GERAET is not None:
            cmd += ["-dev", str(WHISPER_GPU_GERAET)]   # z. B. "1", wenn Geraet 0 die iGPU ist
        lauf(cmd)
        roh = json_lesen(Path(str(aus) + ".json"))
    worte = []
    for s in roh.get("transcription", []):
        text = s["text"].strip()
        if not text or text.startswith("[") or text.startswith("("):
            continue
        worte.append({"w": text, "von": round(s["offsets"]["from"] / 1000.0, 3),
                      "bis": round(s["offsets"]["to"] / 1000.0, 3)})
    return worte


def halluzination(worte):
    """Ohne Sprache erfindet whisper Text - typisch endlose Wiederholungen."""
    if len(worte) < 6:
        return []
    t = [norm(w["w"]) for w in worte]
    warn = []
    haeufig = max(set(t), key=t.count)
    if t.count(haeufig) / len(t) > 0.30:
        warn.append(f'"{haeufig}" macht {100 * t.count(haeufig) / len(t):.0f}% aller Woerter aus')
    if len(set(t)) / len(t) < 0.25:
        warn.append(f"nur {len(set(t))} verschiedene Woerter bei {len(t)}")
    return warn


def norm(w):
    return re.sub(r"[^\wäöüß']", "", w.lower())


def transkribieren(job, neu=False, gpu=None):
    ziel = job.p("transkript", "worte.json")
    if ziel.exists() and not neu:
        print(f"  Transkript liegt vor ({ziel.relative_to(job.o)}), wird nie neu erzeugt")
        return json_lesen(ziel)["worte"]
    roh = job.roh
    info = medien_info(roh)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    wav = job.p("transkript", "ton16k.wav")
    lauf(["ffmpeg", "-v", "error", "-y", "-i", roh, "-ac", "1", "-ar", "16000",
          "-c:a", "pcm_s16le", wav])
    sprache = job.cfg.get("sprache", "auto")
    if sprache == "auto":
        sprache = sprache_erkennen(wav)
        job.cfg["sprache"] = sprache
        job.speichern()
        print(f"  Sprache erkannt: {sprache}")
    if gpu is None:
        gpu = info["dauer"] > GPU_AB_SEKUNDEN and WHISPER_GPU.exists()
    print(f"  transkribiere {info['dauer']:.0f} s mit large-v3 auf {'GPU' if gpu else 'CPU'} "
          f"(CPU braucht etwa das Doppelte der Laufzeit) ...")
    worte = whisper(wav, sprache, gpu, vokabular=job.cfg.get("vokabular"))
    json_schreiben(ziel, {"quelle": roh.name, "sprache": sprache, "motor": "whisper large-v3",
                          "worte": worte})
    print(f"  {len(worte)} Woerter -> {ziel.relative_to(job.o)}")
    for w in halluzination(worte):
        print(f"  ACHTUNG Halluzinationsverdacht: {w}")
    return worte


def importieren(job, datei):
    """Vorhandene Abschrift uebernehmen statt neu zu transkribieren - z. B. eine
    ElevenLabs-Scribe-Abschrift desselben Tons (bei Kinderstimmen und Durcheinander
    deutlich besser als whisper). Format: Scribe-JSON ({"words": [{"text","start","end",
    "type"}]}) oder eine Liste [{"w","von","bis"}]. Pruefen, dass es derselbe Ton ist!"""
    from gemeinsam import json_lesen as lesen
    roh = lesen(datei)
    if isinstance(roh, dict) and "words" in roh:
        worte = [{"w": x["text"].strip(), "von": round(float(x["start"]), 3), "bis": round(float(x["end"]), 3)}
                 for x in roh["words"] if x.get("type") == "word" and x.get("text", "").strip()]
        motor = "ElevenLabs Scribe (importiert)"
        sprache = (roh.get("language_code") or job.cfg.get("sprache") or "de")[:2]
    elif isinstance(roh, list):
        worte = [{"w": x["w"], "von": float(x["von"]), "bis": float(x["bis"])} for x in roh]
        motor, sprache = "importiert", job.cfg.get("sprache", "de")
    else:
        fehler("unbekanntes Abschrift-Format")
    dauer = medien_info(job.roh)["dauer"]
    if worte and worte[-1]["bis"] > dauer + 1.0:
        fehler(f"Abschrift reicht bis {worte[-1]['bis']:.1f} s, das Rohmaterial ist {dauer:.1f} s - anderer Ton?")
    ziel = job.p("transkript", "worte.json")
    json_schreiben(ziel, {"quelle": job.roh.name, "sprache": sprache, "motor": motor,
                          "importiert_aus": str(datei), "worte": worte})
    if job.cfg.get("sprache") in (None, "auto"):
        job.cfg["sprache"] = sprache
        job.speichern()
    print(f"  {len(worte)} Woerter aus {Path(datei).name} uebernommen ({motor}) -> transkript/worte.json")
    for w in halluzination(worte):
        print(f"  ACHTUNG: {w}")
