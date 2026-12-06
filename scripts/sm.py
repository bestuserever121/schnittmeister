#!/usr/bin/env python3
"""Schnittmeister - Claude schneidet Videos in sechs Jobs.

  sm.py einrichten [--holen]               Voraussetzungen pruefen (--holen: Schriften, GSAP, OpenCV)
  sm.py neu <video> <name> [--sprache de]  Jobordner anlegen, Rohdatei KOPIEREN
  sm.py status <job>                       wo der Job steht, was als Naechstes kommt

  Job 1 Skript    sm.py ausreisser <kanal-url> [...]   Videos, die ihren Kanal schlagen + Hooks holen
  Job 2 Schnitt   sm.py schnitt <job> [--trocken]       transkribieren, Takes waehlen, schneiden
                  sm.py hoeren <job> <sek> [--dauer 4]  Stelle im Rohmaterial woertlich nachhoeren
                  sm.py abschrift <job> <scribe.json>   vorhandene Abschrift desselben Tons uebernehmen
                  sm.py untertitel <job> <liste.json>   gepruefte Untertitel (Text) statt der Abschrift
  Job 3 Design    sm.py referenz <url|datei> [--name x] Standbilder einer Vorlage fuer den Leitfaden
                  sm.py beatmap <job> entwurf|pruefen   die Karte: jede Idee und was dabei zu sehen ist
                  sm.py beatmap <job> anpassen          nach neuem Schnitt an die neue Zeitachse anlegen
  Job 4 Grafik    sm.py bauen <job>                     HyperFrames-Projekt aus der Beatmap
                  sm.py storyboard <job>                ein Standbild je Beat, VOR jedem Video
                  sm.py rendern <job> [--final]         Abschnitte rendern (max. 4 gleichzeitig)
  Job 5 Pruefung  sm.py pruefen <job>                   10 Bilder je Sekunde, sechs Fehlerarten
  Job 6 Notizen   sm.py notiz <job> "text" [--bei 1:23] Notiz aufnehmen
                  sm.py notizen <job>                   offene Notizen
                  sm.py erledigt <job> N-003 --regel 4-07 --fix "..."   Notiz -> Regel (oder --leitfaden)
                  sm.py rueckfrage <job> N-003 "Gemessen ... welche Stelle?" nicht nachvollziehbar

Jobs liegen unter $SCHNITTMEISTER_JOBS (Standard ~/Videos/schnittmeister).
"""
import argparse
import shutil
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemeinsam import (HF, JOBS, VENV_PY, WHISPER_CPU, Job, fehler, job_finden,  # noqa: E402
                       json_lesen, json_schreiben, lauf, medien_info, zeit_lesen, zeit_text)


HOLEN = {
    "gsap.min.js": "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js",
    "schriften/Poppins-Medium.ttf": "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Medium.ttf",
    "schriften/Poppins-SemiBold.ttf": "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-SemiBold.ttf",
    "schriften/Poppins-Bold.ttf": "https://github.com/google/fonts/raw/main/ofl/poppins/Poppins-Bold.ttf",
    "schriften/InstrumentSerif-Italic.ttf":
        "https://github.com/google/fonts/raw/main/ofl/instrumentserif/InstrumentSerif-Italic.ttf",
    "schriften/JetBrainsMono-Variable.ttf":
        "https://github.com/google/fonts/raw/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
    "schriften/Caveat-Variable.ttf":       # Handschrift fuer Notizen (Tafel, Randnotizen)
        "https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf",
}


