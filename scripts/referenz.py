"""Job 3 (Vorarbeit): eine Vorlage zerlegen, bevor sie nachgebaut wird.

  sm.py referenz <url|datei> [--name editor-xy] [--bilder 24]

Legt in bibliothek/design/referenzen/<name>/ ab:
  bild_NN_<zeit>.jpg   Standbilder an Szenenwechseln (die Momente, in denen etwas passiert)
  bogen.jpg            alle auf einen Blick, mit Zeit
  bewegung_N.jpg       10 Bilder je Sekunde um die drei staerksten Wechsel (wie Text
                       hereinkommt, wie eine Szene in die naechste uebergeht)
  palette.txt          gemessene Farben (nicht geschaetzt)
Danach schaut Claude jedes Bild an und schreibt bibliothek/design/leitfaden.md fort -
oder baut nach, was zu sehen ist. Erst die Mechanik, dann die Machart.
"""
import re
import shutil
import subprocess
from pathlib import Path

from gemeinsam import BIBLIOTHEK, fehler, lauf, medien_info, zeit_text


def _esc(t):
    return t.replace(":", "\\:").replace("'", "’")


def referenz(quelle, name=None, max_bilder=24):
    if re.match(r"https?://", quelle):
        name = name or re.sub(r"[^\w-]+", "-", quelle.split("/")[-1])[:40]
        ziel = BIBLIOTHEK / "design" / "referenzen" / name
        ziel.mkdir(parents=True, exist_ok=True)
        video = ziel / "quelle.mp4"
        if not video.exists():
            print("  lade Vorlage (hoechstens 1080p) ...")
            lauf(["yt-dlp", "--no-warnings", "-f", "bv*[height<=1080]+ba/b[height<=1080]/b",
                  "--merge-output-format", "mp4", "-o", str(video), quelle])
    else:
        video = Path(quelle).expanduser().resolve()
        if not video.exists():
            fehler(f"gibt es nicht: {video}")
        name = name or video.stem
        ziel = BIBLIOTHEK / "design" / "referenzen" / name
        ziel.mkdir(parents=True, exist_ok=True)
    info = medien_info(video)
    for alt in ziel.glob("bild_*.jpg"):
        alt.unlink()
    # Szenenwechsel mit Zeitstempel
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vf",
                        "select='gt(scene,0.22)',metadata=print:key=lavfi.scene_score", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    paare, t_akt = [], None
    for z in p.stderr.splitlines():
        m = re.search(r"pts_time:([\d.]+)", z)
        if m:
            t_akt = float(m.group(1))
        m = re.search(r"lavfi\.scene_score=([\d.]+)", z)
        if m and t_akt is not None:
            paare.append((t_akt, float(m.group(1))))
            t_akt = None
    zeiten = [t for t, _ in paare]
    if len(zeiten) < 4:
        zeiten = [info["dauer"] * k / (max_bilder + 1) for k in range(1, max_bilder + 1)]
    if len(zeiten) > max_bilder:
        schritt = len(zeiten) / max_bilder
        zeiten = [zeiten[int(k * schritt)] for k in range(max_bilder)]
    bilder = []
    for k, t in enumerate(zeiten):
        f = ziel / f"bild_{k + 1:02d}_{zeit_text(t + 0.15).replace(':', '-')}.jpg"
        lauf(["ffmpeg", "-v", "error", "-y", "-ss", f"{t + 0.15:.2f}", "-i", video, "-frames:v", "1",
              "-vf", "scale=960:-2", f])
        bilder.append((t, f))
    # Bogen
    tmp = ziel / "_bogen"
    tmp.mkdir(exist_ok=True)
    for k, (t, f) in enumerate(bilder):
        lauf(["ffmpeg", "-v", "error", "-y", "-i", f, "-vf",
              f"scale=480:-2,format=rgb24,drawtext=text='{_esc(zeit_text(t))}':x=6:y=6:fontsize=20:"
              f"fontcolor=yellow:box=1:boxcolor=black@0.6", tmp / f"{k:02d}.png"])
    reihen = (len(bilder) + 3) // 4
    lauf(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", tmp / "%02d.png", "-vf",
          f"format=rgb24,tile=4x{reihen}:padding=4:color=0x222222", "-frames:v", "1", "-update", "1",
          ziel / "bogen.jpg"])
    shutil.rmtree(tmp)
    # Bewegung um die drei staerksten Wechsel
    if paare:
        alle = sorted(paare, key=lambda x: -x[1])
        for n, (t, _) in enumerate(alle[:3], 1):
            von = max(0.0, t - 0.5)
            lauf(["ffmpeg", "-v", "error", "-y", "-ss", f"{von:.2f}", "-t", "2.0", "-i", video, "-vf",
                  "fps=10,scale=384:-2,format=rgb24,tile=5x4:padding=3:color=0x222222", "-frames:v", "1",
                  "-update", "1", ziel / f"bewegung_{n}.jpg"])
    # Palette messen
    try:
        from PIL import Image
        bild = Image.open(ziel / "bogen.jpg").convert("RGB").resize((400, 300))
        q = bild.quantize(colors=8)
        pal = q.getpalette()[:24]
        anteile = sorted(q.getcolors(), reverse=True)
        zeilen = []
        for anzahl, idx in anteile:
            r, g, b = pal[idx * 3:idx * 3 + 3]
            zeilen.append(f"#{r:02X}{g:02X}{b:02X}  {100 * anzahl / (400 * 300):4.1f} %")
        (ziel / "palette.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    except Exception as e:  # PIL fehlt oder Bild kaputt: Palette ist Beiwerk
        print(f"  Palette nicht gemessen: {e}")
    print(f"  {len(bilder)} Standbilder + Bogen + Bewegungsstreifen in {ziel}")
    print("  Jetzt JEDES Bild ansehen und notieren: Wie kommt Text rein? Wie gehen Szenen ineinander")
    print("  ueber? Wo steht das Gesicht, wo die Grafik? Tempo? Schrift? -> bibliothek/design/leitfaden.md")
    return ziel
