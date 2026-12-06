"""Job 2b: Rohschnitt. Letzten sauberen Take jeder Zeile behalten, Rest raus.

Was rausfliegt, steht danach vollstaendig im Schnittbericht - mit Zeit, Text
und Grund. Nichts verschwindet stillschweigend.

Gruende, in dieser Reihenfolge erkannt:
  take      ein frueherer Anlauf derselben Zeile (abgebrochen oder ganz)
  neustart  Neustart mitten im Satz ohne Pause ("und ich hab und ich hab das")
  stotter   ein Wort doppelt ("der der")
  abbruch   abgebrochenes Wort ("wür–")
  regie     "okay, nochmal", "sorry" zwischen zwei Takes
  fueller   reine Zoegerlaute (äh, ähm, uh, um). "also", "genau", "halt", "like"
            bleiben: sie tragen oft den Satz.
  stille    Pausen ueber STILLE_MAX werden auf STILLE_REST gekuerzt, nicht entfernt

Lehrgeld, das hier eingebaut ist (siehe regeln/2-schnitt.md):
  * Pausen stehen nicht im whisper-Transkript (Wortluecken sind exakt 0). Stille
    wird am Signal gemessen, die Schwelle aus dem Ruhepegel der Aufnahme.
  * Ein Schnitt, der ein behaltenes Wort beruehrt, wird nie gemacht.
  * Kanten auf die gemessene Lautstaerkeflanke, dann aufs Bildraster.
  * Der Ton wird samplegenau in numpy montiert. Kreuzblenden ueberlappen nur
    Material, das AUSSERHALB der Abschnitte liegt - so bleibt die Tonlaenge
    exakt gleich der Bildlaenge. (acrossfade verkuerzt jede Naht um die
    Blendenlaenge; bei 100 Schnitten laeuft der Ton 2 s vor dem Mund.)
"""
import difflib
import re
import subprocess
from pathlib import Path

from gemeinsam import (bildraster, fehler, json_lesen, json_schreiben, lauf,
                       medien_info, zeit_text)
from transkript import norm

# Zoegerlaute JE SPRACHE: englisch "er", "um", "eh" sind im Deutschen echte Woerter
# ("Er kommt gleich, er wartet ..." flog sonst raus; "um zu" ebenso).
FUELLER_JE_SPRACHE = {
    "de": {"äh", "ähm", "ähh", "öh", "öhm", "hm", "hmm", "mhm", "ehm", "mm"},
    "en": {"uh", "um", "uhm", "er", "erm", "hm", "hmm", "mhm", "mm", "ah", "eh"},
}
FUELLER = FUELLER_JE_SPRACHE["de"] | FUELLER_JE_SPRACHE["en"]   # wird je Job gesetzt
REGIE = {"okay", "ok", "nochmal", "noch", "mal", "nochmals", "sorry", "again", "cut",
         "moment", "warte", "wait", "vorne", "vorn", "von"}
VERSTAERKER = {"sehr", "very", "really", "ganz", "viel", "much", "no", "nein", "ja",
               "yes", "hey", "ha", "bye", "tschüss", "so"}

PAUSE_ANSATZ = 0.35    # ab dieser Pause beginnt ein neuer Anlauf
STILLE_MAX = 0.60      # laengere Pausen werden gekuerzt ...
STILLE_REST = 0.22     # ... auf diesen Rest, sonst klingt Rede gehetzt
RAND_VOR = 0.06        # Polster vor dem ersten Laut eines Abschnitts
RAND_NACH = 0.10       # Polster nach dem letzten Laut (Ausklang)
BLENDE = 0.012         # Kreuzblende an jeder Naht, gleiche Leistung
SR = 48000


# --- Signal ---------------------------------------------------------------

def ton_laden(pfad, sr=SR, kanaele=2):
    import numpy as np
    # aresample=async/first_pts=0: der Ton liegt auf der Zeitachse des Bildes. Ohne das
    # verschluckt ffmpeg einen verspaeteten Tonbeginn (start_time > 0) stillschweigend,
    # und jede Messung danach ist um genau diesen Betrag verschoben.
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(pfad), "-vn", "-af",
                          "aresample=async=1:first_pts=0", "-ac", str(kanaele),
                          "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(pcm, dtype=np.float32)
    return x.reshape(-1, kanaele) if kanaele > 1 else x


def pegel_db(mono, sr, fenster_s):
    import numpy as np
    hop = int(sr * fenster_s)
    n = len(mono) // hop
    if n < 2:
        return np.zeros(1)
    rms = np.sqrt((mono[:n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-9)


def stilleschwelle(mono, sr):
    """Aus der Aufnahme gerechnet, nie fest: eine leise Handyaufnahme liegt
    insgesamt tiefer, und eine feste Schwelle haelt dort Sprache fuer Stille."""
    import numpy as np
    db = pegel_db(mono, sr, 0.1)
    ruhe, sprache = float(np.percentile(db, 10)), float(np.percentile(db, 85))
    return max(-70.0, min(-28.0, ruhe + 0.45 * (sprache - ruhe))), ruhe, sprache


def stillen_messen(roh, schwelle_db, mindest=0.25):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(roh), "-vn", "-af",
                        f"silencedetect=noise={schwelle_db:.1f}dB:d={mindest}", "-f", "null", "-"],
                       capture_output=True, text=True)
    stillen, offen = [], None
    for z in p.stderr.splitlines():
        if "silence_start:" in z:
            offen = float(z.split("silence_start:")[1].split()[0])
        elif "silence_end:" in z and offen is not None:
            stillen.append((max(0.0, offen), float(z.split("silence_end:")[1].split()[0])))
            offen = None
    if offen is not None:
        stillen.append((offen, 1e9))
    return stillen