def cmd_einrichten(a):
    """Prueft alles, installiert nichts ausser (mit --holen) Schriften, GSAP und dem OpenCV-venv."""
    import urllib.request
    from gemeinsam import CHROMIUM, HF_FASSUNG, KONFIG_DATEI, MODELLE, VORLAGEN
    ok = True
    def zeile(gut, text):
        print(f"  {'ok   ' if gut else 'FEHLT'} {text}")
        return gut
    for name in ("ffmpeg", "ffprobe", "node", "yt-dlp"):
        ok &= zeile(bool(shutil.which(name)), name)
    ok &= zeile(bool(shutil.which(CHROMIUM)), f"Chromium ({CHROMIUM})")
    ok &= zeile(WHISPER_CPU.exists(), f"whisper-cli: {WHISPER_CPU}  (whisper.cpp bauen, Pfad in {KONFIG_DATEI})")
    for modell in ("ggml-large-v3.bin", "ggml-small.bin"):
        ok &= zeile((MODELLE / modell).exists(), f"Modell {MODELLE / modell}  (huggingface.co/ggerganov/whisper.cpp)")
    if HF:
        ok &= zeile(HF.exists(), f"HyperFrames (lokal): {HF}")
    else:
        ok &= zeile(bool(shutil.which("npx")), f"HyperFrames ueber npx hyperframes@{HF_FASSUNG}")
    try:
        import numpy  # noqa: F401
        zeile(True, "numpy")
    except ImportError:
        ok &= zeile(False, "numpy  (python3 -m pip install --user numpy)")
    fehlend = [n for n in HOLEN if not (VORLAGEN / n).exists()]
    if fehlend and a.holen:
        for name in fehlend:
            ziel = VORLAGEN / name
            ziel.parent.mkdir(parents=True, exist_ok=True)
            print(f"  hole {name} ...")
            anfrage = urllib.request.Request(HOLEN[name], headers={"User-Agent": "schnittmeister"})
            with urllib.request.urlopen(anfrage, timeout=60) as r:
                ziel.write_bytes(r.read())
        fehlend = []
    ok &= zeile(not fehlend, "Schriften + GSAP" + (f"  (fehlen: {', '.join(fehlend)} -> sm.py einrichten --holen)"
                                                    if fehlend else ""))
    if not VENV_PY.exists() and a.holen:
        print("  lege ~/.cache/schnittmeister/venv mit OpenCV an (Gesichtserkennung) ...")
        venv = VENV_PY.parents[1]
        venv.parent.mkdir(parents=True, exist_ok=True)
        if shutil.which("uv"):
            lauf(["uv", "venv", "-q", "--python", "3.13", venv])
            lauf(["uv", "pip", "install", "-q", "--python", VENV_PY, "opencv-python-headless<5", "numpy"])
        else:
            lauf([sys.executable, "-m", "venv", venv])
            lauf([VENV_PY, "-m", "pip", "install", "-q", "opencv-python-headless<5", "numpy"])
    r = lauf([VENV_PY, "-c", "import cv2;print(cv2.__version__)"], pruefen=False) if VENV_PY.exists() else None
    ok &= zeile(bool(r and r.returncode == 0), "OpenCV-venv" + ("" if r and r.returncode == 0
                                                               else "  (sm.py einrichten --holen)"))
    print("\nbereit" if ok else "\nes fehlt etwas (siehe oben)")


def cmd_neu(a):
    quelle = Path(a.video).expanduser().resolve()
    if not quelle.exists():
        fehler(f"gibt es nicht: {quelle}")
    ordner = JOBS / a.name
    if (ordner / "job.json").exists():
        fehler(f"Job gibt es schon: {ordner}")
    (ordner / "roh").mkdir(parents=True, exist_ok=True)
    ziel = ordner / "roh" / quelle.name
    print(f"  kopiere {quelle.name} (Original bleibt, wo es ist) ...")
    shutil.copy2(quelle, ziel)
    info = medien_info(ziel)
    fmt = a.format if a.format != "auto" else ("9x16" if info["hoehe"] > info["breite"] else "16x9")
    cfg = {"name": a.name, "angelegt": date.today().isoformat(), "sprache": a.sprache,
           "format": fmt, "fps": info["fps"], "untertitel": (fmt == "9x16") if a.untertitel == "auto"
           else a.untertitel == "ja",
           "vokabular": [v.strip() for v in a.vokabular.split(",") if v.strip()], "stand": {}}
    json_schreiben(ordner / "job.json", cfg)
    (ordner / "notizen.md").write_text(f"# Notizen — {a.name}\n\n", encoding="utf-8")
    print(f"  Job angelegt: {ordner}")
    print(f"  {info['breite']}x{info['hoehe']} @ {info['fps']:g} fps, {zeit_text(info['dauer'])}, "
          f"Format {fmt}, Untertitel {'ja' if cfg['untertitel'] else 'nein'}")
    print(f"  weiter mit: sm.py schnitt {a.name}")


