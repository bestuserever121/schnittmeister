"""Job 3: Die Beatmap - jede Idee des Skripts und was waehrenddessen zu sehen ist.

Sie entsteht VOR jeder Grafik. Eine Zeile im Plan zu aendern kostet nichts,
eine fertige Grafik umzubauen kostet einen Render.

  sm.py beatmap <job> entwurf   Geruest aus dem Schnitt-Transkript (Saetze -> Beats)
  sm.py beatmap <job> pruefen   Regeln aus regeln/3-design.md maschinell pruefen

Aufbau von beatmap.json (Felder, die Claude ausfuellt, stehen mit "" / null drin):

  {"format": "16x9", "dauer": 31.0,
   "abschnitte": [{"id": "s1", "von": 0.0, "bis": 18.3, "titel": "Hook"}],
   "beats": [{"id": "b01", "von": 0.0, "bis": 2.6, "gesagt": "...",
              "idee": "Es wird nur besser",      <- PFLICHT, eine Idee je Beat
              "modus": "vollbild",                <- vollbild | karte | blase | grafik | zoom
              "hintergrund": "papier",            <- papier | akzent | dunkel (karte/blase/grafik)
              "grafik": null | {"art": "titel", "text": "Es wird nur *besser*", ...}}]}

Grafikarten und ihre Felder: siehe regeln/4-grafik.md (titel, zahl, liste, schritt,
prompt, karte, eigen). *Wort* = Akzentwort (kursive Serife, Akzentfarbe).
"anker": "wort" laesst die Grafik erst bei diesem gesprochenen Wort erscheinen.
"""
import re

from gemeinsam import fehler, json_lesen, json_schreiben, zeit_text
from transkript import norm

MODI = {"vollbild", "karte", "blase", "grafik", "zoom"}
HINTERGRUENDE = {"papier", "akzent", "dunkel"}
ARTEN = {"titel", "zahl", "liste", "schritt", "prompt", "karte", "eigen", "einspieler"}
MAX_ZEICHEN = {"titel": 48, "karte": 110, "prompt": 240, "schritt": 40}
ABSCHNITT_MAX = 45.0
MIN_BEAT = 1.2
MIN_STEHZEIT = 2.0
UMLAUT_AUSNAHMEN = {"aktuell", "manuell", "virtuell", "individuell", "eventuell", "sexuell", "duett",
                    "poet", "poesie", "israel", "michael", "raphael", "aero", "boeing", "kaesestrasse",
                    "statue", "duell", "frequenz", "suede", "blue", "true", "value", "queue", "issue",
                    "does", "goes", "shoes", "toe", "aerial"}


def lesezeit(text):
    """Sekunden, bis ein Zuschauer den Text sicher gelesen hat: Reaktion plus
    ~14 Zeichen je Sekunde (Untertitel-Lesetempo, eher langsam - der Zuschauer
    hoert dabei auch noch zu)."""
    sauber = re.sub(r"[*_]", "", text or "")
    return 0.6 + len(sauber) / 14.0


def grafik_text(g):
    if not g:
        return ""
    teile = [g.get(k, "") for k in ("kopf", "text", "titel", "unter", "nach")]
    teile += [str(x) for x in g.get("punkte", [])]
    if g.get("art") == "zahl":
        teile.append(str(g.get("wert", "")))
    if g.get("art") == "prompt":
        # Ein Prompt wird nicht ganz gelesen, nur angelesen - Kopf + erste 50 Zeichen
        teile = [g.get("kopf", ""), (g.get("text", "") or "")[:50]]
    return " ".join(t for t in teile if t)


def saetze(worte):
    """Saetze an Satzzeichen oder Pausen >= 0.45 s."""
    raus, akt = [], []
    for i, w in enumerate(worte):
        akt.append(w)
        ende = w["w"].rstrip().endswith((".", "?", "!"))
        pause = (worte[i + 1]["von"] - w["bis"]) if i + 1 < len(worte) else 9
        if (ende and len(akt) >= 3) or pause >= 0.45 or len(akt) >= 28:
            raus.append(akt)
            akt = []
    if akt:
        raus.append(akt)
    return raus