# --- Woerter --------------------------------------------------------------

def sprechzeiten(worte, stillen, gesamt):
    """Die gemessenen Stillen sind die Instanz, die Woerter nur Beschriftung.

    Aus den Stillen werden Sprechbereiche. Jedes Wort kommt in den Bereich, mit dem
    es sich am meisten ueberlappt. Liegt ein Wort ganz in einer Stille, hat whisper
    es verschoben - typisch fuer das erste Wort nach einer Pause, das zu frueh
    gestempelt wird. Es gehoert dann zum NAECHSTEN Sprechbereich. (Vorher wurde jede
    Stille nur dem einen Wort in ihrer Mitte zugeschlagen; lagen dort drei verschobene
    Woerter, blieben alle Wortluecken 0 und ein doppelter Take wurde nicht erkannt.)
    Danach werden die Zeiten in den Bereich geklemmt: Pausen sind messbar."""
    bereiche, pos = [], 0.0
    for s0, s1 in sorted(stillen):
        if s0 > pos + 0.01:
            bereiche.append([pos, min(s0, gesamt)])
        pos = max(pos, s1)
    if pos < gesamt - 0.01:
        bereiche.append([pos, gesamt])
    if not bereiche:
        bereiche = [[0.0, gesamt]]
    def bereich_von(t):
        for k, (a0, a1) in enumerate(bereiche):
            if a0 - 1e-3 <= t <= a1 + 1e-3:
                return k
        return None

    def drin(t, rand_a, rand_e):
        for k, (a0, a1) in enumerate(bereiche):
            if a0 + rand_a <= t <= a1 - rand_e:
                return k
        return None

    for w in worte:
        # Reihenfolge der Belege: wo das Wort BEGINNT (whisper verlaengert gern das
        # Ende eines Worts in die folgende Pause - "Graphics" 7,71-9,21 s, gesprochen
        # 7,48-7,90), dann wo es endet, dann die Mitte. Keine Ueberlappungsrechnung:
        # viele Woerter haben bei whisper die Dauer 0.
        mitte = (w["von"] + w["bis"]) / 2
        k = drin(w["von"], -1e-3, 0.04)
        if k is None:
            k = drin(w["bis"], 0.04, -1e-3)
        if k is None:
            k = bereich_von(mitte)
        if k is None:
            nach = next((k for k, (a0, _) in enumerate(bereiche) if a0 >= mitte), None)
            vor = max((k for k, (_, a1) in enumerate(bereiche) if a1 <= mitte), default=None)
            if nach is not None and (vor is None or bereiche[nach][0] - mitte < 2.5):
                k, w["verschoben"] = nach, "nach"
            else:
                k, w["verschoben"] = (vor if vor is not None else 0), "vor"
        w["bereich"] = k
    for i in range(1, len(worte)):                 # Reihenfolge bleibt erhalten
        if worte[i]["bereich"] < worte[i - 1]["bereich"]:
            worte[i]["bereich"] = worte[i - 1]["bereich"]
    for w in worte:
        a0, a1 = bereiche[w["bereich"]]
        w["v"] = min(max(w["von"], a0), a1 - 0.03)
        w["b"] = max(min(w["bis"], a1), w["v"] + 0.03)
    # Verschobene Woerter liegen nach dem Klemmen aufeinander: "nach" am Bereichsanfang
    # (bis zum ersten richtig gestempelten Wort), "vor" am Bereichsende verteilen.
    i = 0
    while i < len(worte):
        richtung = worte[i].get("verschoben")
        if not richtung:
            i += 1
            continue
        j = i
        while j + 1 < len(worte) and worte[j + 1].get("verschoben") == richtung and \
                worte[j + 1]["bereich"] == worte[i]["bereich"]:
            j += 1
        n = j - i + 1
        a0, a1 = bereiche[worte[i]["bereich"]]
        if richtung == "nach":
            ende = worte[j + 1]["v"] if j + 1 < len(worte) and worte[j + 1]["bereich"] == worte[i]["bereich"] \
                else min(a1, a0 + 0.3 * n)
            anfang = a0
        else:
            anfang = worte[i - 1]["b"] if i > 0 and worte[i - 1]["bereich"] == worte[i]["bereich"] \
                else max(a0, a1 - 0.3 * n)
            ende = a1
        schritt = max(0.02, (ende - anfang) / n)
        for k in range(i, j + 1):
            worte[k]["v"] = anfang + (k - i) * schritt
            worte[k]["b"] = worte[k]["v"] + schritt
        i = j + 1
    for i in range(1, len(worte)):                 # Zeiten laufen nie rueckwaerts
        worte[i]["v"] = max(worte[i]["v"], worte[i - 1]["v"])
        worte[i]["b"] = max(worte[i]["b"], worte[i]["v"] + 0.02)
    return worte


