"""Gesicht im Schnitt finden. Laeuft im venv mit OpenCV:
   ~/.cache/schnittmeister/venv/bin/python gesicht.py boxen <video> <aus.json> [--fps 2]

Je Abtastzeit das groesste frontale Gesicht (normiert 0..1) und der Median.
Gebraucht fuer: Ausschnitt der Blase, Lage der Grafiken, Pruefung "Grafik auf dem Gesicht".
"""
import json
import subprocess
import sys

import cv2
import numpy as np


def bilder(video, fps, breite):
    """Bilder als Graustufen ueber ffmpeg-Pipe (verlaesslicher als cv2.VideoCapture bei VFR)."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "csv=p=0:s=x", video],
                       capture_output=True, text=True)
    w, h = (int(x) for x in p.stdout.strip().split("x"))
    hoehe = int(round(h * breite / w / 2)) * 2
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-vf",
                             f"fps={fps},scale={breite}:{hoehe},format=gray", "-f", "rawvideo", "-"],
                            stdout=subprocess.PIPE)
    groesse = breite * hoehe
    i = 0
    while True:
        roh = proc.stdout.read(groesse)
        if len(roh) < groesse:
            break
        yield i / fps, np.frombuffer(roh, np.uint8).reshape(hoehe, breite), (breite, hoehe)
        i += 1
    proc.wait()


def boxen(video, aus, fps=2.0):
    kaskade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eintraege = []
    for t, g, (w, h) in bilder(video, fps, 640):
        g2 = cv2.equalizeHist(g)
        f = kaskade.detectMultiScale(g2, scaleFactor=1.1, minNeighbors=6, minSize=(int(h * 0.08),) * 2)
        if len(f):
            x, y, bw, bh = max(f, key=lambda r: r[2] * r[3])
            eintraege.append({"t": round(t, 2), "x": x / w, "y": y / h, "b": bw / w, "h": bh / h})
        else:
            eintraege.append({"t": round(t, 2), "x": None})
    gefunden = [e for e in eintraege if e["x"] is not None]
    median = None
    if gefunden:
        median = {k: float(np.median([e[k] for e in gefunden])) for k in ("x", "y", "b", "h")}
    json.dump({"fps": fps, "median": median, "anteil": len(gefunden) / max(1, len(eintraege)),
               "boxen": eintraege}, open(aus, "w"), indent=1)
    print(f"Gesicht in {len(gefunden)}/{len(eintraege)} Bildern" +
          (f", Median x={median['x']:.2f} y={median['y']:.2f} b={median['b']:.2f} h={median['h']:.2f}" if median else ""))


if __name__ == "__main__":
    a = sys.argv[1:]
    fps_arg = float(a[a.index("--fps") + 1]) if "--fps" in a else None
    if a[0] == "boxen":
        boxen(a[1], a[2], fps_arg or 2.0)