def entwurf(job, ueberschreiben=False):
    ziel = job.p("beatmap.json")
    if ziel.exists() and not ueberschreiben:
        fehler("beatmap.json gibt es schon (--ueberschreiben, wenn wirklich neu)")
    sw = json_lesen(job.p("schnitt", "worte.json"))
    if not sw:
        fehler("kein Schnitt-Transkript - erst: sm.py schnitt <job>")
    worte, gesamt = sw["worte"], sw["dauer"]
    fps = sw["fps"]
    beats, s_liste = [], saetze(worte)
    for k, s in enumerate(s_liste):
        von = 0.0 if k == 0 else beats[-1]["bis"]
        if k + 1 < len(s_liste):
            # Grenze mitten in die Pause zum naechsten Satz, aufs Bildraster
            bis = (s[-1]["bis"] + s_liste[k + 1][0]["von"]) / 2
            bis = round(round(bis * fps) / fps, 4)
        else:
            bis = gesamt
        beats.append({"id": f"b{k + 1:02d}", "von": round(von, 4), "bis": round(bis, 4),
                      "gesagt": " ".join(w["w"] for w in s), "idee": "", "modus": "vollbild",
                      "hintergrund": "papier", "grafik": None})
    # Abschnitte: Beats zu Bloecken von hoechstens ~30 s
    abschn, akt = [], None
    for b in beats:
        if akt is None or b["bis"] - akt["von"] > 30.0:
            akt = {"id": f"s{len(abschn) + 1}", "von": b["von"], "bis": b["bis"], "titel": ""}
            abschn.append(akt)
        akt["bis"] = b["bis"]
    json_schreiben(ziel, {"format": job.cfg["format"], "dauer": gesamt, "abschnitte": abschn,
                          "beats": beats})
    job.p("hf", "grafiken").mkdir(parents=True, exist_ok=True)   # hier schreiben die Subagenten hinein
    print(f"  {len(beats)} Beats (je ein Satz) in {len(abschn)} Abschnitten -> beatmap.json")
    print("  Jetzt: Saetze zu IDEEN zusammenlegen (ein Beat = eine Idee), idee/modus/grafik "
          "ausfuellen, dann: sm.py beatmap <job> pruefen")


