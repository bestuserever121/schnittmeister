"""Job 5: Claude prueft die eigene Arbeit - 10 Bilder je Sekunde, sechs Fehlerarten.

Maschinell (aus der Zeitleiste der Komposition und aus dem Render):
  1 doppelt    eine Animation laeuft zweimal
  2 blitz      eine Grafik blitzt nur kurz auf (< 0,5 s)
  3 spaet      Text kommt zu spaet oder steht zu kurz, um ihn zu lesen
  4 gesicht    eine Grafik liegt auf dem Gesicht
  5 wort       ein Wort zweimal hintereinander im Ton
  6 lippen     Lippen laufen vom Ton weg (Versatz Bild/Ton, Bild gegen Schnitt verschoben)
Dazu: schwarze Bilder, fehlendes Kamerabild.

Wie ein Mensch: je Beat ein Kontaktbogen mit 10 Bildern je Sekunde um Auf- und
Abgang. Claude sieht JEDEN Bogen an und traegt das Urteil in pruefung/urteil.md ein -
dabei auch die eigene Checkliste aus regeln/5-pruefung.md.
"""
import json
import math
import re
import shutil
import subprocess

from beatmap import anker_zeit, lesezeit
from gemeinsam import (REGELN, SKRIPTE, VENV_PY, fehler, json_lesen, json_schreiben, lauf,
                       medien_info, zeit_text)
from transkript import norm

PROBE_FPS = 10


def _bilder_lesen(video, fps, breite, hoehe, gray=True):
    """Alle Bilder eines Videos als Strom (klein, grau)."""
    import numpy as np
    fmt = "gray" if gray else "rgb24"
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf",
                             f"fps={fps},scale={breite}:{hoehe},format={fmt}", "-f", "rawvideo", "-"],
                            stdout=subprocess.PIPE)
    n = breite * hoehe * (1 if gray else 3)
    while True:
        roh = proc.stdout.read(n)
        if len(roh) < n:
            break
        yield np.frombuffer(roh, np.uint8).reshape(hoehe, breite).astype(np.float32)
    proc.wait()


def _laeufe(werte, schwelle):
    """Zusammenhaengende Bereiche (Index von, bis) mit wert > schwelle."""
    raus, start = [], None
    for i, v in enumerate(werte):
        if v > schwelle and start is None:
            start = i
        elif v <= schwelle and start is not None:
            raus.append((start, i - 1))
            start = None
    if start is not None:
        raus.append((start, len(werte) - 1))
    return raus