def cmd_status(a):
    job = job_finden(a.job)
    st = job.cfg.get("stand", {})
    schritte = [
        ("1 Skript", job.p("skript.md").exists(), "skript.md (optional, wenn schon gedreht)"),
        ("2 Schnitt", job.p("schnitt", "schnitt.mp4").exists(), "sm.py schnitt"),
        ("3 Design", job.p("beatmap.json").exists() and st.get("beatmap_ok"), "Leitfaden + sm.py beatmap entwurf/pruefen"),
        ("4 Grafik", job.p("render", "entwurf.mp4").exists() or job.p("render", "final.mp4").exists(),
         "sm.py bauen -> storyboard -> rendern"),
        ("5 Pruefung", job.p("pruefung", "bericht.md").exists() and job.p("pruefung", "urteil.md").exists()
         and ": ?" not in job.p("pruefung", "urteil.md").read_text(encoding="utf-8"),
         "sm.py pruefen, dann jeden Bogen ansehen und urteil.md ausfuellen"),
        ("6 Notizen", True, "sm.py notiz / erledigt"),
    ]
    print(f"Job {job.cfg['name']}  ({job.o})")
    for name, fertig, wie in schritte:
        print(f"  [{'x' if fertig else ' '}] {name:11s} {'' if fertig else '-> ' + wie}")
    urteil = job.p("pruefung", "urteil.md")
    if urteil.exists():
        txt = urteil.read_text(encoding="utf-8")
        offen_u = txt.count(": ?")
        fehler_u = txt.count("FEHLER")
        if offen_u or fehler_u:
            print(f"  Urteil: {offen_u} Beat(s) noch nicht angesehen, {fehler_u} mit FEHLER")
    from notizen import offene
    off = offene(job)
    if off:
        print(f"  {len(off)} offene Notiz(en): " + ", ".join(n["id"] for n in off))
    from notizen import alle
    for n in alle(job):
        if n["status"] == "rueckfrage":
            frage = n["text"].split("**Rueckfrage:**")[-1].strip().splitlines()[0]
            print(f"  RUECKFRAGE an den Nutzer ({n['id']}): {frage}")
    final = job.p("render", "final.mp4")
    if final.exists():
        neuer = [q for q in (job.p("beatmap.json"), job.p("schnitt", "schnitt.mp4"),
                             *job.p("hf", "grafiken").glob("*.html"))
                 if q.exists() and q.stat().st_mtime > final.stat().st_mtime]
        print(f"  Endfassung: {final}" + ("  (VERALTET - seitdem geaendert: "
              + ", ".join(q.name for q in neuer) + " -> sm.py rendern <job> --final)" if neuer else ""))


def cmd_schnitt(a):
    from schnitt import schneiden
    from transkript import transkribieren
    job = job_finden(a.job)
    if a.neu_transkribieren:
        transkribieren(job, neu=True, gpu=a.gpu)
    elif a.gpu is not None:
        transkribieren(job, gpu=a.gpu)
    schneiden(job, trocken=a.trocken)


def cmd_abschrift(a):
    from transkript import importieren
    importieren(job_finden(a.job), Path(a.datei).expanduser())