def pruefen(job, still=False):
    bm = json_lesen(job.p("beatmap.json"))
    if not bm:
        fehler("keine beatmap.json - erst: sm.py beatmap <job> entwurf")
    sw = json_lesen(job.p("schnitt", "worte.json"))
    worte, gesamt, fps = sw["worte"], sw["dauer"], sw["fps"]
    bild = 1.0 / fps
    fehlerliste, warn = [], []
    F = lambda rid, t: fehlerliste.append(f"[{rid}] {t}")  # noqa: E731
    W = lambda rid, t: warn.append(f"[{rid}] {t}")         # noqa: E731

    beats = bm.get("beats", [])
    if not beats:
        F("3-01", "keine Beats")
    ids = [b.get("id") for b in beats]
    if len(set(ids)) != len(ids):
        F("3-01", "Beat-IDs doppelt")
    # Lueckenlos von 0 bis Ende
    if beats and abs(beats[0]["von"]) > bild:
        F("3-01", f"erster Beat beginnt bei {beats[0]['von']} statt 0")
    if beats and abs(beats[-1]["bis"] - gesamt) > bild:
        F("3-01", f"letzter Beat endet bei {beats[-1]['bis']}, Schnitt ist {gesamt:.3f} s lang")
    for a, b in zip(beats, beats[1:]):
        if abs(a["bis"] - b["von"]) > bild / 2:
            F("3-01", f"{a['id']}→{b['id']}: Luecke/Ueberlappung {b['von'] - a['bis']:+.3f} s")

    letzter_wechsel, letzter_modus = 0.0, None
    grafikzeit = 0.0
    F_streng = F
    for b in beats:
        bid, dauer = b["id"], b["bis"] - b["von"]
        # Bewusste Ausnahme mit Begruendung: "ausnahme": {"3-06": "Grund"} macht aus dem
        # Fehler dieser Regel fuer diesen Beat eine Warnung - der Grund steht dabei.
        ausn = b.get("ausnahme") or {}
        def F(rid, t, _a=ausn):  # noqa: E306
            if rid in _a:
                W(rid, f"{t}  [bewusste Ausnahme: {_a[rid]}]")
            else:
                F_streng(rid, t)
        if not (b.get("idee") or "").strip():
            F("3-02", f"{bid}: keine Idee eingetragen - jeder Beat traegt genau eine Idee")
        if dauer < MIN_BEAT - 1e-6:
            F("3-05", f"{bid}: nur {dauer:.2f} s - unter {MIN_BEAT} s blitzt ein Beat nur auf")
        modus = b.get("modus", "vollbild")
        if modus not in MODI:
            F("3-03", f"{bid}: modus '{modus}' unbekannt ({', '.join(sorted(MODI))})")
        if b.get("hintergrund", "papier") not in HINTERGRUENDE:
            F("3-03", f"{bid}: hintergrund unbekannt")
        b["_wechsel"] = letzter_modus is not None and modus != letzter_modus
        if modus != letzter_modus:
            if letzter_modus is not None and b["von"] - letzter_wechsel < 2.5 and modus != "zoom":
                W("3-05", f"{bid}: Bildaufbau wechselt schon nach {b['von'] - letzter_wechsel:.1f} s "
                          "wieder - unruhig")
            letzter_wechsel, letzter_modus = b["von"], modus
        g = b.get("grafik")
        if isinstance(g, list):
            F("3-04", f"{bid}: mehrere Grafiken - eine Idee bekommt EINE Grafik")
            continue
        if modus in ("blase", "grafik") and not g:
            F("3-03", f"{bid}: modus {modus} ohne Grafik - der Bildschirm waere leer")
        if not g:
            continue
        art = g.get("art")
        if art not in ARTEN:
            F("3-03", f"{bid}: grafik.art '{art}' unbekannt ({', '.join(sorted(ARTEN))})")
            continue
        # Anker: muss im gesprochenen Text dieses Beats vorkommen
        # Lesbar ist die Grafik erst nach dem Einblenden und nur bis zum Abgang -
        # dieselbe Rechnung wie im Bau (bauen.py) und in der Pruefung (pruefen.py).
        start = b["von"] + (0.35 if b.get("_wechsel") else 0.08)
        anker = g.get("anker")
        if anker:
            t = anker_zeit(worte, anker, b["von"], b["bis"])
            if t is None:
                F("3-07", f"{bid}: Anker „{anker}“ wird in diesem Beat nicht gesagt")
            else:
                start = max(b["von"], t - 0.05)
        sichtbar = (b["bis"] - 0.32) - (start + 0.3)
        grafikzeit += sichtbar
        text = grafik_text(g)
        brauch = max(MIN_STEHZEIT, lesezeit(text))
        if art == "liste":
            brauch = max(brauch, 1.2 + 0.7 * len(g.get("punkte", [])))
        if sichtbar + 1e-6 < brauch:
            F("3-06", f"{bid}: Grafik steht {sichtbar:.1f} s, zum Lesen braucht sie {brauch:.1f} s "
                      f"(„{text[:50]}“) - Beat verlaengern, Text kuerzen oder Anker frueher")
        lim = MAX_ZEICHEN.get(art)
        if lim and len(re.sub(r"[*_]", "", text)) > lim + (40 if art == "schritt" else 0):
            W("3-08", f"{bid}: {len(text)} Zeichen auf einer {art}-Grafik - kuerzen (Richtwert {lim})")
        if art == "liste":
            p = g.get("punkte", [])
            if not (2 <= len(p) <= 6):
                F("3-08", f"{bid}: Liste mit {len(p)} Punkten (2-6)")
            for ak in g.get("anker_punkte", []) or []:
                if ak and anker_zeit(worte, ak, b["von"], b["bis"]) is None:
                    F("3-07", f"{bid}: Listenanker „{ak}“ wird in diesem Beat nicht gesagt")
        if art == "zahl" and not isinstance(g.get("wert"), (int, float)):
            F("3-03", f"{bid}: zahl braucht einen numerischen wert")
        if art == "einspieler":
            datei = job.p("hf", g.get("datei", f"assets/einspieler_{bid}.mp4"))
            if not datei.exists():
                W("3-03", f"{bid}: Einspieler noch nicht da ({datei.relative_to(job.o)}) - Job 4")
        if art == "eigen":
            datei = job.p("hf", g.get("datei", f"grafiken/{bid}.html"))
            if not datei.exists():
                # Kein Fehler: eigene Grafiken entstehen erst in Job 4 (Subagenten).
                # bauen setzt einen Platzhalter, rendern verweigert, solange er steht.
                W("3-03", f"{bid}: eigene Grafik noch nicht gebaut ({datei.relative_to(job.o)}) - Job 4")
        if job.cfg.get("sprache") == "de":
            for wort in re.findall(r"[A-Za-zÄÖÜäöüß]+", text):
                if re.search(r"(ae|oe|ue)", wort, re.I) and wort.lower() not in UMLAUT_AUSNAHMEN \
                        and not re.search(r"(eue|que|aue|oeu|uer\b|uel)", wort, re.I):
                    W("3-17", f"{bid}: „{wort}“ - echte Umlaute? (ä/ö/ü statt ae/oe/ue)")
        if art in ("titel", "karte"):
            gesagt = set(norm(x) for x in b.get("gesagt", "").split())
            gezeigt = [norm(x) for x in re.sub(r"[*_]", "", text).split() if norm(x)]
            if len(gezeigt) >= 5 and sum(x in gesagt for x in gezeigt) / len(gezeigt) > 0.9:
                W("3-09", f"{bid}: die Grafik wiederholt nur, was gesagt wird - zeigen statt beschriften")

    if gesamt > 0 and grafikzeit / gesamt > 0.75:
        W("3-10", f"Grafik auf {100 * grafikzeit / gesamt:.0f} % der Laufzeit - zu viel; "
                  "der Sprecher braucht auch Luft")

    # Abschnitte
    ab = bm.get("abschnitte", [])
    grenzen = {round(b["von"], 3) for b in beats} | {round(beats[-1]["bis"], 3)} if beats else set()
    if ab:
        if abs(ab[0]["von"]) > bild or abs(ab[-1]["bis"] - gesamt) > bild:
            F("3-11", "Abschnitte decken den Schnitt nicht von 0 bis Ende ab")
        for a, b in zip(ab, ab[1:]):
            if abs(a["bis"] - b["von"]) > bild / 2:
                F("3-11", f"{a['id']}→{b['id']}: Abschnitte nicht lueckenlos")
        for a in ab:
            for kante in (a["von"], a["bis"]):
                if not any(abs(kante - g) <= bild / 2 for g in grenzen):
                    F("3-11", f"{a['id']}: Kante {kante} liegt mitten in einem Beat - Abschnitte "
                              "schneiden nur an Beatgrenzen (sonst spielt eine Grafik an der Naht doppelt)")
            if a["bis"] - a["von"] > ABSCHNITT_MAX:
                W("3-11", f"{a['id']}: {a['bis'] - a['von']:.0f} s - lange Abschnitte machen jede "
                          f"Korrektur teuer (Richtwert ≤ {ABSCHNITT_MAX:.0f} s)")
    else:
        F("3-11", "keine Abschnitte")

    if not still:
        for f in fehlerliste:
            print(f"  FEHLER  {f}")
        for w in warn:
            print(f"  WARNUNG {w}")
        n_gr = sum(1 for b in beats if b.get("grafik"))
        print(f"  {len(beats)} Beats, {n_gr} Grafiken, {len(ab)} Abschnitte, "
              f"Grafik auf {100 * grafikzeit / max(gesamt, 0.01):.0f} % der Zeit")
        print("  BESTANDEN" if not fehlerliste else f"  {len(fehlerliste)} Fehler - erst beheben, dann bauen")
    job.cfg.setdefault("stand", {})["beatmap_ok"] = not fehlerliste
    job.speichern()
    return not fehlerliste


