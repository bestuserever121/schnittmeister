"""Job 4b: Storyboard und Render.

Reihenfolge, die Zeit und Tokens spart:
  1. storyboard   ein Standbild je Beat, angesehen und abgenommen, BEVOR Video entsteht
  2. rendern      Entwurf in halber Groesse, Abschnitte parallel (hoechstens MAX_RENDER)
  3. rendern --final   erst wenn der ganze Schnitt abgenommen ist, volle Groesse

Der Ton wird nie durch HyperFrames geschleift: das Bild kommt aus den Abschnitten,
der Ton unveraendert aus schnitt.mp4. So kann nichts auseinanderlaufen.
"""
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from beatmap import anker_zeit
from gemeinsam import (MAX_RENDER, fehler, hf_befehl, hf_umgebung, json_lesen, lauf,
                       medien_info, zeit_text)

FPS_RATIONAL = {23.976: "24000/1001", 29.97: "30000/1001", 59.94: "60000/1001"}


def fps_text(fps):
    return FPS_RATIONAL.get(round(fps, 3), str(int(round(fps))))


def sicherstellen_gebaut(job, skala):
    import bauen
    stand = job.cfg.get("stand", {})
    if (not job.p("hf", "index.html").exists() or stand.get("gebaut_skala") != skala
            or not stand.get("lint_ok")):
        print(f"  baue neu mit Skala {skala:g} ...")
        bauen.bauen(job, skala=skala)
    else:
        # Beatmap oder eigene Grafiken neuer als der Bau? Dann neu bauen.
        stand = job.p("hf", "index.html").stat().st_mtime
        from gemeinsam import BIBLIOTHEK, SKRIPTE
        # auch der Bauer selbst und der Stil: wird der Skill verbessert, bauen Jobs neu
        quellen = [job.p("beatmap.json"), job.p("schnitt", "worte.json"), SKRIPTE / "bauen.py",
                   BIBLIOTHEK / "design" / "stil.json", job.p("design", "stil.json")] + \
            list(job.p("hf", "grafiken").glob("*.html"))
        if any(q.exists() and q.stat().st_mtime > stand for q in quellen):
            print("  Beatmap/Grafiken geaendert - baue neu ...")
            bauen.bauen(job, skala=skala)


def lesemoment(b, worte):
    """Wann ein Beat 'fertig aufgebaut' ist: nach Einblenden, vor Ausblenden."""
    g = b.get("grafik") or {}
    start = b["von"]
    if g.get("anker"):
        t = anker_zeit(worte, g["anker"], b["von"], b["bis"])
        start = t if t is not None else start
    return round(min(b["bis"] - 0.45, start + 1.6 if g else (b["von"] + b["bis"]) / 2), 3)