def cmd_untertitel(a):
    """Gepruefte Untertitel uebernehmen: [{"von", "bis", "text"}] in Rohzeiten."""
    job = job_finden(a.job)
    cues = json_lesen(Path(a.datei).expanduser())
    if not isinstance(cues, list) or not all({"von", "bis", "text"} <= set(c) for c in cues):
        fehler('Format: [{"von": 1.0, "bis": 2.5, "text": "..."}] (Zeiten im Rohmaterial)')
    json_schreiben(job.p("transkript", "untertitel_geprueft.json"), cues)
    print(f"  {len(cues)} gepruefte Untertitelzeilen uebernommen - Text daraus, Zeiten aus der Abschrift")


def cmd_hoeren(a):
    """Eine Stelle im Rohmaterial einzeln nachhoeren - woertlich, mit Stotterern."""
    import tempfile
    from transkript import whisper
    job = job_finden(a.job)
    t0 = max(0.0, zeit_lesen(a.sek) - 0.5)
    with tempfile.TemporaryDirectory(dir=job.p("transkript")) as tmp:
        wav = Path(tmp) / "stelle.wav"
        lauf(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.2f}", "-t", f"{a.dauer + 1:.2f}",
              "-i", job.roh, "-ac", "1", "-ar", "16000", wav])
        worte = whisper(wav, job.cfg.get("sprache", "de") if job.cfg.get("sprache") != "auto" else "de",
                        gpu=False)
    print(f"{zeit_text(t0)} ... {zeit_text(t0 + a.dauer + 1)}:")
    print("  " + " ".join(f"{w['w']}" for w in worte))


def cmd_ausreisser(a):
    from kanal import ausreisser
    ausreisser(a.kanaele, top=a.top, anzahl=a.anzahl, faktor=a.faktor)


def cmd_referenz(a):
    from referenz import referenz
    referenz(a.quelle, name=a.name, max_bilder=a.bilder)


def cmd_beatmap(a):
    import beatmap
    job = job_finden(a.job)
    if a.aktion == "entwurf":
        beatmap.entwurf(job, ueberschreiben=a.ueberschreiben)
    elif a.aktion == "anpassen":
        sys.exit(0 if beatmap.anpassen(job) else 1)
    else:
        sys.exit(0 if beatmap.pruefen(job) else 1)


def cmd_bauen(a):
    import bauen
    job = job_finden(a.job)
    bauen.bauen(job, skala=1.0 if a.final else 0.5)


def cmd_storyboard(a):
    import rendern
    rendern.storyboard(job_finden(a.job), nur=a.nur)


def cmd_rendern(a):
    import rendern
    rendern.rendern(job_finden(a.job), final=a.final, nur=a.nur, max_parallel=a.max)


def cmd_pruefen(a):
    import pruefen
    job = job_finden(a.job)
    sys.exit(0 if pruefen.pruefen(job, final=a.final, schnell=a.schnell) else 1)


def cmd_notiz(a):
    import notizen
    notizen.aufnehmen(job_finden(a.job), a.text, bei=a.bei)


def cmd_notizen(a):
    import notizen
    notizen.zeigen(job_finden(a.job), alle=a.alle)


def cmd_erledigt(a):
    import notizen
    if not a.regel and not a.leitfaden:
        fehler("--regel <ID> oder --leitfaden angeben")
    notizen.erledigen(job_finden(a.job), a.id, regel=a.regel, fix=a.fix, leitfaden=a.leitfaden)