def anlaeufe(worte):
    """Anlauf = Woerter ohne Pause dazwischen. Grenze bei gemessener Pause."""
    gruppen, akt = [], []
    for i, w in enumerate(worte):
        if akt:
            pause = w["v"] - worte[i - 1]["b"]
            satzende = worte[i - 1]["w"].rstrip().endswith((".", "?", "!"))
            if pause >= PAUSE_ANSATZ or (satzende and pause >= 0.15):
                gruppen.append(akt)
                akt = []
        akt.append(i)
    if akt:
        gruppen.append(akt)
    return gruppen


def ueberholt_ab(ti, tj):
    """Ab welcher Stelle p ist Anlauf ti durch den spaeteren tj ueberholt?
    ti[p:] ist dann ein frueherer Take dessen, womit tj beginnt."""
    for p in range(len(ti)):
        rest = ti[p:]
        k = len(rest)
        brauch = min(3, k, len(tj))
        if brauch == 0 or rest[:brauch] != tj[:brauch]:
            continue
        if k == 1 and p > 0:
            continue                      # ein einzelnes Schlusswort reicht nicht
        if brauch < 2 and k > 1:
            continue
        if rest == tj[:k] or k <= 2:
            return p
        if difflib.SequenceMatcher(None, rest, tj[:k + 2]).ratio() >= 0.6:
            return p
    return None


def auswaehlen(worte):
    """Markiert jedes Wort mit `weg` = Grund oder None."""
    for i, w in enumerate(worte):
        w["i"] = i
        w["weg"] = None
        roh = w["w"].strip()
        n = norm(roh)
        w["n"] = n
        if not n:
            w["weg"] = "fueller"
        elif n in FUELLER:
            w["weg"] = "fueller"
    # Abgebrochenes Wort = kurzes Wortstueck ("wür–") oder Anfang des naechsten Worts
    # ("un, un, äh, unterschiedlicher"). Ein GANZES Wort mit Strich ("würden-", "von-")
    # ist eine Unterbrechung durch den anderen Sprecher und bleibt.
    for i, w in enumerate(worte):
        if w["weg"]:
            continue
        n = w["n"]
        # gleiche Wiederholungen ueberspringen: "un, un, äh, unterschiedlicher"
        naechstes = next((x["n"] for x in worte[i + 1:] if not x["weg"] and x["n"] and x["n"] != n), "")
        stueck = bool(re.search(r"[-–—]$", w["w"].strip())) and len(n) <= 3
        anfang = len(n) <= 4 and naechstes.startswith(n) and len(naechstes) > len(n) + 2
        if stueck or anfang:
            w["weg"] = "abbruch"

    gruppen = anlaeufe(worte)

    # Regieanweisungen zwischen zwei Takes
    for g in gruppen:
        t = [worte[i]["n"] for i in g if not worte[i]["weg"]]
        if 0 < len(t) <= 4 and all(x in REGIE for x in t):
            for i in g:
                worte[i]["weg"] = worte[i]["weg"] or "regie"

    def tokens(g):
        idx = [i for i in g if not worte[i]["weg"]]
        return idx, [worte[i]["n"] for i in idx]

    # Fruehere Takes: jeder Anlauf gegen die naechsten drei, hoechstens 40 s weiter
    for a, gi in enumerate(gruppen):
        idx_i, ti = tokens(gi)
        if not ti:
            continue
        for gj in gruppen[a + 1:a + 4]:
            idx_j, tj = tokens(gj)
            if not tj:
                continue
            if worte[idx_j[0]]["v"] - worte[idx_i[-1]]["b"] > 40:
                break
            p = ueberholt_ab(ti, tj)
            if p is not None:
                for i in idx_i[p:]:
                    worte[i]["weg"] = "take"
                    worte[i]["ersetzt_durch"] = round(worte[idx_j[0]]["v"], 2)
                break

    # Neustarts und Stotterer innerhalb eines Anlaufs (keine Pause dazwischen)
    for g in gruppen:
        idx, t = tokens(g)
        a = 0
        while a < len(t):
            treffer = False
            for n in (4, 3, 2, 1):
                if a + 2 * n > len(t):
                    continue
                if t[a:a + n] == t[a + n:a + 2 * n]:
                    if n == 1 and t[a] in VERSTAERKER:
                        continue
                    for i in idx[a:a + n]:
                        worte[i]["weg"] = "stotter" if n == 1 else "neustart"
                    a += n
                    treffer = True
                    break
            if not treffer:
                a += 1
    return worte, gruppen


# --- Szenenwechsel an den Kanten --------------------------------------------