def storyboard(job, nur=None):
    sicherstellen_gebaut(job, job.cfg.get("stand", {}).get("gebaut_skala", 0.5))
    bm = json_lesen(job.p("beatmap.json"))
    worte = json_lesen(job.p("schnitt", "worte.json"))["worte"]
    beats = [b for b in bm["beats"] if not nur or b["id"] in nur.split(",")]
    if nur:
        # Einzelne Beats (eine neue Grafik pruefen): fuenf Bilder je Beat, damit
        # Auftritt, Aufbau und Stand vor dem Abgang zu sehen sind.
        einzeln = []
        for b in beats:
            d = b["bis"] - b["von"]
            for k, t in enumerate([b["von"] + 0.2, b["von"] + 0.6, b["von"] + d * 0.45,
                                   lesemoment(b, worte), b["bis"] - 0.45]):
                einzeln.append(dict(b, id=f"{b['id']}·{k + 1}", _t=round(t, 3)))
        beats = einzeln
    zeiten = [b.get("_t") or lesemoment(b, worte) for b in beats]
    # Einzelbeats in eigenen Unterordner - ein spaeterer Gesamtlauf loescht sie nicht
    ordner = job.p("storyboard", "einzeln_" + nur.replace(",", "_")) if nur else job.p("storyboard")
    if ordner.exists():
        for alt in list(ordner.glob("*.png")) + list(ordner.glob("storyboard_*.jpg")):
            alt.unlink()
        if (ordner / "roh").exists():
            shutil.rmtree(ordner / "roh")
    roh = ordner / "roh"
    roh.mkdir(parents=True)
    print(f"  {len(beats)} Standbilder ...")
    p = subprocess.run(hf_befehl("snapshot", job.p("hf"), "--at", ",".join(f"{t:.3f}" for t in zeiten),
                                 "--no-end", "-o", roh, "--timeout", "15000"),
                       capture_output=True, text=True, env=hf_umgebung())
    bilder = sorted(roh.glob("*.png"), key=lambda f: [int(x) if x.isdigit() else x
                                                       for x in re.split(r"(\d+)", f.name)])
    if len(bilder) != len(beats):
        fehler(f"snapshot lieferte {len(bilder)} statt {len(beats)} Bilder\n{(p.stdout + p.stderr)[-1200:]}")
    beschriftet = []
    for i, (b, t, bild) in enumerate(zip(beats, zeiten, bilder)):
        g = b.get("grafik") or {}
        zeile1 = f"{b['id']} {zeit_text(t)}  {b.get('modus', 'vollbild')}" + (f" + {g.get('art')}" if g else "")
        zeile2 = (b.get("idee") or "")[:60]
        ziel = ordner / f"{i:03d}_{b['id'].replace('·', '_')}.png"
        vf = (f"scale=640:-2,format=rgb24,pad=iw:ih+64:0:0:color=0x111111,"
              f"drawtext=text='{_esc(zeile1)}':x=12:y=h-56:fontsize=20:fontcolor=white,"
              f"drawtext=text='{_esc(zeile2)}':x=12:y=h-28:fontsize=18:fontcolor=0xbbbbbb")
        lauf(["ffmpeg", "-v", "error", "-y", "-i", bild, "-vf", vf, ziel])
        beschriftet.append(ziel)
    # Boegen zu je 12 (3x4)
    boegen = []
    for k in range(0, len(beschriftet), 12):
        teil = beschriftet[k:k + 12]
        tmp = ordner / f"_bogen{k}"
        tmp.mkdir()
        for j, f in enumerate(teil):
            shutil.copy2(f, tmp / f"{j:02d}.png")
        reihen = (len(teil) + 2) // 3
        # Alle Kacheln im SELBEN Pixelformat (rgb24): wechselt das Format mitten in
        # der Bildfolge, baut ffmpeg den Filtergraphen neu auf und `tile` verliert
        # stillschweigend alle Bilder davor.
        ziel = ordner / f"storyboard_{k // 12 + 1}.jpg"
        lauf(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", tmp / "%02d.png", "-vf",
              f"format=rgb24,tile=3x{reihen}:padding=6:color=0x222222", "-frames:v", "1", "-update", "1", ziel])
        shutil.rmtree(tmp)
        boegen.append(ziel)
    print("  Storyboard: " + ", ".join(str(b) for b in boegen))
    print("  JEDEN Bogen ansehen. Erst wenn jedes Bild stimmt: sm.py rendern <job>")


def _esc(t):
    return (t or "").replace("\\", "\\\\").replace("'", "’").replace(":", "\\:").replace("%", "\\%")


def _render_abschnitt(job, a, stufe, fps):
    aus_ordner = job.p("render", stufe)
    aus_ordner.mkdir(parents=True, exist_ok=True)
    ziel = aus_ordner / f"{a['id']}.mp4"
    log = aus_ordner / f"{a['id']}.log"
    cache = job.p(".hf-cache")       # NICHT in /tmp: das ist ein kleines tmpfs
    cache.mkdir(exist_ok=True)
    t0 = time.time()
    cmd = hf_befehl("render", job.p("hf"), "-c", f"compositions/{a['id']}.html", "-o", ziel,
                    "--quality", "draft" if stufe == "entwurf" else "high", "--fps", fps_text(fps),
                    # Ein Worker je Abschnitt: an der Naht zweier Worker entstand ein kaputtes Bild
                    # (Papier, Schild ohne Text, keine Kamera). Parallel wird ueber Abschnitte.
                    "--workers", "1", "--frames-cache-dir", cache, "--quiet")
    with open(log, "w") as f:
        p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=hf_umgebung())
    dauer = time.time() - t0
    if p.returncode != 0 or not ziel.exists():
        return a["id"], False, f"Render fehlgeschlagen (Code {p.returncode}), siehe {log}", dauer
    soll = round((a["bis"] - a["von"]) * fps)
    ist = bildzahl(ziel)
    if ist != soll:
        # exakt, keine Toleranz: ein Bild zu viel je Abschnitt verschiebt beim
        # Zusammensetzen alles Folgende gegen den Ton
        return a["id"], False, f"{ist} Bilder statt {soll}", dauer
    return a["id"], True, f"{ist} Bilder", dauer