def matrix(m):
    if not m or m == "none":
        return (1, 0, 0, 1, 0, 0)
    z = [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", m)]
    return tuple(z[:6]) if len(z) >= 6 else (1, 0, 0, 1, 0, 0)


def clip_inset(c):
    """inset() in CSS-Kurzschreibweise (1-4 Werte vor "round") -> [oben, rechts, unten, links].
    Der Browser kuerzt beim Auslesen: "inset(0px 0px 7.5px round 0.4px)" sind DREI Werte."""
    vor = (c or "").split("round")[0]
    z = [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", vor)]
    if not z:
        return [0, 0, 0, 0]
    if len(z) == 1:
        return [z[0]] * 4
    if len(z) == 2:
        return [z[0], z[1], z[0], z[1]]
    if len(z) == 3:
        return [z[0], z[1], z[2], z[1]]
    return z[:4]


def gesicht_zu(t, boxen):
    """Gesichtsbox (normiert) zur Zeit t, interpoliert; None wenn keins da."""
    pts = [e for e in boxen if e.get("x") is not None]
    if not pts:
        return None
    vor = [e for e in pts if e["t"] <= t]
    nach = [e for e in pts if e["t"] >= t]
    if not vor:
        return nach[0]
    if not nach:
        return vor[-1]
    a, b = vor[-1], nach[0]
    if b["t"] - a["t"] > 3:
        return None
    if b["t"] == a["t"]:
        return a
    # Zwei weit auseinanderliegende Boxen sind zwei Gesichter (oder ein Fehlgriff), kein
    # wanderndes: dazwischen nicht interpolieren, sonst fegt ein Phantomgesicht durchs Bild.
    abstand = math.hypot((a["x"] + a["b"] / 2) - (b["x"] + b["b"] / 2),
                         ((a["y"] + a["h"] / 2) - (b["y"] + b["h"] / 2)) * 16 / 9)
    if abstand > max(a["b"], b["b"]):
        return a if t - a["t"] <= b["t"] - t else b
    f = (t - a["t"]) / (b["t"] - a["t"])
    return {k: a[k] + f * (b[k] - a[k]) for k in ("x", "y", "b", "h")}


def ueberlappung(r1, r2):
    x0, y0 = max(r1[0], r2[0]), max(r1[1], r2[1])
    x1, y1 = min(r1[0] + r1[2], r2[0] + r2[2]), min(r1[1] + r1[3], r2[1] + r2[3])
    return max(0, x1 - x0) * max(0, y1 - y0)


# --- 1-4: aus der Zeitleiste -----------------------------------------------

def zeitleiste_pruefen(job, bm, worte, za, boxen, W, H):
    befunde = {k: [] for k in ("doppelt", "blitz", "spaet", "gesicht")}
    proben = za["proben"]
    beat_von = {f"g-{b['id']}": b for b in bm["beats"]}
    verlauf = {}
    for p in proben:
        for g in p["g"]:
            verlauf.setdefault(g["id"], []).append((p["t"], g["op"], g["r"], g.get("l") or []))
    for gid, v in verlauf.items():
        b = beat_von.get(gid)
        if not b:
            continue
        ops = [x[1] for x in v]
        laeufe = _laeufe(ops, 0.5)
        # 1 doppelt: ein Element tritt mehr als einmal auf (unter 0,3 -> ueber 0,7).
        # Je Element gezaehlt, nicht ueber die ganze Grafik - sonst verdeckt ein
        # sichtbares Nachbarelement das Wiederauftauchen.
        blattreihen = list(zip(*[x[3] for x in v])) if v and v[0][3] else []
        schlimmstes = (0, [])
        for reihe in blattreihen:
            auftritte, war_aus, zeiten_auf = 0, True, []
            for k, op in enumerate(reihe):
                if war_aus and op > 0.7:
                    auftritte += 1
                    zeiten_auf.append(v[k][0])
                    war_aus = False
                elif op < 0.3:
                    war_aus = True
            if auftritte > schlimmstes[0]:
                schlimmstes = (auftritte, zeiten_auf)
        if schlimmstes[0] > 1:
            befunde["doppelt"].append(f"{b['id']}: ein Element tritt {schlimmstes[0]}× auf "
                                      f"({', '.join(zeit_text(x) for x in schlimmstes[1][:4])}) - "
                                      "sichtbar vor dem Einblenden? (immediateRender:false ohne Startzustand)")
        # 2 blitz: sichtbarer Lauf kuerzer als 0,5 s
        for i0, i1 in laeufe:
            dauer = (i1 - i0 + 1) / PROBE_FPS
            if dauer < 0.5:
                befunde["blitz"].append(f"{b['id']}: nur {dauer:.1f} s sichtbar bei {zeit_text(v[i0][0])}")
        # 3 spaet: steht kuerzer als die Lesezeit / kommt nach dem Ankerwort
        text = za["texte"].get(gid, "")
        if laeufe:
            laengster = max(((i1 - i0 + 1) / PROBE_FPS for i0, i1 in laeufe))
            # gleiche Rechnung wie die Beatmap-Pruefung: Prompt nur angelesen
            if b["grafik"].get("art") == "prompt":
                kopf = re.sub(r"[*_]", "", b["grafik"].get("kopf", ""))
                text = kopf + " " + text[len(kopf):].strip()[:50]
            brauch = max(2.0, lesezeit(text))
            if laengster + 0.05 < brauch:
                befunde["spaet"].append(f"{b['id']}: lesbar {laengster:.1f} s, braucht {brauch:.1f} s („{text[:40]}“)")
            anker = (b.get("grafik") or {}).get("anker")
            if anker:
                ta = anker_zeit(worte, anker, b["von"], b["bis"])
                da = v[laeufe[0][0]][0]
                if ta is not None and da - ta > 0.45:
                    befunde["spaet"].append(f"{b['id']}: erscheint {da - ta:.1f} s nach dem Wort „{anker}“")
        else:
            befunde["blitz"].append(f"{b['id']}: Grafik wird nie richtig sichtbar")
    # 4 gesicht: Grafikrechteck gegen Gesicht (durch die Kamera-Transformation gerechnet)
    treffer = {}
    for p in proben:
        cam = p["cam"]
        if cam["op"] < 0.5 or not p["g"]:
            continue
        f = gesicht_zu(p["t"], boxen)
        if not f:
            continue
        a, bb, c, d, e, ff = matrix(cam["m"])
        top, right, bottom, left = clip_inset(cam["clip"])
        fx0, fy0 = f["x"] * W, f["y"] * H
        fx1, fy1 = fx0 + f["b"] * W, fy0 + f["h"] * H
        # nur der Teil des Gesichts, der im Ausschnitt liegt
        fx0, fy0 = max(fx0, left), max(fy0, top)
        fx1, fy1 = min(fx1, W - right), min(fy1, H - bottom)
        if fx1 <= fx0 or fy1 <= fy0:
            continue
        sx0, sy0 = a * fx0 + c * fy0 + e, bb * fx0 + d * fy0 + ff
        sx1, sy1 = a * fx1 + c * fy1 + e, bb * fx1 + d * fy1 + ff
        frect = (min(sx0, sx1), min(sy0, sy1), abs(sx1 - sx0), abs(sy1 - sy0))
        flaeche = frect[2] * frect[3]
        for g in p["g"]:
            if g["op"] < 0.5 or not g["r"] or flaeche <= 0:
                continue
            # bedeckter Anteil des Gesichts durch die sichtbaren Teile der Grafik (nicht durch
            # ihr umschliessendes Rechteck): Raster 16x16 ueber der Gesichtsbox
            teile = g.get("rs", [g["r"]])
            n = 16
            bedeckt = sum(1 for i in range(n) for j in range(n)
                          if any(r[0] <= frect[0] + (i + .5) * frect[2] / n <= r[0] + r[2] and
                                 r[1] <= frect[1] + (j + .5) * frect[3] / n <= r[1] + r[3] for r in teile))
            anteil = bedeckt / (n * n)
            if anteil > 0.08:
                treffer.setdefault(g["id"], []).append((p["t"], anteil))
    for gid, liste in treffer.items():
        if len(liste) >= 3:      # mindestens 0,3 s - ein Durchflug beim Einblenden zaehlt nicht
            b = beat_von.get(gid, {"id": gid})
            schlimm = max(x[1] for x in liste)
            befunde["gesicht"].append(f"{b['id']}: Grafik deckt bis zu {100 * schlimm:.0f} % des Gesichts "
                                      f"({zeit_text(liste[0][0])}–{zeit_text(liste[-1][0])})")
    return befunde


# --- 5: doppelte Woerter (nachhoeren) -----------------------------------------

def nachhoeren(job):
    """Den fertigen Ton noch einmal abschreiben (whisper small, schnell) - wie ein
    Mensch, der hinhoert, statt dem Schnitt-Transkript zu glauben."""
    from transkript import whisper
    ziel = job.p("pruefung", "nachgehoert.json")
    quelle = job.p("schnitt", "schnitt.mp4")
    if ziel.exists() and ziel.stat().st_mtime > quelle.stat().st_mtime:
        return json_lesen(ziel)
    wav = job.p("pruefung", "ton16k.wav")
    lauf(["ffmpeg", "-v", "error", "-y", "-i", quelle, "-ac", "1", "-ar", "16000", wav])
    sprache = job.cfg.get("sprache", "de")
    worte = whisper(wav, sprache if sprache != "auto" else "de", gpu=False, modell="ggml-small.bin",
                    vokabular=job.cfg.get("vokabular"))
    wav.unlink(missing_ok=True)
    json_schreiben(ziel, worte)
    return worte


def woerter_pruefen(worte):
    from schnitt import VERSTAERKER
    befunde = []
    n = [norm(w["w"]) for w in worte]
    for i in range(len(n) - 1):
        if n[i] and n[i] == n[i + 1] and n[i] not in VERSTAERKER:
            befunde.append(f"{zeit_text(worte[i]['von'])}: „{worte[i]['w']} {worte[i + 1]['w']}“")
    for i in range(len(n) - 3):
        if n[i] and n[i:i + 2] == n[i + 2:i + 4] and worte[i + 2]["von"] - worte[i]["von"] < 2.0:
            befunde.append(f"{zeit_text(worte[i]['von'])}: „{' '.join(w['w'] for w in worte[i:i + 4])}“")
    # Ganze Saetze doppelt (ein Take blieb zweimal stehen): gleiche Fuenf-Wort-Folge
    # innerhalb von 40 s. Wortpaare allein finden das nicht.
    gesehen = {}
    for i in range(len(n) - 4):
        folge = tuple(n[i:i + 5])
        if not all(folge):
            continue
        if folge in gesehen and worte[i]["von"] - worte[gesehen[folge]]["von"] < 40:
            j = gesehen[folge]
            befunde.append(f"Satz doppelt: „{' '.join(w['w'] for w in worte[i:i + 5])} …“ bei "
                           f"{zeit_text(worte[j]['von'])} und {zeit_text(worte[i]['von'])}")
            gesehen = {k: v for k, v in gesehen.items() if v > i}   # nicht dieselbe Stelle mehrfach melden
            continue
        gesehen.setdefault(folge, i)
    return befunde


# --- 6: Lippen ---------------------------------------------------------------
# Das Rohmaterial ist synchron. Liegen im Schnitt Bild UND Ton genau dort, wohin
# die Schnittliste sie legt, sind die Lippen synchron - gemessen, nicht geschaetzt.
# (Eine Mund-zu-Ton-Korrelation wurde gebaut und verworfen: bei echtem Material
# schwankte sie um +-240 ms und haette staendig falsch Alarm geschlagen.)

def schnitt_zu_roh(abschnitte):
    """Funktion: Zeit im Schnitt -> Zeit im Rohmaterial (None nahe einer Naht)."""
    grenzen, pos = [], 0.0
    for a in abschnitte:
        grenzen.append((pos, pos + a["bis"] - a["von"], a["von"]))
        pos += a["bis"] - a["von"]

    def f(t, vor=0.15, nach=0.8):
        """nach: das Messfenster ab t muss ganz im Abschnitt liegen (nicht ueber eine Naht)."""
        for s0, s1, r0 in grenzen:
            if s0 + vor <= t <= s1 - nach:
                return r0 + (t - s0)
        return None
    return f, pos


def _ton_versatz(schnitt_ton, roh_ton, t, r, sr=16000, fenster=0.6, suche=0.5):
    """Versatz in ms, um den der Schnitt-Ton bei t gegen den Roh-Ton bei r verschoben ist."""
    import numpy as np
    a = schnitt_ton[int(t * sr):int((t + fenster) * sr)]
    b0 = int((r - suche) * sr)
    if b0 < 0:
        return None
    b = roh_ton[b0:b0 + len(a) + int(2 * suche * sr)]
    if len(a) < sr * fenster * 0.9 or len(b) < len(a) + 10 or np.std(a) < 1e-4:
        return None
    a = (a - a.mean()) / (a.std() + 1e-9)
    n = len(b) - len(a) + 1
    # gleitende Normierung von b
    c = np.correlate(b, a, mode="valid")
    kum = np.cumsum(np.concatenate([[0], b]))
    kum2 = np.cumsum(np.concatenate([[0], b * b]))
    summe = kum[len(a):len(a) + n] - kum[:n]
    summe2 = kum2[len(a):len(a) + n] - kum2[:n]
    std = np.sqrt(np.maximum(summe2 / len(a) - (summe / len(a)) ** 2, 1e-12))
    ncc = c / (len(a) * std)
    k = int(np.argmax(ncc))
    if ncc[k] < 0.5:
        return None
    return (k / sr - suche) * 1000.0


def lippen_pruefen(job, render, W, H, bm):
    import numpy as np
    from schnitt import ton_laden
    befunde, notizen = [], []
    # 6a Spuren im Container
    d = json.loads(lauf(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", render]).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    if not a:
        befunde.append("keine Tonspur im Render")
        return befunde, notizen
    dv, da = float(v.get("duration", 0)), float(a.get("duration", 0))
    sv, sa = float(v.get("start_time", 0)), float(a.get("start_time", 0))
    if abs(dv - da) > 0.08:
        befunde.append(f"Bild {dv:.3f} s, Ton {da:.3f} s - die Spuren sind verschieden lang")
    if abs(sv - sa) > 0.03:
        befunde.append(f"Bild beginnt bei {sv:.3f} s, Ton bei {sa:.3f} s")

    sw = json_lesen(job.p("schnitt", "worte.json"))
    fps = sw["fps"]
    sl = json_lesen(job.p("schnitt", "schnittliste.json"))
    zu_roh, gesamt = schnitt_zu_roh(sl["abschnitte"])
    schnitt = job.p("schnitt", "schnitt.mp4")
    proben = [t for t in np.linspace(0.3, gesamt - 0.8, 40) if zu_roh(t) is not None]

    # 6b Ton im Schnitt gegen Rohmaterial
    st, rt = ton_laden(schnitt, 16000, 1), ton_laden(job.roh, 16000, 1)
    ton = [(t, _ton_versatz(st, rt, t, zu_roh(t))) for t in proben]
    ton = [(t, x) for t, x in ton if x is not None]
    if ton:
        schlimm = max(ton, key=lambda x: abs(x[1]))
        notizen.append(f"Ton gegen Rohmaterial an {len(ton)} Stellen: groesster Versatz {schlimm[1]:+.0f} ms "
                       f"bei {zeit_text(schlimm[0])}")
        weg = [(t, x) for t, x in ton if abs(x) > 25]
        if weg:
            befunde.append("Ton liegt nicht an seiner Stelle: " + ", ".join(
                f"{zeit_text(t)} ({x:+.0f} ms)" for t, x in weg[:5]))
        if len(ton) >= 6:
            drittel = len(ton) // 3
            anfang = float(np.median([x for _, x in ton[:drittel]]))
            ende = float(np.median([x for _, x in ton[-drittel:]]))
            if abs(ende - anfang) > 20:
                befunde.append(f"Ton driftet: {anfang:+.0f} ms am Anfang, {ende:+.0f} ms am Ende")

    # 6c Bild im Schnitt gegen Rohmaterial, 6d Render gegen Schnitt
    hb = int(160 * H / W)
    def bilder_bei(video, zeiten_idx, f):
        raus = {}
        for i, bild in enumerate(_bilder_lesen(video, f, 160, hb)):
            if i in zeiten_idx:
                raus[i] = bild
        return raus

    def best_k(ziel, basis, i):
        werte = {k: float(np.mean((ziel - basis[i + k]) ** 2)) for k in range(-3, 4) if i + k in basis}
        if not werte:
            return None, None
        k = min(werte, key=werte.get)
        return k, werte

    # Rohmaterial mit der Rate des SCHNITTS lesen: der Schnitt hat genau dieses Raster
    # aus dem Rohmaterial gewaehlt. Mit der Eigenrate entstehen +-1-Bild-Fehlalarme.
    roh_fps = fps
    s_idx = {int(round(t * fps)) for t in proben}
    r_brauch = set()
    for t in proben:
        j = int(round(zu_roh(t) * roh_fps))
        r_brauch |= {j + k for k in range(-3, 4)}
    s_bilder = bilder_bei(schnitt, s_idx, fps)
    r_bilder = bilder_bei(job.roh, r_brauch, roh_fps)
    verschoben = []
    for t in proben:
        i, j = int(round(t * fps)), int(round(zu_roh(t) * roh_fps))
        if i not in s_bilder:
            continue
        k, werte = best_k(s_bilder[i], r_bilder, j)
        if k is not None and k != 0 and werte[k] < 0.7 * werte.get(0, 1e9):
            verschoben.append((t, k))
    if verschoben:
        befunde.append("Bild im Schnitt nicht an seiner Stelle: " + ", ".join(
            f"{zeit_text(t)} ({k:+d} Bilder)" for t, k in verschoben[:5]))
    notizen.append(f"Bild gegen Rohmaterial an {len(s_bilder)} Stellen verglichen")

    voll = [b for b in bm["beats"] if b.get("modus", "vollbild") == "vollbild"]
    ohne = [b for b in voll if not b.get("grafik")] or voll
    zeiten = []
    for b in ohne:
        t = b["von"] + 0.9
        while t < b["bis"] - 0.3 and len(zeiten) < 30:
            zeiten.append(t)
            t += 2.0
    if zeiten:
        idx = {int(round(t * fps)) for t in zeiten}
        brauch = set()
        for i in idx:
            brauch |= {i + k for k in range(-3, 4)}
        basis = bilder_bei(schnitt, brauch, fps)
        rend = bilder_bei(render, idx, fps)
        leer, versch = [], []
        for i in sorted(rend):
            k, werte = best_k(rend[i], basis, i)
            if k is None:
                continue
            if werte[k] > 900:          # nichts passt: Kamerabild fehlt (grau/schwarz)
                leer.append(i / fps)
            elif k != 0 and werte[k] < 0.7 * werte.get(0, 1e9):
                versch.append((i / fps, k))
        if leer:
            befunde.append(f"Kamerabild fehlt/passt nicht bei {', '.join(zeit_text(t) for t in leer[:6])}")
        if versch:
            befunde.append("Render gegen Schnitt verschoben: " + ", ".join(
                f"{zeit_text(t)} ({k:+d} Bilder)" for t, k in versch[:6]))
        notizen.append(f"Render gegen Schnitt an {len(rend)} Stellen verglichen")
    return befunde, notizen


# --- Einzelbild-Ausreisser ---------------------------------------------------------

def ausreisser_pruefen(render, fps, bm):
    """Jedes Bild gegen seine Nachbarn: ein Bild, das sich von beiden Nachbarn stark
    unterscheidet, waehrend die Nachbarn einander gleichen, ist ein Glitch (kaputtes
    Renderbild, Blitz von einem Bild). Fand bisher nur der Zufall im Bogenfenster."""
    import numpy as np
    vor2 = vor1 = None
    werte = []
    for i, f in enumerate(_bilder_lesen(render, fps, 96, 54)):
        if vor2 is not None:
            d01 = float(np.mean(np.abs(vor1 - vor2)))
            d12 = float(np.mean(np.abs(f - vor1)))
            d02 = float(np.mean(np.abs(f - vor2)))
            werte.append((i - 1, d01, d12, d02))
        vor2, vor1 = vor1, f
    raus = []
    for i, d01, d12, d02 in werte:
        if min(d01, d12) > 8.0 and min(d01, d12) > 3.0 * max(d02, 1.5):
            t = i / fps
            beat = next((b["id"] for b in bm["beats"] if b["von"] <= t < b["bis"]), "?")
            raus.append(f"{beat}: Einzelbild weicht von beiden Nachbarn ab bei {zeit_text(t)} "
                        f"(Bild {i}, {min(d01, d12):.0f} gegen {d02:.0f})")
    return raus


# --- Kontrast -------------------------------------------------------------------

def kontrast_pruefen(job, bm):
    """`hyperframes check` misst WCAG-Kontrast von Text gegen den echten Hintergrund."""
    from gemeinsam import hf_befehl, hf_umgebung
    p = subprocess.run(hf_befehl("check", job.p("hf"), "--json"), capture_output=True, text=True,
                       env=hf_umgebung())
    try:
        d = json.loads(p.stdout)
    except json.JSONDecodeError:
        return [f"check lieferte kein JSON: {(p.stderr or '')[-200:]}"]
    raus, gesehen = [], set()
    for f in (d.get("contrast") or {}).get("findings", []):
        if f.get("severity") not in ("warning", "error"):
            continue
        t = f.get("time")
        b = next((b for b in bm["beats"] if t is not None and b["von"] <= t < b["bis"]), None)
        beat = b["id"] if b else "?"
        # Ein- und Ausblenden sind keine Lesemomente: halbtransparenter Text misst
        # dort zwangslaeufig schlecht.
        if b and (t < b["von"] + 0.8 or t > b["bis"] - 0.4):
            continue
        schluessel = (beat, f.get("selector", "")[:6])
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        raus.append(f"{beat}: „{f.get('text', '')}“ {f.get('ratio')}:1 (braucht {f.get('requiredRatio')}:1)"
                    f"{' bei ' + zeit_text(t) if t is not None else ''}, Vorschlag {f.get('suggestedColor')}")
    for f in (d.get("runtime") or {}).get("findings", []):
        if f.get("severity") == "error":
            raus.append(f"Laufzeitfehler: {f.get('message', '')[:120]}")
    return raus


# --- Kontaktboegen -------------------------------------------------------------

def _esc(t):
    return (t or "").replace("\\", "\\\\").replace("'", "’").replace(":", "\\:").replace("%", "\\%")


def kontaktboegen(job, render, bm, markiert, auftritte=None):
    ordner = job.p("pruefung", "boegen")
    if ordner.exists():
        shutil.rmtree(ordner)
    ordner.mkdir(parents=True)
    bilder = job.p("pruefung", "bilder")
    if bilder.exists():
        shutil.rmtree(bilder)
    bilder.mkdir()
    lauf(["ffmpeg", "-v", "error", "-y", "-i", render, "-vf", f"fps={PROBE_FPS},scale=320:-2,format=rgb24",
          bilder / "f_%05d.png"])
    alle = sorted(bilder.glob("f_*.png"))
    boegen = []
    for b in bm["beats"]:
        idx = []
        zeiten = [b["von"] - 0.3 + k / PROBE_FPS for k in range(16)]
        ta = (auftritte or {}).get(f"g-{b['id']}")
        if ta is not None and ta > b["von"] + 1.2:
            # Auftritt einer verankerten Grafik mitten im Beat - sonst auf keinem Bogen
            zeiten += [ta - 0.3 + k / PROBE_FPS for k in range(10)]
        zeiten += [b["bis"] - 0.6 + k / PROBE_FPS for k in range(9)]
        for t in zeiten:
            i = int(round(t * PROBE_FPS))
            if 0 <= i < len(alle):
                idx.append((i, t))
        if not idx:
            continue
        tmp = ordner / f"_{b['id']}"
        tmp.mkdir()
        for j, (i, t) in enumerate(idx):
            lauf(["ffmpeg", "-v", "error", "-y", "-i", alle[i], "-vf",
                  f"format=rgb24,drawtext=text='{_esc(zeit_text(i / PROBE_FPS))}':x=6:y=6:fontsize=16:"
                  f"fontcolor=yellow:box=1:boxcolor=black@0.6", tmp / f"{j:02d}.png"])
        reihen = (len(idx) + 4) // 5
        flag = "!" if b["id"] in markiert else ""
        ziel = ordner / f"{b['id']}{flag}.jpg"
        lauf(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", tmp / "%02d.png", "-vf",
              f"format=rgb24,tile=5x{reihen}:padding=4:color=0x333333", "-frames:v", "1", "-update", "1", ziel])
        shutil.rmtree(tmp)
        boegen.append(ziel)
    shutil.rmtree(bilder)
    return boegen


# --- Ablauf --------------------------------------------------------------------

def pruefen(job, final=False, schnell=False):
    stufe = "final" if final else "entwurf"
    render = job.p("render", f"{stufe}.mp4")
    if not render.exists():
        fehler(f"kein Render {render.name} - erst: sm.py rendern <job>{' --final' if final else ''}")
    bm = json_lesen(job.p("beatmap.json"))
    sw = json_lesen(job.p("schnitt", "worte.json"))
    worte = sw["worte"]
    W, H = job.masse
    if render.stat().st_mtime < job.p("schnitt", "schnitt.mp4").stat().st_mtime:
        fehler(f"{render.name} ist aelter als der Schnitt - erst: sm.py rendern <job>{' --final' if final else ''}")
    skala = job.cfg.get("stand", {}).get("gebaut_skala", 0.5)
    job.p("pruefung").mkdir(exist_ok=True)
    print("  taste die Zeitleiste mit 10 Bildern je Sekunde ab ...")
    za_pfad = job.p("pruefung", "zeitachse.json")
    from gemeinsam import hf_umgebung
    lauf(["node", SKRIPTE / "zeitachse.mjs", job.p("hf", "index.html"), za_pfad,
          "--breite", round(W * skala), "--hoehe", round(H * skala), "--skala", skala,
          "--dauer", bm["dauer"], "--fps", PROBE_FPS], env=hf_umgebung())
    za = json_lesen(za_pfad)
    gesicht = json_lesen(job.p("analyse", "gesicht.json"), {"boxen": []})
    befunde = zeitleiste_pruefen(job, bm, worte, za, gesicht.get("boxen", []), W, H)
    if schnell:
        befunde["wort"] = ["(uebersprungen: --schnell)"]
    else:
        print("  hoere den Ton nach (whisper small) ...")
        befunde["wort"] = woerter_pruefen(nachhoeren(job))
    print("  pruefe Lippen und Bildlage ...")
    befunde["lippen"], notizen = lippen_pruefen(job, render, W, H, bm)
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(render), "-vf",
                        "blackdetect=d=0.2:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True)
    schwarz = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", p.stderr)
    befunde["schwarz"] = [f"schwarz {zeit_text(float(a))}–{zeit_text(float(b))}" for a, b in schwarz]

    print("  suche Einzelbild-Ausreisser in allen Bildern ...")
    befunde["glitch"] = ausreisser_pruefen(render, sw["fps"], bm)
    print("  pruefe Kontrast (HyperFrames check, WCAG) ...")
    befunde["kontrast"] = kontrast_pruefen(job, bm)

    markiert = set()
    for liste in befunde.values():
        for zeile in liste:
            m = re.match(r"(b\d+)", zeile)
            if m:
                markiert.add(m.group(1))
    print("  baue Kontaktboegen (10 Bilder/s um jeden Auf- und Abgang) ...")
    auftritte = {}
    for p_ in za["proben"]:
        for g in p_["g"]:
            if g["op"] > 0.5 and g["id"] not in auftritte:
                auftritte[g["id"]] = p_["t"]
    boegen = kontaktboegen(job, render, bm, markiert, auftritte)

    namen = {"doppelt": "1 Animation laeuft zweimal", "blitz": "2 Grafik blitzt nur auf",
             "spaet": "3 Text zu spaet / zu kurz zum Lesen", "gesicht": "4 Grafik auf dem Gesicht",
             "wort": "5 Wort doppelt im Ton", "lippen": "6 Lippen laufen vom Ton weg",
             "kontrast": "+ Kontrast (WCAG)", "glitch": "+ Einzelbild-Ausreisser",
             "schwarz": "+ schwarze Bilder"}
    zeilen = [f"# Pruefbericht — {job.cfg['name']} ({stufe})", "", f"Render: `{render}`", "",
              "| Pruefung | Ergebnis |", "|---|---|"]
    fehler_n = 0
    for k, name in namen.items():
        liste = [x for x in befunde.get(k, []) if not x.startswith("(")]
        fehler_n += len(liste)
        zeilen.append(f"| {name} | {'✓' if not liste else f'✗ {len(liste)}'} |")
    for k, name in namen.items():
        if befunde.get(k):
            zeilen += ["", f"## {name}", ""] + [f"- {x}" for x in befunde[k]]
    if notizen:
        zeilen += ["", "## Messwerte", ""] + [f"- {x}" for x in notizen]
    zeilen += ["", "## Kontaktboegen (JEDEN ansehen, markierte zuerst)", ""]
    zeilen += [f"- `{b}`" for b in sorted(boegen, key=lambda x: ("!" not in x.name, x.name))]
    checkliste = REGELN / "5-pruefung.md"
    if checkliste.exists():
        eigene = [z for z in checkliste.read_text(encoding="utf-8").splitlines() if z.startswith("- [5-E")]
        if eigene:
            zeilen += ["", "## Eigene Checkliste (auf den Boegen pruefen)", ""] + eigene
    job.cfg["pruef_laeufe"] = job.cfg.get("pruef_laeufe", 0) + 1
    job.speichern()
    bericht = job.p("pruefung", "bericht.md")
    bericht.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    urteil = job.p("pruefung", "urteil.md")
    if not urteil.exists() or stufe not in urteil.read_text(encoding="utf-8"):
        urteil.write_text(f"# Urteil ({stufe}) — nach Ansicht jedes Bogens ausfuellen\n\n"
                          + "".join(f"- {b['id']}: ?\n" for b in bm["beats"]), encoding="utf-8")
    for k, name in namen.items():
        liste = [x for x in befunde.get(k, []) if not x.startswith("(")]
        print(f"  {'✓' if not liste else '✗'} {name}" + (f": {len(liste)}" if liste else ""))
        for x in liste[:5]:
            print(f"      {x}")
    for n in notizen:
        print(f"    · {n}")
    print(f"  Bericht: {bericht}")
    print(f"  {len(boegen)} Kontaktboegen in {job.p('pruefung', 'boegen')} - jeden ansehen, Urteil in {urteil}")
    return fehler_n == 0