def szenenwechsel(roh):
    """Zeiten harter Bildwechsel (ein Durchlauf in kleiner Aufloesung)."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(roh), "-vf",
                        "scale=160:-2,select='gt(scene,0.35)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", p.stderr)]


def kanten_an_szenen(abschn, szenen, fps):
    """Liegt im Polster vor dem ersten bzw. nach dem letzten Wort ein harter Bildwechsel,
    wird er zur Kante. Sonst stehen fremde Bilder im Schnitt (graue Tafel, Hand vor der
    Linse, Klappe) - zwei graue Bilder am Anfang fielen erst beim Ansehen auf."""
    for a in abschn:
        ws = a.get("w") or []
        if not ws:
            continue
        erst, letzt = min(w["v"] for w in ws), max(w["b"] for w in ws)
        vorne = [t for t in szenen if a["von"] < t <= erst + 0.02]
        if vorne:
            a["von"] = bildraster(max(vorne), fps, "auf")
        hinten = [t for t in szenen if letzt - 0.02 <= t < a["bis"]]
        if hinten:
            a["bis"] = bildraster(min(hinten), fps, "ab")
    return [a for a in abschn if a["bis"] - a["von"] >= 0.1]


# --- Eingriffe von Hand ------------------------------------------------------
# transkript/eingriffe.json, Zeiten im ROHmaterial:
#   {"weg": [[3.9, 5.3]], "behalten": [[12.0, 14.5]]}
# weg:      Woerter darin fliegen raus, und der Bereich wird aus dem Schnitt
#           genommen - auch ohne Woerter (graues Bild, Huster, Geraeusch).
# behalten: Woerter darin bleiben, egal was die Automatik meint.

def hand_anwenden(worte, eingriffe):
    for von, bis in eingriffe.get("weg", []):
        for w in worte:
            if min(bis, w["b"]) - max(von, w["v"]) > 0.5 * (w["b"] - w["v"]):
                w["weg"] = "hand"
    for von, bis in eingriffe.get("behalten", []):
        for w in worte:
            if w["v"] >= von - 0.02 and w["b"] <= bis + 0.02:
                w["weg"] = None


def hand_abziehen(abschn, weg, fps):
    for von, bis in weg:
        neu = []
        for a in abschn:
            if bis <= a["von"] or von >= a["bis"]:
                neu.append(a)
                continue
            if von > a["von"] + 0.1:
                neu.append(dict(a, bis=bildraster(von, fps, "ab")))
            if bis < a["bis"] - 0.1:
                neu.append(dict(a, von=bildraster(bis, fps, "auf")))
        abschn = neu
    return [a for a in abschn if a["bis"] - a["von"] >= 0.1]


def hand_hinzufuegen(abschn, behalten, fps):
    """`behalten` erweitert auch den Schnitt selbst: der Bereich ist sicher drin, auch
    wenn kein Wort ihn abdeckt (z. B. ein zu spaet gestempelter Wortanfang)."""
    for von, bis in behalten:
        abschn.append({"von": bildraster(von, fps, "ab"), "bis": bildraster(bis, fps, "auf"), "w": []})
    abschn.sort(key=lambda a: a["von"])
    sauber = []
    for a in abschn:
        if sauber and a["von"] <= sauber[-1]["bis"] + 1e-6:
            sauber[-1]["bis"] = max(sauber[-1]["bis"], a["bis"])
            sauber[-1]["w"] = sauber[-1].get("w", []) + a.get("w", [])
        else:
            sauber.append(a)
    return sauber


# --- Abschnitte -----------------------------------------------------------

def abschnitte_bilden(worte, gesamt, fps, db, hop_s):
    """Behaltene Woerter -> Abschnitte auf dem Rohmaterial."""
    import numpy as np
    behalten = [w for w in worte if not w["weg"]]
    if not behalten:
        fehler("nach dem Auswaehlen bleibt kein Wort uebrig")
    grund = float(np.percentile(db, 20))

    def flanke(t, richtung, grenze_s):
        """Bis zu grenze_s nach aussen gehen, solange noch Ton ist."""
        i = int(t / hop_s)
        for k in range(int(grenze_s / hop_s)):
            j = i + k * richtung
            if not (0 <= j < len(db)):
                break
            if db[j] < grund + 8.0:
                return j * hop_s
        return t + richtung * grenze_s

    abschn = []
    akt = None
    for k, w in enumerate(behalten):
        if akt is None:
            akt = {"von": w["v"], "bis": w["b"], "w": [w]}
            continue
        vorher = akt["w"][-1]
        lueckenlos = w["i"] == vorher["i"] + 1
        pause = w["v"] - vorher["b"]
        if lueckenlos and pause <= STILLE_MAX:
            akt["bis"] = w["b"]
            akt["w"].append(w)
        else:
            abschn.append(akt)
            akt = {"von": w["v"], "bis": w["b"], "w": [w]}
    abschn.append(akt)

    def tiefpunkt(t0, t1):
        """Leisester 10-ms-Moment zwischen t0 und t1 - die Luecke zwischen zwei Woertern."""
        i0, i1 = max(0, int(t0 / hop_s)), min(len(db), int(t1 / hop_s) + 1)
        if i1 - i0 < 2:
            return (t0 + t1) / 2
        return (i0 + int(np.argmin(db[i0:i1]))) * hop_s

    for a in abschn:
        erst, letzt = a["w"][0], a["w"][-1]
        vorher = worte[erst["i"] - 1] if erst["i"] > 0 else None
        nachher = worte[letzt["i"] + 1] if letzt["i"] + 1 < len(worte) else None
        if vorher is not None and vorher.get("bereich") == erst.get("bereich"):
            # Schnitt mitten im Redefluss (entferntes Wort direkt davor): keine Stille, an der
            # eine Schwelle greifen koennte - whisper stempelt den Wortanfang oft zu spaet
            # ("Most" 0,22 s). Kante an den leisesten Moment vor dem Wort.
            a["von"] = tiefpunkt(max(vorher["v"] + 0.05, erst["v"] - 0.35), erst["v"] + 0.03)
        else:
            a["von"] = max(0.0, min(a["von"] - RAND_VOR, flanke(a["von"], -1, 0.15)))
        if nachher is not None and nachher.get("bereich") == letzt.get("bereich"):
            a["bis"] = tiefpunkt(letzt["b"] - 0.03, min(nachher["b"] - 0.05, letzt["b"] + 0.35))
        else:
            a["bis"] = min(gesamt, max(a["bis"] + RAND_NACH, flanke(a["bis"], +1, 0.25)))

    # Lange Stillen zwischen Abschnitten: etwas Atem stehen lassen
    for a, b in zip(abschn, abschn[1:]):
        luecke = b["von"] - a["bis"]
        if luecke < 0:
            mitte = (a["bis"] + b["von"]) / 2
            a["bis"] = b["von"] = mitte
        elif luecke < STILLE_REST:
            pass
        else:
            ergaenzen = max(0.0, STILLE_REST - (RAND_VOR + RAND_NACH)) / 2
            a["bis"] = min(a["bis"] + ergaenzen, b["von"])
            b["von"] = max(b["von"] - ergaenzen, a["bis"])

    # Bildraster; danach ueberlappende oder zu kurze Abschnitte verschmelzen
    for a in abschn:
        a["von"] = bildraster(a["von"], fps, "ab")
        a["bis"] = bildraster(a["bis"], fps, "auf")
    sauber = []
    for a in abschn:
        if sauber and a["von"] <= sauber[-1]["bis"] + 1e-6:
            sauber[-1]["bis"] = max(sauber[-1]["bis"], a["bis"])
            sauber[-1]["w"] += a["w"]
        else:
            sauber.append(a)
    # Wortsperre: kein behaltenes Wort darf von einer Kante zerschnitten sein
    for a in sauber:
        for w in a["w"]:
            if w["v"] < a["von"] - 1e-3 or w["b"] > a["bis"] + 1e-3:
                a["von"] = min(a["von"], bildraster(w["v"], fps, "ab"))
                a["bis"] = max(a["bis"], bildraster(w["b"], fps, "auf"))
    return sauber


# --- Montage --------------------------------------------------------------

def ton_montieren(roh_ton, abschn, ziel_wav):
    """Samplegenau. Jeder Abschnitt bekommt exakt round(dauer*SR) Samples.
    An jeder Naht wird gleich-leistungs-geblendet; der einlaufende Teil ist
    Material VOR dem naechsten Abschnitt - die Gesamtlaenge bleibt unveraendert."""
    import numpy as np
    n_bl = int(BLENDE * SR)
    teile = []
    for a in abschn:
        s0, s1 = int(round(a["von"] * SR)), int(round(a["bis"] * SR))
        teile.append((s0, s1))
    gesamt = sum(s1 - s0 for s0, s1 in teile)
    aus = np.zeros((gesamt, roh_ton.shape[1]), dtype=np.float32)
    t = np.linspace(0, np.pi / 2, n_bl, dtype=np.float32)[:, None]
    ein_k, aus_k = np.sin(t), np.cos(t)
    pos = 0
    for k, (s0, s1) in enumerate(teile):
        stueck = roh_ton[s0:s1].copy()
        if len(stueck) < s1 - s0:
            stueck = np.vstack([stueck, np.zeros((s1 - s0 - len(stueck), roh_ton.shape[1]),
                                                 dtype=np.float32)])
        # Eine Blende je Naht, ganz im Ende des Abschnitts: er blendet aus,
        # waehrend das Material direkt VOR dem naechsten Abschnitt einblendet.
        # Das laeuft am Nahtpunkt lueckenlos in den naechsten Abschnitt weiter.
        if k < len(teile) - 1 and n_bl and len(stueck) > 2 * n_bl:
            stueck[-n_bl:] *= aus_k
            n0 = teile[k + 1][0]
            vor = roh_ton[max(0, n0 - n_bl):n0]
            if len(vor) == n_bl:
                stueck[-n_bl:] += vor * ein_k
        aus[pos:pos + len(stueck)] = stueck[:s1 - s0]
        pos += s1 - s0
    wav_schreiben(ziel_wav, aus)
    return gesamt / SR


def ton_ersetzen(wav, abschn, ersetzungen):
    """eingriffe.json "ersetzen": [{"von": 12.40, "bis": 12.90, "datei": "piep.mp3",
    "pegel_db": -3}] - Rohzeiten. Der Originalton wird dort ausgeblendet (10 ms Rampen)
    und das Geraeusch hineingelegt, z. B. ein Schimpfwort fuer die Schule."""
    import numpy as np
    import wave
    if not ersetzungen:
        return
    with wave.open(str(wav), "rb") as f:
        kan = f.getnchannels()
        x = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32).reshape(-1, kan) / 32767.0
    x = x.copy()
    rampe = int(0.01 * SR)
    for e in ersetzungen:
        pos = 0.0
        for a in abschn:                        # Rohzeit -> Schnittzeit
            if a["von"] <= e["von"] < a["bis"]:
                t0 = pos + e["von"] - a["von"]
                t1 = pos + min(e["bis"], a["bis"]) - a["von"]
                break
            pos += a["bis"] - a["von"]
        else:
            print(f"  ersetzen {e['von']}-{e['bis']}: liegt nicht im Schnitt, uebersprungen")
            continue
        s0, s1 = int(t0 * SR), min(len(x), int(t1 * SR))
        huelle = np.zeros(s1 - s0, dtype=np.float32)
        r = min(rampe, (s1 - s0) // 2)
        if r:
            huelle[:r] = np.linspace(1, 0, r)
            huelle[-r:] = np.linspace(0, 1, r)
        x[s0:s1] *= huelle[:, None]
        g = ton_laden(Path(e["datei"]).expanduser(), SR, kan)
        g = g.reshape(-1, kan) if g.ndim == 1 else g
        laenge = int(float(e.get("laenge", t1 - t0 + 0.12)) * SR)
        g = g[:laenge] * (10 ** (float(e.get("pegel_db", 0)) / 20))
        ende = min(len(x), s0 + len(g))
        aus = int(0.05 * SR)
        if ende - s0 > aus:
            g[ende - s0 - aus:ende - s0] *= np.linspace(1, 0, aus)[:, None]
        x[s0:ende] += g[:ende - s0]
        print(f"  ersetzt: {zeit_text(e['von'])} durch {Path(e['datei']).name}")
    wav_schreiben(wav, x)


def wav_schreiben(pfad, x):
    import numpy as np
    import wave
    x = np.clip(x, -1.0, 1.0)
    pcm = (x * 32767.0).astype("<i2")
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def lautheit_messen(wav):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af",
                        "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    i_lufs, tp = None, None
    for z in p.stderr.splitlines():
        z = z.strip()
        if z.startswith("I:") and "LUFS" in z:
            i_lufs = float(z.split()[1])
        if z.startswith("Peak:"):
            tp = float(z.split()[1])
    return i_lufs, tp


def bild_montieren(roh, abschn, fps, groesse, ziel, ton_wav, ziel_lufs=-14.0):
    """Ein Eingang, ein Dekodierlauf: select waehlt die Bilder der Abschnitte,
    setpts nummeriert sie lueckenlos neu. Kein Puffern ueber split/concat."""
    sel = "+".join(f"between(t,{a['von'] - 0.25 / fps:.4f},{a['bis'] - 0.5 / fps:.4f})" for a in abschn)
    vf = f"fps={fps},select='{sel}',setpts=N/({fps}*TB)"
    if groesse:
        vf += f",scale={groesse[0]}:{groesse[1]}:flags=lanczos"
    vf += ",format=yuv420p"
    skript = ziel.with_suffix(".filter.txt")
    skript.write_text(vf, encoding="utf-8")
    # Ton genau einmal polieren: fester Zugewinn auf Ziel-Lautheit, Begrenzer.
    # Kein dynamisches loudnorm (pumpt), keine Effekte je Abschnitt (knackt).
    i_lufs, _ = lautheit_messen(ton_wav)
    gewinn = 0.0 if i_lufs is None or i_lufs < -60 else max(-12.0, min(18.0, ziel_lufs - i_lufs))
    af = (f"volume={gewinn:.2f}dB,alimiter=limit=0.84:level=false:attack=4:release=60,"
          f"aresample={SR}")
    lauf(["ffmpeg", "-v", "error", "-y", "-i", roh, "-i", ton_wav,
          "-filter_script:v", skript, "-af", af, "-map", "0:v:0", "-map", "1:a:0",
          "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-g", str(int(fps)),
          "-c:a", "aac", "-b:a", "256k", "-ar", str(SR), "-movflags", "+faststart", ziel])
    skript.unlink(missing_ok=True)
    return gewinn


def zielgroesse(info, job):
    """Auf Formatgroesse bringen, nie verkleinern (sonst verliert spaeter die
    Grafik ihre Schrift, und Plattformen kodieren unter 1080 sichtbar schlechter)."""
    b, h = info["breite"], info["hoehe"]
    zb, zh = job.masse
    if b >= zb and h >= zh:
        return None
    f = max(zb / b, zh / h) if abs(b / h - zb / zh) < 0.02 else min(zb / b, zh / h)
    return (int(round(b * f / 2)) * 2, int(round(h * f / 2)) * 2)


# --- Bericht --------------------------------------------------------------

GRUND_TEXT = {"take": "frueherer Take", "neustart": "Neustart im Satz", "stotter": "Stotterer",
              "abbruch": "abgebrochenes Wort", "regie": "Regie", "fueller": "Fuellaut",
              "hand": "von Hand (eingriffe.json)"}


def bericht(job, worte, abschn, gesamt, neu, schwelle, gewinn):
    zeilen = [f"# Schnittbericht — {job.cfg['name']}", "",
              f"Rohmaterial {zeit_text(gesamt)} → Schnitt {zeit_text(neu)} "
              f"({100 * (1 - neu / gesamt):.0f} % kuerzer), {len(abschn)} Abschnitte. "
              f"Stilleschwelle {schwelle:.0f} dB (aus dem Ruhepegel gemessen), "
              f"Ton +{gewinn:.1f} dB auf −14 LUFS.", "",
              "## Entfernt", "", "| Roh | Grund | Text |", "|---|---|---|"]
    i = 0
    while i < len(worte):
        w = worte[i]
        if not w["weg"]:
            i += 1
            continue
        j = i
        while j + 1 < len(worte) and worte[j + 1]["weg"] == w["weg"]:
            j += 1
        text = " ".join(x["w"] for x in worte[i:j + 1])
        extra = f" → neuer Take ab {zeit_text(w['ersetzt_durch'])}" if w.get("ersetzt_durch") else ""
        zeilen.append(f"| {zeit_text(worte[i]['v'])} | {GRUND_TEXT[w['weg']]}{extra} | {text} |")
        i = j + 1
    # Lange Pausen
    pausen = []
    for a, b in zip(abschn, abschn[1:]):
        if b["von"] - a["bis"] > 0.3:
            pausen.append(f"{zeit_text(a['bis'])} ({b['von'] - a['bis']:.1f} s)")
    if pausen:
        zeilen += ["", f"**Stillen gekuerzt:** {', '.join(pausen)}"]
    # Pruefstellen
    pruef = []
    verschoben = [w for w in worte if w.get("verschoben")]
    if verschoben:
        pruef.append(f"- {len(verschoben)} Wort/Woerter lagen in gemessener Stille und wurden dem "
                     f"naechsten Sprechbereich zugeordnet (whisper-Zeiten verschoben): "
                     + ", ".join(f"„{w['w']}“ {zeit_text(w['von'])}→{zeit_text(w['v'])}" for w in verschoben[:6]))
        if not w["weg"] and w["b"] - w["v"] > 1.6:
            pruef.append(f"- {zeit_text(w['v'])} „{w['w']}“ ist {w['b'] - w['v']:.1f} s lang — "
                         "whisper hat hier vermutlich Gesprochenes ausgelassen (Versprecher?). "
                         "Anhoeren: `sm.py hoeren <job> " + f"{w['v']:.1f}`")
    kept = [w for w in worte if not w["weg"]]
    for a, b in zip(kept, kept[1:]):
        if a["n"] and a["n"] == b["n"] and a["n"] not in VERSTAERKER:
            pruef.append(f"- {zeit_text(a['v'])} „{a['w']} {b['w']}“ — Wort doppelt im Schnitt")
    if pruef:
        zeilen += ["", "## Bitte pruefen", ""] + pruef
    korr = json_lesen(job.p("transkript", "korrekturen.json"), {})
    zeilen += ["", "## Behaltener Text", "", " ".join(korr.get(w["w"], w["w"]) for w in kept), ""]
    pfad = job.p("schnitt", "schnittbericht.md")
    pfad.write_text("\n".join(zeilen), encoding="utf-8")
    return pfad, len(pruef)


# --- Ablauf ---------------------------------------------------------------

def schneiden(job, trocken=False):
    import numpy as np
    from transkript import transkribieren
    worte = [dict(w) for w in transkribieren(job)]
    roh = job.roh
    info = medien_info(roh)
    fps = job.cfg.get("fps") or info["fps"]
    gesamt = info["dauer"]
    if not info["ton"]:
        fehler("Rohmaterial ohne Tonspur - Rohschnitt nach Sprache geht nicht")

    # Pausen je Job einstellbar (job.json "stille_max"/"stille_rest"): in einem gespielten
    # Sketch tragen Pausen das Timing der Pointen - dort sanfter kuerzen.
    global STILLE_MAX, STILLE_REST, FUELLER
    FUELLER = FUELLER_JE_SPRACHE.get(job.cfg.get("sprache", "de"), FUELLER)
    STILLE_MAX = float(job.cfg.get("stille_max", 0.60))
    STILLE_REST = float(job.cfg.get("stille_rest", 0.22))
    print("  messe Ruhepegel und Stillen ...")
    mono = ton_laden(roh, 16000, 1)
    schwelle, ruhe, sprache = stilleschwelle(mono, 16000)
    stillen = stillen_messen(roh, schwelle)
    hop = 0.01
    db = pegel_db(mono, 16000, hop)
    worte = sprechzeiten(worte, stillen, gesamt)
    worte, gruppen = auswaehlen(worte)
    eingriffe = json_lesen(job.p("transkript", "eingriffe.json"), {})
    hand_anwenden(worte, eingriffe)
    abschn = abschnitte_bilden(worte, gesamt, fps, db, hop)
    abschn = hand_abziehen(abschn, eingriffe.get("weg", []), fps)
    abschn = hand_hinzufuegen(abschn, eingriffe.get("behalten", []), fps)
    abschn = kanten_an_szenen(abschn, szenenwechsel(roh), fps)
    # Sperre: geordnet, ohne Ueberlappung, nie laenger als das Rohmaterial
    abschn.sort(key=lambda a: a["von"])
    for x, y in zip(abschn, abschn[1:]):
        if y["von"] < x["bis"] - 1e-6:
            fehler(f"Abschnitte ueberlappen ({x['von']:.2f}-{x['bis']:.2f} / {y['von']:.2f}-{y['bis']:.2f}) "
                   "- Wortzeiten widerspruechlich, Schnitt abgebrochen statt Material zu verdoppeln")
    if sum(a["bis"] - a["von"] for a in abschn) > gesamt + 1e-3:
        fehler("Schnitt waere laenger als das Rohmaterial - abgebrochen")
    neu = sum(a["bis"] - a["von"] for a in abschn)
    weg = {}
    for w in worte:
        if w["weg"]:
            weg[w["weg"]] = weg.get(w["weg"], 0) + 1
    print(f"  {len(gruppen)} Anlaeufe, entfernt (Woerter): "
          + (", ".join(f"{n} {GRUND_TEXT[g]}" for g, n in weg.items()) or "nichts"))
    print(f"  {len(abschn)} Abschnitte: {zeit_text(gesamt)} → {zeit_text(neu)}")

    # Kanonisches Transkript: behaltene Woerter auf der neuen Zeitachse
    kanon, versatz = [], 0.0
    for a in abschn:
        for w in a["w"]:
            kanon.append({"w": w["w"], "von": round(versatz + max(0.0, w["v"] - a["von"]), 3),
                          "bis": round(versatz + min(a["bis"], w["b"]) - a["von"], 3)})
        versatz += a["bis"] - a["von"]
    korrektur = json_lesen(job.p("transkript", "korrekturen.json"), {})
    for w in kanon:
        w["w"] = korrektur.get(w["w"], w["w"])

    job.p("schnitt").mkdir(exist_ok=True)
    json_schreiben(job.p("schnitt", "schnittliste.json"), {
        "quelle": roh.name, "fps": fps,
        "abschnitte": [{"von": round(a["von"], 4), "bis": round(a["bis"], 4)} for a in abschn]})
    json_schreiben(job.p("schnitt", "worte.json"), {"fps": fps, "dauer": round(neu, 4), "worte": kanon})
    job.p("schnitt", "text.txt").write_text(" ".join(w["w"] for w in kanon), encoding="utf-8")
    json_schreiben(job.p("schnitt", "auswahl.json"),
                   [{k: w.get(k) for k in ("w", "von", "bis", "v", "b", "weg")} for w in worte])

    gewinn = 0.0
    if not trocken:
        print("  montiere Ton samplegenau ...")
        stereo = ton_laden(roh, SR, 2)
        wav = job.p("schnitt", "ton.wav")
        ton_montieren(stereo, abschn, wav)
        ton_ersetzen(wav, abschn, eingriffe.get("ersetzen", []))
        groesse = zielgroesse(info, job)
        print(f"  montiere Bild{f' und skaliere auf {groesse[0]}x{groesse[1]}' if groesse else ''} ...")
        ziel = job.p("schnitt", "schnitt.mp4")
        gewinn = bild_montieren(roh, abschn, fps, groesse, ziel, wav)
        wav.unlink(missing_ok=True)
        ist = medien_info(ziel)
        drift = abs(ist["dauer"] - neu)
        print(f"  schnitt.mp4: {ist['dauer']:.3f} s (Soll {neu:.3f} s, Abweichung {drift * 1000:.0f} ms)")
        if drift > 1.5 / fps:
            print("  WARNUNG: Laenge weicht um mehr als ein Bild ab")
    pfad, n_pruef = bericht(job, worte, abschn, gesamt, neu, schwelle, gewinn)
    print(f"  Bericht: {pfad.relative_to(job.o)}" + (f"  ({n_pruef} Stellen bitte pruefen)" if n_pruef else ""))
    job.cfg.setdefault("stand", {})["schnitt"] = True
    job.speichern()
    bm = json_lesen(job.p("beatmap.json"))
    if bm and abs(bm.get("dauer", 0) - neu) > 0.5 / fps:
        print("  HINWEIS: der Schnitt hat sich geaendert, die Beatmap passt nicht mehr -> "
              "sm.py beatmap <job> anpassen")