def cmd_rueckfrage(a):
    import notizen
    notizen.rueckfragen(job_finden(a.job), a.id, a.frage)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="befehl", required=True)

    s = sub.add_parser("einrichten"); s.add_argument("--holen", action="store_true",
                                                     help="Schriften, GSAP und OpenCV-venv nachladen")
    s.set_defaults(f=cmd_einrichten)
    s = sub.add_parser("neu"); s.add_argument("video"); s.add_argument("name")
    s.add_argument("--sprache", default="auto", help="de | en | auto")
    s.add_argument("--format", default="auto", choices=["auto", "16x9", "9x16"])
    s.add_argument("--untertitel", default="auto", choices=["auto", "ja", "nein"])
    s.add_argument("--vokabular", default="", help="Namen/Fachwoerter, kommagetrennt: 'Claude,HyperFrames'")
    s.set_defaults(f=cmd_neu)
    s = sub.add_parser("status"); s.add_argument("job"); s.set_defaults(f=cmd_status)

    s = sub.add_parser("ausreisser"); s.add_argument("kanaele", nargs="+")
    s.add_argument("--top", type=int, default=3); s.add_argument("--anzahl", type=int, default=30)
    s.add_argument("--faktor", type=float, default=1.5); s.set_defaults(f=cmd_ausreisser)

    s = sub.add_parser("schnitt"); s.add_argument("job"); s.add_argument("--trocken", action="store_true")
    s.add_argument("--neu-transkribieren", action="store_true")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--gpu", dest="gpu", action="store_true", default=None)
    g.add_argument("--cpu", dest="gpu", action="store_false")
    s.set_defaults(f=cmd_schnitt)
    s = sub.add_parser("abschrift"); s.add_argument("job"); s.add_argument("datei")
    s.set_defaults(f=cmd_abschrift)
    s = sub.add_parser("untertitel"); s.add_argument("job"); s.add_argument("datei")
    s.set_defaults(f=cmd_untertitel)
    s = sub.add_parser("hoeren"); s.add_argument("job"); s.add_argument("sek")
    s.add_argument("--dauer", type=float, default=4.0); s.set_defaults(f=cmd_hoeren)

    s = sub.add_parser("referenz"); s.add_argument("quelle"); s.add_argument("--name")
    s.add_argument("--bilder", type=int, default=24); s.set_defaults(f=cmd_referenz)
    s = sub.add_parser("beatmap"); s.add_argument("job"); s.add_argument("aktion", choices=["entwurf", "pruefen", "anpassen"])
    s.add_argument("--ueberschreiben", action="store_true"); s.set_defaults(f=cmd_beatmap)

    s = sub.add_parser("bauen"); s.add_argument("job"); s.add_argument("--final", action="store_true")
    s.set_defaults(f=cmd_bauen)
    s = sub.add_parser("storyboard"); s.add_argument("job"); s.add_argument("--nur", help="Beat-IDs, z.B. b03,b04")
    s.set_defaults(f=cmd_storyboard)
    s = sub.add_parser("rendern"); s.add_argument("job"); s.add_argument("--final", action="store_true")
    s.add_argument("--nur", help="Abschnitts-IDs, z.B. s2,s3"); s.add_argument("--max", type=int)
    s.set_defaults(f=cmd_rendern)

    s = sub.add_parser("pruefen"); s.add_argument("job"); s.add_argument("--final", action="store_true")
    s.add_argument("--schnell", action="store_true", help="ohne Nachhoeren per whisper")
    s.set_defaults(f=cmd_pruefen)

    s = sub.add_parser("notiz"); s.add_argument("job"); s.add_argument("text"); s.add_argument("--bei")
    s.set_defaults(f=cmd_notiz)
    s = sub.add_parser("notizen"); s.add_argument("job"); s.add_argument("--alle", action="store_true")
    s.set_defaults(f=cmd_notizen)
    s = sub.add_parser("erledigt"); s.add_argument("job"); s.add_argument("id")
    s.add_argument("--regel", help="ID der neuen/geaenderten Regel, z.B. 4-07")
    s.add_argument("--leitfaden", action="store_true", help="Geschmack: Leitfaden/stil.json geaendert")
    s.add_argument("--fix", required=True, help="was am Video geaendert wurde")
    s.set_defaults(f=cmd_erledigt)
    s = sub.add_parser("rueckfrage"); s.add_argument("job"); s.add_argument("id"); s.add_argument("frage")
    s.set_defaults(f=cmd_rueckfrage)

    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