def bildzahl(video):
    p = lauf(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets",
              "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", video])
    return int(p.stdout.strip() or 0)


def rendern(job, final=False, nur=None, max_parallel=None):
    stufe = "final" if final else "entwurf"
    sicherstellen_gebaut(job, 1.0 if final else 0.5)
    if job.cfg.get("stand", {}).get("eigen_fehlt"):
        fehler(f"eigene Grafiken fehlen noch: {', '.join(job.cfg['stand']['eigen_fehlt'])} "
               "(Platzhalter im Bild) - erst bauen lassen")
    bm = json_lesen(job.p("beatmap.json"))
    fps = json_lesen(job.p("schnitt", "worte.json"))["fps"]
    abschnitte = bm["abschnitte"]
    zu_tun = [a for a in abschnitte if not nur or a["id"] in nur.split(",")]
    if not nur:
        # Nur Abschnitte neu rendern, deren Komposition neuer ist als ihr Render
        neu = []
        for a in zu_tun:
            r = job.p("render", stufe, f"{a['id']}.mp4")
            c = job.p("hf", "compositions", f"{a['id']}.html")
            schnitt = job.p("schnitt", "schnitt.mp4")
            if (not r.exists() or r.stat().st_mtime < c.stat().st_mtime
                    or r.stat().st_mtime < schnitt.stat().st_mtime):
                neu.append(a)
        if len(neu) < len(zu_tun):
            print(f"  {len(zu_tun) - len(neu)} Abschnitt(e) unveraendert, werden nicht neu gerendert")
        zu_tun = neu
    n = max(1, min(max_parallel or MAX_RENDER, MAX_RENDER, len(zu_tun) or 1))
    if zu_tun:
        print(f"  rendere {len(zu_tun)} Abschnitt(e) als {stufe}, hoechstens {n} gleichzeitig ...")
    fehlgeschlagen = []
    with ThreadPoolExecutor(max_workers=n) as pool:
        auftraege = [pool.submit(_render_abschnitt, job, a, stufe, fps) for a in zu_tun]
        for f in as_completed(auftraege):
            sid, ok, text, dauer = f.result()
            print(f"    {sid}: {'ok' if ok else 'FEHLER'} {text} ({dauer:.0f} s)")
            if not ok:
                fehlgeschlagen.append(sid)
    if fehlgeschlagen:
        fehler(f"Abschnitte fehlgeschlagen: {', '.join(fehlgeschlagen)}")
    # Zusammensetzen: Bild der Abschnitte + Ton aus dem Schnitt
    teile = [job.p("render", stufe, f"{a['id']}.mp4") for a in abschnitte]
    if not all(t.exists() for t in teile):
        print("  nicht alle Abschnitte gerendert - kein Zusammensetzen")
        return
    liste = job.p("render", stufe, "liste.txt")
    liste.write_text("".join(f"file '{t.name}'\n" for t in teile), encoding="utf-8")
    ziel = job.p("render", f"{stufe}.mp4")
    lauf(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", liste,
          "-i", job.p("schnitt", "schnitt.mp4"), "-map", "0:v:0", "-map", "1:a:0",
          "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", ziel])
    ist, soll = bildzahl(ziel), bildzahl(job.p("schnitt", "schnitt.mp4"))
    print(f"  {ziel}  ({ist} Bilder, Schnitt {soll} Bilder)")
    if ist != soll:
        fehler(f"Render hat {ist} Bilder, der Schnitt {soll} - Bild und Ton liefen auseinander")
    job.cfg.setdefault("stand", {})[stufe] = True
    job.speichern()
    print(f"  weiter: sm.py pruefen <job>{' --final' if final else ''}")