def anker_zeit(worte, anker, von, bis):
    """Zeit des ersten gesprochenen Vorkommens von `anker` (ein oder mehrere Woerter)."""
    ziel = [norm(x) for x in str(anker).split() if norm(x)]
    if not ziel:
        return None
    kand = [w for w in worte if von - 0.05 <= w["von"] < bis]
    n = [norm(w["w"]) for w in kand]
    for i in range(len(n) - len(ziel) + 1):
        if n[i:i + len(ziel)] == ziel:
            return kand[i]["von"]
    return None


def anpassen(job):
    """Nach einem neuen Schnitt (z. B. wegen einer Notiz) die Beatmap an die neue
    Zeitachse anlegen: jeder Beat wird ueber seine gesprochenen Woerter wiedergefunden.
    Beats, deren Text nicht mehr vorkommt, fallen weg (Meldung)."""
    bm = json_lesen(job.p("beatmap.json"))
    sw = json_lesen(job.p("schnitt", "worte.json"))
    if not bm or not sw:
        fehler("Beatmap oder Schnitt-Transkript fehlt")
    worte, dauer, fps = sw["worte"], sw["dauer"], sw["fps"]
    n = [norm(w["w"]) for w in worte]
    alte_start = [b["von"] for b in bm["beats"]]
    naehte, pos_n = [], 0.0
    for a in (json_lesen(job.p("schnitt", "schnittliste.json"), {}) or {}).get("abschnitte", [])[:-1]:
        pos_n += a["bis"] - a["von"]
        naehte.append(pos_n)
    pos, treffer = 0, []
    for b in bm["beats"]:
        gesagt = [norm(x) for x in (b.get("gesagt") or "").split() if norm(x)]
        gefunden = None
        # gleitendes Fenster ueber den GANZEN Beat-Text: wurde der erste Satz gestrichen,
        # wird der Beat an seinem naechsten noch vorhandenen Satz wiedergefunden
        for laenge in (3, 2):
            for start in range(0, max(1, len(gesagt) - laenge + 1)):
                ziel = gesagt[start:start + laenge]
                for i in range(pos, len(n)):
                    if ziel and n[i:i + len(ziel)] == ziel:
                        # zurueck bis zu den noch vorhandenen frueheren Woertern des Beats
                        j, k = i, start
                        while k > 0 and j > pos and n[j - 1] == gesagt[k - 1]:
                            j, k = j - 1, k - 1
                        gefunden = j
                        break
                if gefunden is not None:
                    break
            if gefunden is not None:
                break
        treffer.append(gefunden)
        if gefunden is not None:
            pos = gefunden + 1
    behalten = []
    for k, (b, i) in enumerate(zip(bm["beats"], treffer)):
        if i is None and k > 0:
            print(f"  {b['id']}: Text nicht mehr im Schnitt - Beat entfernt ({b.get('gesagt', '')[:50]})")
            continue
        if k == 0 or i == 0:
            von = 0.0
        else:
            von = (worte[i - 1]["bis"] + worte[i]["von"]) / 2
            # Wortzeiten nach Naehten sind unsicher; liegt eine Schnittnaht nahe,
            # ist sie die bessere Beatgrenze
            nahe = [t for t in naehte if abs(t - von) <= 0.6]
            if nahe:
                von = min(nahe, key=lambda t: abs(t - von))
        b["_alt"] = alte_start[k]
        b["von"] = round(round(von * fps) / fps, 4)
        behalten.append(b)
    behalten[0]["von"] = 0.0
    for a, b in zip(behalten, behalten[1:]):
        a["bis"] = b["von"]
    behalten[-1]["bis"] = round(dauer, 4)
    zuordnung = {round(b["_alt"], 3): b["von"] for b in behalten}
    for b in behalten:
        b.pop("_alt", None)
        b.pop("_wechsel", None)
    abschn = []
    for a in bm.get("abschnitte", []):
        von = zuordnung.get(round(a["von"], 3))
        if von is None:
            von = min((b["von"] for b in behalten), key=lambda t: abs(t - a["von"]))
        if abschn and abs(von - abschn[-1]["von"]) < 1e-6:
            continue
        abschn.append(dict(a, von=von))
    for a, b in zip(abschn, abschn[1:]):
        a["bis"] = b["von"]
    if abschn:
        abschn[0]["von"] = 0.0
        abschn[-1]["bis"] = round(dauer, 4)
    bm.update(beats=behalten, abschnitte=abschn, dauer=round(dauer, 4))
    json_schreiben(job.p("beatmap.json"), bm)
    print(f"  Beatmap angepasst: {len(behalten)} Beats, {len(abschn)} Abschnitte, {dauer:.2f} s")
    return pruefen(job)
