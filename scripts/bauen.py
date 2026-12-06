"""Job 4a: Aus der Beatmap ein HyperFrames-Projekt bauen.

Das Kamerabild liegt IN der Komposition (<video>), nicht unter einer
Grafikebene. Nur so kann es schrumpfen (Karte), rund werden (Blase) oder
verschwinden (Grafik) - und es gibt keine Alpha-Ebene, die still schwarz werden
kann. Der Ton kommt am Ende unveraendert aus schnitt.mp4 (Lippen bleiben synchron).

  hf/index.html                 das ganze Video (Vorschau, Storyboard, Pruefung)
  hf/compositions/<sid>.html    je Abschnitt eine eigenstaendige Komposition (lokale Zeit)
  hf/grafiken/<beat>.html       eigene Grafiken (art "eigen"), von Subagenten geschrieben
  hf/assets/                    schnitt.mp4 (fester Link), Schriften, gsap

skala 0.5 = Entwurf in halber Groesse (4x weniger Bildpunkte, Renders viel schneller).
"""
import html
import json
import math
import os
import re
import shutil
import subprocess

from beatmap import anker_zeit, pruefen as beatmap_pruefen
from gemeinsam import (BIBLIOTHEK, VENV_PY, SKRIPTE, VORLAGEN, fehler, hf_befehl,
                       hf_umgebung, json_lesen, json_schreiben, lauf)

STIL_STANDARD = {
    "akzent": "#FF4500",       # Rueckfall; bibliothek/design/stil.json ueberschreibt
    "papier": "#F4F1EC",
    "tinte": "#15120F",
    "dunkel": "#111111",
    "hell": "#FFFFFF",
    "schrift": "Poppins",
    "serif": "Instrument Serif",
    "mono": "JetBrains Mono",
}
UEBERGANG = 0.7     # Sekunden fuer Kamera-Moduswechsel
EIN = 0.55          # Einblenden einer Grafik
AUS = 0.32          # Ausblenden vor Beatende


def stil_laden(job):
    stil = dict(STIL_STANDARD)
    for quelle in (BIBLIOTHEK / "design" / "stil.json", job.p("design", "stil.json")):
        d = json_lesen(quelle, {})
        stil.update({k: v for k, v in d.items() if not k.startswith("_")})
    return stil


# --- Gesicht und Geometrie ------------------------------------------------

def gesicht(job):
    ziel = job.p("analyse", "gesicht.json")
    if not ziel.exists():
        if not VENV_PY.exists():
            print("  OpenCV-venv fehlt (sm.py einrichten) - nehme Gesicht in Bildmitte an")
            return None
        ziel.parent.mkdir(exist_ok=True)
        print("  suche das Gesicht im Schnitt ...")
        lauf([VENV_PY, SKRIPTE / "gesicht.py", "boxen", job.p("schnitt", "schnitt.mp4"), ziel])
    return json_lesen(ziel).get("median")


def geometrie(job, face):
    """Je Modus: Kamera-Ausschnitt (crop) -> Zielrechteck auf der Buehne, Radius."""
    W, H = job.masse
    if face:
        fx, fy = (face["x"] + face["b"] / 2) * W, (face["y"] + face["h"] / 2) * H
        fh = face["h"] * H
    else:
        fx, fy, fh = W / 2, H * 0.42, H * 0.22

    def quadrat_um_gesicht(seite):
        seite = min(seite, W, H)
        cx = min(max(fx - seite / 2, 0), W - seite)
        cy = min(max(fy - seite / 2, 0), H - seite)
        return (cx, cy, seite, seite)

    def zoom(f):
        cw, ch = W / f, H / f
        cx = min(max(fx - cw / 2, 0), W - cw)
        cy = min(max(fy - ch * 0.45, 0), H - ch)
        return (cx, cy, cw, ch)

    g = {"vollbild": {"crop": (0, 0, W, H), "ziel": (0, 0, W, H), "r": 0, "sicht": 1},
         "zoom": {"crop": zoom(1.2), "ziel": (0, 0, W, H), "r": 0, "sicht": 1}}
    if not job.hochformat:
        kb, kh = 1160, 652.5
        g["karte"] = {"crop": (0, 0, W, H), "ziel": (W - kb - 110, (H - kh) / 2, kb, kh), "r": 30, "sicht": 1}
        d = 260
        g["blase"] = {"crop": quadrat_um_gesicht(fh * 2.7), "ziel": (W - d - 72, H - d - 72, d, d),
                      "r": d / 2, "sicht": 1}
    else:
        kb = 900
        g["karte"] = {"crop": quadrat_um_gesicht(W), "ziel": (90, 150, kb, kb), "r": 36, "sicht": 1}
        d = 300
        g["blase"] = {"crop": quadrat_um_gesicht(fh * 2.7), "ziel": (W - d - 60, 190, d, d),
                      "r": d / 2, "sicht": 1}
    g["grafik"] = dict(g["blase"], sicht=0)
    return g, (fx, fy, fh)


def cam_zustand(geo, W, H):
    cx, cy, cw, ch = geo["crop"]
    x, y, w, h = geo["ziel"]
    s = w / cw
    r_lokal = geo["r"] / s
    # Ausschnitt als CSS-Variablen, nicht als clip-path-Zeichenkette: GSAP interpoliert
    # "inset(... round ...)" nicht (haelt den Start und springt am Ende - die Blase wurde
    # schlagartig rund). Zahlen in Variablen tweent es sauber; der clip-path rechnet per calc().
    return {"x": round(x - cx * s, 2), "y": round(y - cy * s, 2), "scale": round(s, 5),
            "--ct": round(cy, 1), "--cr": round(W - cx - cw, 1), "--cb": round(H - cy - ch, 1),
            "--cl": round(cx, 1), "--crad": round(r_lokal, 1), "opacity": geo["sicht"]}


def rahmen_zustand(geo, W, modus):
    """Schatten unter der Kamerakarte (nur Karte). Eigenes Element, weil clip-path
    den Schatten der Kamera selbst abschneiden wuerde. Es steht FEST auf dem
    Kartenrechteck (eigene Breite/Hoehe, transparent) und blendet nur ein und aus -
    skaliert man eine Buehnenflaeche darauf, stimmt das Seitenverhaeltnis im
    Hochformat nicht (quadratische Karte) und ein schwarzes Feld haengt darunter."""
    return {"opacity": 1 if modus == "karte" else 0}


def slot(job, modus, face_px, untertitel):
    """Wo eine Grafik in diesem Modus stehen darf: (x, y, b, h) auf der Buehne."""
    W, H = job.masse
    fx, fy, fh = face_px
    if job.hochformat:
        if modus == "karte":
            return (70, 1090, W - 140, 400)
        if modus in ("blase", "grafik"):
            return (70, 540, W - 140, 900)
        return (70, 1060, W - 140, 380)          # vollbild/zoom: unter dem Gesicht
    if modus == "karte":
        return (90, 214, 520, 652)
    if modus in ("blase", "grafik"):
        return (170, 140, 1380, 790)
    unten = 640 if untertitel else 700
    if fx < 0.42 * W:
        return (1060, 220, 760, 640)
    if fx > 0.58 * W:
        return (110, 220, 760, 640)
    return (130, unten, W - 260, H - unten - (150 if untertitel else 70))


# --- Text ----------------------------------------------------------------

def akzent_html(text):
    """*Wort* -> kursive Serife in Akzentfarbe; jedes Wort in einen Span (fuer Stagger)."""
    teile = re.split(r"(\*[^*]+\*)", text or "")
    raus = []
    for t in teile:
        if not t:
            continue
        if t.startswith("*") and t.endswith("*"):
            for w in t[1:-1].split():
                raus.append(f'<span class="w"><em>{html.escape(w)}</em></span>')
        else:
            for w in t.split():
                raus.append(f'<span class="w">{html.escape(w)}</span>')
    return " ".join(raus)


def wort_zeiten(text, worte, b, offset):
    """Fuer jedes Wort des Titels die Zeit, zu der es im Beat gesagt wird (lokal).
    Gesucht wird die Stelle, an der die Wortfolge am dichtesten zusammensteht -
    nicht das erste Vorkommen jedes Worts ("a better system" gehoert zu
    "built a better system", nicht zu "got a lot better")."""
    from transkript import norm
    titel = [norm(w) for w in re.sub(r"[*]", "", text or "").split()]
    gesagt = [w for w in worte if b["von"] - 0.05 <= w["von"] < b["bis"]]
    g_norm = [norm(w["w"]) for w in gesagt]
    if not titel or not gesagt:
        return None
    bestes = None
    for start in range(len(gesagt)):
        pos, treffer, zeiten = start, 0, []
        for tw in titel:
            gefunden = None
            for j in range(pos, min(len(gesagt), pos + 4)):
                if g_norm[j] == tw:
                    gefunden, pos = j, j + 1
                    break
            zeiten.append(gefunden)
            treffer += gefunden is not None
        idx = [z for z in zeiten if z is not None]
        if not idx:
            continue
        spanne = gesagt[idx[-1]]["von"] - gesagt[idx[0]]["von"]
        wert = treffer * 10 - spanne
        if bestes is None or wert > bestes[0]:
            bestes = (wert, zeiten, treffer)
    if not bestes or bestes[2] < max(1, len(titel) // 2):
        return None
    raus, letzte = [], b["von"] + 0.1
    for z in bestes[1]:
        letzte = gesagt[z]["von"] if z is not None else letzte + 0.18
        raus.append(letzte - offset)
    return raus


def farbe_fuer(modus, hintergrund):
    if modus in ("vollbild", "zoom"):
        return "auf-bild"
    return {"akzent": "auf-akzent", "dunkel": "auf-dunkel"}.get(hintergrund, "auf-papier")


# --- Grafiken ------------------------------------------------------------

def grafik_bauen(job, b, t0, t1, ort, face_px, untertitel, worte, offset, skripte):
    """Markup + Tweens fuer eine Grafik. t0/t1 lokal (Kompositionszeit)."""
    g = b["grafik"]
    art = g["art"]
    modus = b.get("modus", "vollbild")
    x, y, w, h = slot(job, modus, face_px, untertitel)
    if g.get("lage"):
        # Wo der Sprecher hinzeigt, sitzt die Grafik: Lage aus Einzelbildern ausgemessen
        x, y, w, h = (int(v) for v in g["lage"])
    gid = f"g-{b['id']}"
    klasse = farbe_fuer(modus, b.get("hintergrund", "papier"))
    gross = {"vollbild": 80, "zoom": 80, "karte": 66, "blase": 108, "grafik": 120}[modus]
    if job.hochformat:
        gross = {"vollbild": 78, "zoom": 78, "karte": 70, "blase": 92, "grafik": 100}[modus]
    tw = []   # Tween-Zeilen
    # Einblenden immer als fromTo MIT immediateRender (Standard): der Startzustand
    # (unsichtbar) gilt dann schon ab Aufbau der Zeitleiste. Mit immediateRender:false
    # steht das Element bis zum Tween-Start in seinem CSS-Zustand - also SICHTBAR -,
    # verschwindet beim Start und kommt neu: "Animation laeuft zweimal".
    auftritt = t0 + 0.08
    if g.get("anker"):
        ta = anker_zeit(worte, g["anker"], b["von"], b["bis"])
        if ta is not None:
            auftritt = max(t0, ta - offset - 0.05)
    elif b.get("_moduswechsel"):
        auftritt = t0 + 0.35
    ende = t1 - AUS
    sel = f"#{gid}"
    stil = (f"left:{x}px;top:{y}px;width:{w}px;height:{h}px;")
    inner = ""
    if art == "titel":
        unter = f'<div class="unter mono">{html.escape(g["unter"])}</div>' if g.get("unter") else ""
        inner = f'{unter}<div class="kopf" style="font-size:{gross}px">{akzent_html(g.get("text", ""))}</div>'
        wz = wort_zeiten(g.get("text", ""), worte, b, offset) if g.get("sync") else None
        if wz:
            # Wort fuer Wort zum Gesprochenen: jedes Wort kommt, wenn es gesagt wird,
            # unscharf und leicht versetzt, und wird scharf (Mechanik des Vorbilds).
            for k, tz in enumerate(wz):
                tz = max(t0 + 0.02, min(tz, ende - 0.9))
                tw.append(f'tl.fromTo("{sel} .w:nth-of-type({k + 1})", {{opacity:0, y:{int(gross * 0.18)}, filter:"blur(14px)"}}, '
                          f'{{opacity:1, y:0, filter:"blur(0px)", duration:0.35, ease:"power2.out"}}, {tz:.3f});')
        else:
            tw.append(f'tl.fromTo("{sel} .w", {{opacity:0, y:{int(gross * 0.5)}}}, {{opacity:1, y:0, duration:{EIN}, '
                      f'ease:"power3.out", stagger:0.07}}, {auftritt:.3f});')
        if unter:
            tw.append(f'tl.fromTo("{sel} .unter", {{opacity:0, x:-24}}, {{opacity:1, x:0, duration:0.4, '
                      f'}}, {auftritt:.3f});')
    elif art == "zahl":
        wert = g.get("wert", 0)
        dez = 1 if isinstance(wert, float) and not float(wert).is_integer() else 0
        inner = (f'<div class="zahl" style="font-size:{int(gross * 1.9)}px">'
                 f'<span class="vor">{html.escape(str(g.get("vor", ""))).replace(" ", "&nbsp;")}</span>'
                 f'<span class="z" id="{gid}-z">0</span>'
                 f'<span class="nach">{html.escape(str(g.get("nach", ""))).replace(" ", "&nbsp;")}</span></div>'
                 f'<div class="lab" style="font-size:{int(gross * 0.72)}px">{akzent_html(g.get("text", ""))}</div>')
        tw.append(f'tl.fromTo("{sel} .zahl", {{opacity:0, y:40}}, {{opacity:1, y:0, duration:0.45, '
                  f'ease:"power3.out"}}, {auftritt:.3f});')
        # Zaehler als Eigenschafts-Tween auf textContent: haengt nur an der Zeit,
        # kein onUpdate-Rueckruf (der beim Springen in der Zeitleiste ausbleiben kann).
        tw.append(f'tl.fromTo("#{gid}-z", {{textContent:0}}, {{textContent:{wert}, duration:1.1, '
                  f'ease:"power2.out", snap:{{textContent:{1 if not dez else 0.1}}}}}, '
                  f'{auftritt + 0.1:.3f});')
        tw.append(f'tl.fromTo("{sel} .lab .w", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.5, '
                  f'stagger:0.06, ease:"power3.out"}}, {auftritt + 0.45:.3f});')
    elif art == "liste":
        punkte = g.get("punkte", [])
        anker_p = g.get("anker_punkte") or []
        kopf = f'<div class="kopf" style="font-size:{int(gross * 0.9)}px">{akzent_html(g.get("kopf", ""))}</div>' if g.get("kopf") else ""
        lis = "".join(f'<li id="{gid}-p{i}"><span class="nr mono">{i + 1:02d}</span>'
                      f'<span class="t">{akzent_html(p)}</span></li>' for i, p in enumerate(punkte))
        inner = f'{kopf}<ol style="font-size:{int(gross * 0.72)}px">{lis}</ol>'
        if kopf:
            tw.append(f'tl.fromTo("{sel} .kopf .w", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.45, '
                      f'stagger:0.05}}, {auftritt:.3f});')
        zeiten = []
        for i in range(len(punkte)):
            tz = None
            if i < len(anker_p) and anker_p[i]:
                ta = anker_zeit(worte, anker_p[i], b["von"], b["bis"])
                tz = None if ta is None else ta - offset - 0.05
            if tz is None:
                tz = auftritt + 0.35 + 0.42 * i
            zeiten.append(max(auftritt, min(tz, ende - 0.8)))
        for i, tz in enumerate(zeiten):
            tw.append(f'tl.fromTo("#{gid}-p{i}", {{opacity:0, x:-40}}, {{opacity:1, x:0, duration:0.4, '
                      f'ease:"power3.out"}}, {tz:.3f});')
            if i > 0:
                # erst abdunkeln, wenn der vorige Punkt ganz da ist (sonst ueberlappen die Tweens)
                tw.append(f'tl.to("#{gid}-p{i - 1}", {{opacity:0.5, duration:0.3}}, {max(tz, zeiten[i - 1] + 0.42):.3f});')
    elif art == "schritt":
        nr, von = g.get("nr", 1), g.get("von_gesamt", g.get("gesamt", 6))
        label = g.get("label", f"SCHRITT {int(nr):02d} VON {int(von):02d}")
        # "label": "" laesst die Beschriftung weg (z. B. ab der zweiten Namenskarte einer Reihe)
        inner = (f'<div class="tafel">' + (f'<div class="mono label">{html.escape(label)}</div>' if label else '') +
                 f'<div class="titel" style="font-size:{int(gross * 0.95)}px">{akzent_html(g.get("titel", ""))}</div>'
                 + (f'<div class="text" style="font-size:{int(gross * 0.45)}px">{html.escape(g["text"])}</div>'
                    if g.get("text") else "") + '</div>')
        tw.append(f'tl.fromTo("{sel} .tafel", {{opacity:0, x:-60, rotation:-2}}, {{opacity:1, x:0, rotation:0, '
                  f'duration:0.6, ease:"power3.out"}}, {auftritt:.3f});')
        tw.append(f'tl.fromTo("{sel} .titel .w", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.4, '
                  f'stagger:0.05}}, {auftritt + 0.2:.3f});')
    elif art == "prompt":
        text = g.get("text", "")
        # Zeichen einzeln (fuer das Tippen), aber wortweise gebuendelt: so bricht
        # der Text an Wortgrenzen um. (&nbsp; zwischen den Zeichen = kein Umbruch,
        # der Text lief rechts aus der Karte.)
        zeichen = " ".join("".join(f'<span class="c">{html.escape(c)}</span>' for c in wort)
                           .join(['<span class="wort">', '</span>']) for wort in text.split())
        inner = (f'<div class="kopf" style="font-size:{int(gross * 0.8)}px">{akzent_html(g.get("kopf", "so *probier* das"))}</div>'
                 f'<div class="feld"><span class="txt">{zeichen}</span><span class="cursor"></span></div>')
        n_zeichen = sum(len(x) for x in text.split())
        tippdauer = min(max(1.2, n_zeichen * 0.028), max(1.0, (ende - auftritt) * 0.55))
        tw.append(f'tl.fromTo("{sel} .kopf .w", {{opacity:0, y:40}}, {{opacity:1, y:0, duration:0.5, stagger:0.07, '
                  f'ease:"power3.out"}}, {auftritt:.3f});')
        tw.append(f'tl.fromTo("{sel} .feld", {{opacity:0, y:50, scale:0.96}}, {{opacity:1, y:0, scale:1, duration:0.55, '
                  f'ease:"power3.out"}}, {auftritt + 0.25:.3f});')
        tw.append(f'tl.fromTo("{sel} .c", {{opacity:0}}, {{opacity:1, duration:0.01, stagger:{tippdauer / max(1, n_zeichen):.4f}, '
                  f'}}, {auftritt + 0.6:.3f});')
        blinks = int(max(0, ende - auftritt - 0.6) / 0.5)
        if blinks > 1:
            tw.append(f'tl.fromTo("{sel} .cursor", {{opacity:1}}, {{opacity:0.15, duration:0.25, repeat:{blinks}, yoyo:true, '
                      f'ease:"steps(1)"}}, {auftritt + 0.6:.3f});')
    elif art == "karte":
        k_gross = int(gross * (0.8 if modus in ("blase", "grafik") else 0.6))
        inner = (f'<div class="tafel"><div class="text" style="font-size:{k_gross}px">{akzent_html(g.get("text", ""))}</div>'
                 + (f'<div class="mono unter">{html.escape(g["unter"])}</div>' if g.get("unter") else "") + '</div>')
        tw.append(f'tl.fromTo("{sel} .tafel", {{opacity:0, y:50}}, {{opacity:1, y:0, duration:0.55, ease:"power3.out", '
                  f'}}, {auftritt:.3f});')
    elif art == "einspieler" and not job.p("hf", g.get("datei", f"assets/einspieler_{b['id']}.mp4")).exists():
        # Platzhalter, solange das Video fehlt - sonst meldet lint missing_local_asset und
        # blockiert Bau und Storyboard fuer alle (parallel bauende Subagenten).
        inner = (f'<div class="tafel"><div class="mono label">EINSPIELER FEHLT</div>'
                 f'<div class="titel" style="font-size:44px">{b["id"]}: {html.escape(b.get("idee", ""))}</div></div>')
        tw.append(f'tl.fromTo("{sel} .tafel", {{opacity:0}}, {{opacity:1, duration:0.2}}, {auftritt:.3f});')
    elif art == "einspieler":
        # Fertig gerendertes Video als Grafik (z. B. eine vox-Collage). Das <video> liegt
        # AUSSERHALB der Grafik-Wurzel (kein getimter Vorfahr, lint), in einer ungetimten
        # Huelle unter der Kamera; hier nur das Ein- und Ausblenden der Huelle.
        eid = f"e-{b['id']}"
        quelle = g.get("datei", f"assets/einspieler_{b['id']}.mp4")
        fps_e = json_lesen(job.p("schnitt", "worte.json"))["fps"]
        skripte.append(f"/* einspieler {b['id']} */")
        b["_einspieler"] = (f'<div class="ebene einspieler" id="{eid}w" style="opacity:0">'
                            f'<video id="{eid}" src="{quelle}" muted playsinline data-start="{t0:.3f}" '
                            f'data-duration="{t1 - t0:.3f}" data-media-start="{0.25 / fps_e:.6f}" '
                            f'data-track-index="2" style="width:100%;height:100%;object-fit:cover"></video></div>')
        tw.append(f'tl.fromTo("#{eid}w", {{opacity:0}}, {{opacity:1, duration:0.3}}, {t0:.3f});')
        tw.append(f'tl.to("#{eid}w", {{opacity:0, duration:0.25}}, {ende:.3f});')
        tw.append(f'tl.set("#{eid}w", {{opacity:0}}, {ende + 0.251:.3f});')
    elif art == "eigen" and not job.p("hf", g.get("datei", f"grafiken/{b['id']}.html")).exists():
        # Platzhalter statt Abbruch: mehrere Subagenten bauen parallel, jeder ruft
        # bauen auf, waehrend die Grafiken der anderen noch fehlen.
        inner = (f'<div class="tafel"><div class="mono label">EIGENE GRAFIK FEHLT</div>'
                 f'<div class="titel" style="font-size:44px">{b["id"]}: {html.escape(b.get("idee", ""))}</div></div>')
        tw.append(f'tl.fromTo("{sel} .tafel", {{opacity:0}}, {{opacity:1, duration:0.2}}, {auftritt:.3f});')
    elif art == "eigen":
        datei = job.p("hf", g.get("datei", f"grafiken/{b['id']}.html"))
        roh = datei.read_text(encoding="utf-8")
        for m in re.finditer(r"<script[^>]*>(.*?)</script>", roh, re.S):
            skripte.append(m.group(1))
        inner = re.sub(r"<script[^>]*>.*?</script>", "", roh, flags=re.S)
        tw.append(f'if (SM.eigen["{b["id"]}"]) SM.eigen["{b["id"]}"](tl, document.getElementById("{gid}"), '
                  f'{auftritt:.3f}, {ende:.3f}, SM.stil); else console.error("eigen fehlt: {b["id"]}");')
    # Ausblenden: weicher Abgang, dann harter Endpunkt (Spruenge in der Zeitleiste
    # duerfen keinen Rest stehen lassen)
    tw.append(f'tl.to("{sel} .inh", {{opacity:0, y:-18, duration:{AUS - 0.04:.2f}, ease:"power2.in"}}, {ende:.3f});')
    tw.append(f'tl.set("{sel} .inh", {{opacity:0}}, {t1 - 0.001:.3f});')
    # Beginn auf 3 Stellen, Dauer ABgerundet mit 1 ms Luft: einzeln gerundet endete ein Clip
    # sonst 1 ms nach dem Start des naechsten (lint: overlapping_clips_same_track)
    c0 = round(t0, 3)
    cdauer = math.floor((t1 - c0) * 1000 - 1) / 1000
    markup = (f'<div class="clip g {art} {klasse} modus-{modus}" id="{gid}" data-start="{c0:.3f}" '
              f'data-duration="{cdauer:.3f}" data-track-index="3" data-layout-allow-overflow '
              f'style="{stil}"><div class="inh">{inner}</div></div>')
    return markup, tw


# --- Untertitel ----------------------------------------------------------

def geprueft_als_worte(job, worte):
    """Gepruefte Untertitel (transkript/untertitel_geprueft.json, Rohzeiten) als Wortliste
    auf der Schnitt-Zeitachse. Der TEXT kommt aus der geprueften Liste, die ZEITEN je Wort
    aus der Abschrift (Abgleich der Woerter), Unpassendes wird anteilig dazwischen gelegt.
    Was im Schnitt wegfaellt, faellt mit weg. Ohne Liste: None (dann gilt die Abschrift)."""
    import difflib
    from transkript import norm
    cues = json_lesen(job.p("transkript", "untertitel_geprueft.json"))
    if not cues:
        return None
    sl = json_lesen(job.p("schnitt", "schnittliste.json"))["abschnitte"]
    raus = []
    for c in cues:
        stuecke, pos = [], 0.0
        for a in sl:
            v, b = max(c["von"], a["von"]), min(c["bis"], a["bis"])
            if b > v:
                stuecke.append((pos + v - a["von"], pos + b - a["von"]))
            pos += a["bis"] - a["von"]
        behalten = sum(b - v for v, b in stuecke)
        if not stuecke or behalten < 0.5 * (c["bis"] - c["von"]):
            continue
        t0, t1 = stuecke[0][0], stuecke[-1][1]
        tokens = c["text"].split()
        kand = [w for w in worte if t0 - 0.15 <= w["von"] < t1 + 0.05]
        zeit = [None] * len(tokens)
        sm = difflib.SequenceMatcher(None, [norm(t) for t in tokens], [norm(w["w"]) for w in kand])
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                zeit[blk.a + k] = (kand[blk.b + k]["von"], kand[blk.b + k]["bis"])
        i = 0
        while i < len(tokens):              # Luecken anteilig nach Zeichenzahl fuellen
            if zeit[i] is not None:
                i += 1
                continue
            j = i
            while j < len(tokens) and zeit[j] is None:
                j += 1
            links = zeit[i - 1][1] if i > 0 else t0
            rechts = zeit[j][0] if j < len(tokens) else t1
            rechts = max(rechts, links + 0.12 * (j - i))
            laengen = [max(1, len(t)) for t in tokens[i:j]]
            summe, lauf_t = sum(laengen), links
            for k, l in zip(range(i, j), laengen):
                d = (rechts - links) * l / summe
                zeit[k] = (lauf_t, lauf_t + d)
                lauf_t += d
            i = j
        for k, t in enumerate(tokens):
            raus.append({"w": t, "von": round(zeit[k][0], 3), "bis": round(zeit[k][1], 3),
                         "cue_ende": k == len(tokens) - 1})
    return raus


def untertitel_bauen(job, worte, w0, w1, beats=None):
    """Wort-fuer-Wort-Untertitel: Gruppen bis 3 Woerter / 22 Zeichen, Bruch an Pausen.
    Mit gepruefter Liste kommt der Text aus ihr (siehe geprueft_als_worte)."""
    geprueft = geprueft_als_worte(job, worte)
    if geprueft is not None:
        worte = geprueft
    gruppen, akt = [], []
    for i, w in enumerate(worte):
        if w["von"] < w0 - 0.01 or w["von"] >= w1:
            continue
        if akt:
            laenge = sum(len(x["w"]) + 1 for x in akt) + len(w["w"])
            pause = w["von"] - akt[-1]["bis"]
            if (len(akt) >= 3 or laenge > 22 or pause > 0.3 or akt[-1].get("cue_ende")
                    or akt[-1]["w"].endswith((".", "?", "!", ",", "–"))):
                gruppen.append(akt)
                akt = []
        akt.append(w)
    if akt:
        gruppen.append(akt)
    W, H = job.masse
    y = 1490 if job.hochformat else 930
    markup, tw = [], []
    starts = [max(0.0, gr[0]["von"] - w0 - 0.04) for gr in gruppen]
    for k, gr in enumerate(gruppen):
        t0 = starts[k]
        # Ende spaetestens kurz VOR dem Start der naechsten Gruppe - nicht vor deren
        # erstem Wort (die Gruppe startet 0,04 s frueher; sonst ueberlappen die Clips,
        # lint: overlapping_clips_same_track)
        naechste = starts[k + 1] if k + 1 < len(gruppen) else (w1 - w0)
        t1 = min(max(gr[-1]["bis"] - w0 + 0.25, t0 + 0.5), naechste - 0.005, w1 - w0)
        if t1 - t0 < 0.2:
            continue
        uid = f"ut{k}"
        # Farbe nach dem Hintergrund des Beats, in dem die Gruppe steht: weiss auf
        # Papier ist unsichtbar (WCAG 1,15:1), Akzentrot auf Kamerabild ebenso.
        klasse = "auf-bild"
        mitte = (gr[0]["von"] + gr[-1]["bis"]) / 2   # Mitte, nicht Anfang: Gruppen beginnen oft knapp vor der Beatgrenze
        for b in beats or []:
            if b["von"] <= mitte < b["bis"]:
                klasse = farbe_fuer(b.get("modus", "vollbild"), b.get("hintergrund", "papier"))
                break
        spans = "".join(f'<span class="uw" id="{uid}w{j}">{html.escape(x["w"].strip(",."))}</span> '
                        for j, x in enumerate(gr))
        markup.append(f'<div class="clip ut {klasse}" id="{uid}" data-start="{t0:.3f}" data-duration="{t1 - t0:.3f}" '
                      f'data-track-index="5" style="top:{y}px"><div class="utz">{spans}</div></div>')
        for j, x in enumerate(gr):
            tw.append(f'tl.set("#{uid}w{j}", {{className:"uw an"}}, {max(t0, x["von"] - w0):.3f});')
            if j + 1 < len(gr):
                tw.append(f'tl.set("#{uid}w{j}", {{className:"uw war"}}, {max(t0, gr[j + 1]["von"] - w0):.3f});')
    return markup, tw


# --- Komposition ---------------------------------------------------------

CSS = """
@font-face { font-family:'Poppins'; src:url('assets/fonts/Poppins-Medium.ttf'); font-weight:500; }
@font-face { font-family:'Poppins'; src:url('assets/fonts/Poppins-SemiBold.ttf'); font-weight:600; }
@font-face { font-family:'Poppins'; src:url('assets/fonts/Poppins-Bold.ttf'); font-weight:700; }
@font-face { font-family:'Instrument Serif'; src:url('assets/fonts/InstrumentSerif-Italic.ttf'); font-style:italic; }
@font-face { font-family:'JetBrains Mono'; src:url('assets/fonts/JetBrainsMono-Variable.ttf'); font-weight:100 800; }
@font-face { font-family:'Caveat'; src:url('assets/fonts/Caveat-Variable.ttf'); font-weight:400 700; }
* { margin:0; padding:0; box-sizing:border-box; }
html, body { width:__WS__px; height:__HS__px; overflow:hidden; background:__PAPIER__; }
body { font-family:'Poppins', sans-serif; font-weight:600; -webkit-font-smoothing:antialiased; }
#buehne { position:absolute; left:0; top:0; width:__W__px; height:__H__px; overflow:hidden;
          transform-origin:0 0; __SKALA__ }
.ebene { position:absolute; left:0; top:0; width:__W__px; height:__H__px; }
#grund-papier { background:__PAPIER__;
  background-image: radial-gradient(rgba(0,0,0,.055) 1.2px, transparent 1.3px); background-size: 26px 26px; }
#grund-akzent { background:__AKZENT__; opacity:0; }
#grund-akzent::after { content:""; position:absolute; inset:0;
  background-image: radial-gradient(rgba(255,255,255,.55) 2.4px, transparent 2.6px); background-size: 22px 22px;
  -webkit-mask-image: radial-gradient(ellipse 42% 30% at 50% 48%, #000 0%, rgba(0,0,0,.5) 55%, transparent 100%);
          mask-image: radial-gradient(ellipse 42% 30% at 50% 48%, #000 0%, rgba(0,0,0,.5) 55%, transparent 100%); }
#grund-dunkel { background:__DUNKEL__; opacity:0;
  background-image: radial-gradient(rgba(255,255,255,.06) 1.2px, transparent 1.3px); background-size: 26px 26px; }
#rahmen { position:absolute; left:__RX__px; top:__RY__px; width:__RB__px; height:__RH__px;
          border-radius:__RAHMENRADIUS__px; box-shadow: 0 40px 90px rgba(0,0,0,.28), 0 8px 24px rgba(0,0,0,.18);
          background:transparent; opacity:0; }
#cam { position:absolute; left:0; top:0; width:__W__px; height:__H__px; transform-origin:0 0; overflow:hidden;
       clip-path: inset(calc(var(--ct, 0) * 1px) calc(var(--cr, 0) * 1px) calc(var(--cb, 0) * 1px)
                        calc(var(--cl, 0) * 1px) round calc(var(--crad, 0) * 1px)); }
#cam video { width:100%; height:100%; object-fit:cover; display:block; }
#ring { position:absolute; border-radius:50%; opacity:0;
        box-shadow: 0 0 0 6px __HELL__, 0 0 0 9px __AKZENT__, 0 24px 60px rgba(0,0,0,.35); }
#scrim { position:absolute; left:0; bottom:0; width:__W__px; height:__SCRIMH__px; opacity:0;
         background: linear-gradient(to top, rgba(0,0,0,.62), rgba(0,0,0,0)); }
.g { position:absolute; display:flex; flex-direction:column; justify-content:center; gap:22px; }
.g .inh { display:flex; flex-direction:column; justify-content:center; gap:22px; width:100%; height:100%; }
.g.modus-vollbild .inh, .g.modus-zoom .inh { justify-content:flex-end; }
.g.modus-blase .inh, .g.modus-grafik .inh { align-items:center; text-align:center; }
.g.modus-blase .zahl, .g.modus-grafik .zahl { justify-content:center; }
.w { display:inline-block; }
em { font-family:'Instrument Serif', serif; font-style:italic; font-weight:400; color:__AKZENT__;
     letter-spacing:-0.01em; padding-right:.06em; }
.mono { font-family:'JetBrains Mono', monospace; font-weight:500; letter-spacing:.14em; text-transform:uppercase; font-size:22px; }
.kopf { font-weight:700; line-height:1.02; letter-spacing:-0.025em; }
.auf-papier { color:__TINTE__; } .auf-akzent { color:__HELL__; } .auf-dunkel { color:__HELL__; }
.auf-akzent em { color:__TINTE__; }
.auf-bild { color:__HELL__; text-shadow: 0 4px 24px rgba(0,0,0,.45); }
/* Akzentrot direkt auf dem Kamerabild ist unlesbar (WCAG 1,1:1): dort weiss + rote Unterstreichung */
.auf-bild em { color:__HELL__; text-decoration: underline; text-decoration-color:__AKZENT__;
               text-decoration-thickness:.09em; text-underline-offset:.14em; }
.zahl { font-weight:700; line-height:.9; letter-spacing:-0.04em; display:flex; align-items:baseline; }
.lab { font-weight:600; line-height:1.05; }
ol { list-style:none; display:flex; flex-direction:column; gap:.42em; font-weight:600; }
ol li { display:flex; gap:.7em; align-items:baseline; }
ol .nr { color:__AKZENT__; font-size:.62em; }
.auf-akzent ol .nr { color:__TINTE__; }
.tafel { background:__HELL__; color:__TINTE__; border-radius:26px; padding:34px 38px;
         box-shadow: 0 30px 70px rgba(0,0,0,.18), 0 6px 18px rgba(0,0,0,.10); text-shadow:none; }
.tafel .label { color:__AKZENT__; margin-bottom:14px; font-size:20px; }
.tafel .titel { font-weight:700; line-height:1.05; letter-spacing:-0.02em; }
.tafel .text { margin-top:12px; font-weight:500; font-size:26px; line-height:1.35; opacity:.75; }
.karte .tafel .text { font-weight:600; opacity:1; line-height:1.2; margin:0; }
.karte .tafel .unter { margin-top:16px; color:__AKZENT__; }
.prompt .kopf { text-align:center; }
.prompt .feld { background:__HELL__; color:__TINTE__; border-radius:22px; padding:30px 36px;
                font-weight:500; font-size:40px; line-height:1.4; text-shadow:none; text-align:left;
                box-shadow: 0 30px 80px rgba(0,0,0,.25); max-width:1180px; align-self:center; }
.prompt .wort { white-space:nowrap; }
.prompt .cursor { display:inline-block; width:3px; height:1.1em; background:__AKZENT__; vertical-align:-0.18em; margin-left:2px; }
.ut { position:absolute; left:0; width:__W__px; display:flex; justify-content:center; }
.utz { font-weight:700; font-size:__UTGROESSE__px; letter-spacing:-0.01em; text-align:center;
       max-width:__UTBREITE__px; line-height:1.25; }
.ut.auf-bild .utz { color:#fff; background:rgba(0,0,0,.42); padding:.06em .32em; border-radius:.3em; }
.ut.auf-papier .utz { color:__TINTE__; }
.ut.auf-akzent .utz, .ut.auf-dunkel .utz { color:__HELL__; }
.uw { display:inline-block; padding:0 .14em; border-radius:.22em; }
/* Das gesprochene Wort als Plakette: lesbar auf jedem Grund (nur Farbe war es nicht) */
.uw.an { background:__AKZENT__; color:__HELL__; text-shadow:none; }
.ut.auf-akzent .uw.an { background:__HELL__; color:__TINTE__; }
"""


def gesicht_im_beat(job, b, global_face):
    """Gesicht DIESES Beats (Median der Boxen in seiner Zeit). Bei Material mit wechselnden
    Einstellungen und Personen liegt der Median ueber das ganze Video oft daneben - die
    Blase schnitt sonst an der Tafel ins Leere."""
    import statistics
    boxen = (json_lesen(job.p("analyse", "gesicht.json"), {}) or {}).get("boxen", [])
    drin = [x for x in boxen if x.get("x") is not None and b["von"] <= x["t"] < b["bis"]]
    if len(drin) < 2:
        return global_face
    return {k: statistics.median(x[k] for x in drin) for k in ("x", "y", "b", "h")}


def zustaende(beats, geo, W, H, job=None, global_face=None):
    """Fuer jeden Beat: Kamera-, Rahmen-, Hintergrundzustand (Ausschnitt je Beat am eigenen Gesicht)."""
    raus = []
    for b in beats:
        if job is not None:
            geo, _ = geometrie(job, gesicht_im_beat(job, b, global_face))
        m = b.get("modus", "vollbild")
        hg = b.get("hintergrund", "papier") if m in ("karte", "blase", "grafik") else "papier"
        raus.append({"cam": cam_zustand(geo[m], W, H), "rahmen": rahmen_zustand(geo[m], W, m),
                     "akzent": 1 if hg == "akzent" else 0, "dunkel": 1 if hg == "dunkel" else 0,
                     "ring": 1 if m == "blase" else 0,
                     "scrim": 1 if (m in ("vollbild", "zoom") and b.get("grafik")) else 0, "modus": m})
    return raus


def js_obj(d):
    teile = []
    for k, v in d.items():
        schluessel = k if re.match(r"^[A-Za-z_$][\w$]*$", k) else f'"{k}"'
        if isinstance(v, bool):
            wert = "true" if v else "false"
        elif isinstance(v, str):
            wert = '"' + v.replace('"', '\\"') + '"'
        else:
            wert = str(v)
        teile.append(f"{schluessel}:{wert}")
    return "{" + ", ".join(teile) + "}"


def komposition(job, bm, worte, geo, face_px, stil, w0, w1, cid, skala, globales_gesicht=None):
    # data-media-start = Abschnittsbeginn EXAKT aufs Raster + 1/4 Bild. HyperFrames zieht die
    # Bilder mit `-ss start ... fps=` heraus; das fps-Filter nimmt das naechstgelegene Bild
    # und kippt bei 1/2 Bild. Gemessen (30 und 29,97 fps): 0 bis 0,5 Bild Versatz -> richtig,
    # ab 0,6 -> ein Bild zu spaet. 1/4 ist die Mitte; ein auf 4 Stellen gerundeter Beginn
    # plus 1/2 Bild lag schon jenseits der Kante (Abschnitt ein Bild vor dem Ton).
    fps = json_lesen(job.p("schnitt", "worte.json"))["fps"]
    # HyperFrames rendert ceil(Dauer*fps) Bilder. Eine auf 3 Stellen gerundete Dauer
    # (15.2819 -> "15.282") ergab 459 statt 458 Bilder; beim Aneinanderhaengen rutschte
    # jeder folgende Abschnitt ein Bild nach hinten - das Bild lief dem Ton davon.
    # (N - 0,5)/fps mit voller Genauigkeit ergibt exakt N Bilder.
    D_wurzel = (round((w1 - w0) * fps) - 0.5) / fps
    W, H = job.masse
    beats = [b for b in bm["beats"] if b["von"] >= w0 - 1e-6 and b["bis"] <= w1 + 1e-6]
    alle = bm["beats"]
    zust_alle = zustaende(alle, geo, W, H, job, globales_gesicht)
    idx0 = alle.index(beats[0])
    vorher = zust_alle[idx0 - 1] if idx0 > 0 else zust_alle[idx0]
    D = w1 - w0
    tw = []
    # Anfangszustand = Zustand VOR dem ersten Beat dieses Fensters, damit der
    # Abschnitt exakt dieselben Bilder liefert wie das ganze Video an dieser Stelle.
    # gsap.set VOR der Zeitleiste: ein tl.set bei 0 wird im pausierten Zustand
    # nicht gezeichnet (lint: gsap_timeline_set_initial_hide) - Bild 0 waere falsch.
    anfang = [("#cam", js_obj(vorher["cam"])), ("#rahmen", js_obj(vorher["rahmen"])),
              ("#grund-akzent", f'{{opacity:{vorher["akzent"]}}}'),
              ("#grund-dunkel", f'{{opacity:{vorher["dunkel"]}}}'),
              ("#ring", f'{{opacity:{vorher["ring"]}}}'), ("#scrim", f'{{opacity:{vorher["scrim"]}}}')]
    vorab = [f'gsap.set("{sel}", {werte});' for sel, werte in anfang]
    gr_markup, skripte, einspieler = [], [], []
    untertitel = bool(job.cfg.get("untertitel"))
    for b in beats:
        i = alle.index(b)
        z, zv = zust_alle[i], (zust_alle[i - 1] if i > 0 else zust_alle[i])
        t0, t1 = b["von"] - w0, b["bis"] - w0
        b["_moduswechsel"] = z["modus"] != zv["modus"]
        if z["cam"] != zv["cam"]:
            dauer = 0.4 if {z["modus"], zv["modus"]} <= {"vollbild", "zoom"} else UEBERGANG
            # fromTo mit dem bekannten Vorzustand: der Browser kuerzt "round 0px" aus dem
            # berechneten clip-path, GSAP liest dann ein anderes Format und springt am Ende,
            # statt Ecken zu runden. immediateRender:false ist hier richtig - die Kamera ist
            # vorher sichtbar, ihr Zustand stammt aus dem vorigen Tween.
            ziel = dict(z["cam"], duration=dauer, ease="power3.inOut", immediateRender=False)
            tw.append(f'tl.fromTo("#cam", {js_obj(zv["cam"])}, {js_obj(ziel)}, {t0:.3f});')
        if z["rahmen"] != zv["rahmen"]:
            # Schatten erst, wenn die Kamera an der Karte ankommt; beim Verlassen sofort weg
            if z["rahmen"]["opacity"]:
                tw.append(f'tl.to("#rahmen", {{opacity:1, duration:0.3}}, {t0 + UEBERGANG * 0.6:.3f});')
            else:
                tw.append(f'tl.to("#rahmen", {{opacity:0, duration:0.15}}, {t0:.3f});')
                tw.append(f'tl.set("#rahmen", {{opacity:0}}, {t0 + 0.151:.3f});')   # harter Endpunkt
        for ebene, schluessel in (("#grund-akzent", "akzent"), ("#grund-dunkel", "dunkel"),
                                  ("#ring", "ring"), ("#scrim", "scrim")):
            if z[schluessel] != zv[schluessel]:
                if ebene == "#ring" and z[schluessel]:
                    # Ring erst, wenn die Kamera angekommen ist - sonst sitzt er neben ihr
                    tw.append(f'tl.to("#ring", {{opacity:1, duration:0.2}}, {t0 + UEBERGANG - 0.05:.3f});')
                elif ebene == "#ring":
                    tw.append(f'tl.to("#ring", {{opacity:0, duration:0.12}}, {t0:.3f});')
                    tw.append(f'tl.set("#ring", {{opacity:0}}, {t0 + 0.121:.3f});')
                else:
                    tw.append(f'tl.to("{ebene}", {{opacity:{z[schluessel]}, duration:0.4}}, {t0:.3f});')
                    if not z[schluessel]:
                        tw.append(f'tl.set("{ebene}", {{opacity:0}}, {t0 + 0.401:.3f});')
        if b.get("grafik"):
            _, face_px_b = geometrie(job, gesicht_im_beat(job, b, globales_gesicht))
            m, t = grafik_bauen(job, b, t0, t1, None, face_px_b, untertitel, worte, w0, skripte)
            if b["grafik"].get("art") == "einspieler" and "_einspieler" in b:
                einspieler.append(b.pop("_einspieler"))
            else:
                gr_markup.append(m)
            tw += t
    ut_markup, ut_tw = ([], [])
    if untertitel:
        ut_markup, ut_tw = untertitel_bauen(job, worte, w0, w1, alle)
    # Ring um die Blase
    bl = geo["blase"]["ziel"]
    ring_stil = f"left:{bl[0]}px;top:{bl[1]}px;width:{bl[2]}px;height:{bl[3]}px;"
    css = CSS
    ersatz = {"__W__": W, "__H__": H, "__WS__": round(W * skala), "__HS__": round(H * skala),
              "__SKALA__": f"transform: scale({skala});" if skala != 1 else "",
              "__PAPIER__": stil["papier"], "__AKZENT__": stil["akzent"], "__TINTE__": stil["tinte"],
              "__DUNKEL__": stil["dunkel"], "__HELL__": stil["hell"],
              "__RAHMENRADIUS__": geo["karte"]["r"],
              "__RX__": round(geo["karte"]["ziel"][0], 1), "__RY__": round(geo["karte"]["ziel"][1], 1),
              "__RB__": round(geo["karte"]["ziel"][2], 1), "__RH__": round(geo["karte"]["ziel"][3], 1),
              "__SCRIMH__": 520 if not job.hochformat else 900,
              "__UTGROESSE__": 74 if job.hochformat else 54, "__UTBREITE__": 940 if job.hochformat else 1500}
    for k, v in ersatz.items():
        css = css.replace(k, str(v))
    stil_js = {k: v for k, v in stil.items()}
    stil_js.update({"W": W, "H": H, "offset": round(w0, 4)})
    # Woerter dieser Komposition mit GLOBALER Zeit: eigene Grafiken haengen sich per
    # SM.zeit("Wort", ab) an Gesprochenes - lokal richtig im Gesamtvideo wie im Abschnitt.
    worte_js = json.dumps([[x["w"], round(x["von"], 3)] for x in worte if w0 - 0.5 <= x["von"] < w1 + 0.5],
                          ensure_ascii=False)
    doc = f"""<!doctype html>
<html lang="{job.cfg.get('sprache', 'de')}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width={round(W * skala)}, height={round(H * skala)}">
<script src="assets/gsap.min.js"></script>
<style>{css}</style>
<script>window.SM = {{ eigen: {{}}, stil: {js_obj(stil_js)}, worte: {worte_js},
  norm: function (w) {{ return String(w).toLowerCase().replace(/[^a-z0-9äöüß']/g, ""); }},
  zeit: function (wort, ab) {{ var z = SM.norm(wort); ab = ab || 0;
    for (var i = 0; i < SM.worte.length; i++) {{ if (SM.worte[i][1] >= ab - 0.05 && SM.norm(SM.worte[i][0]) === z)
      return SM.worte[i][1] - SM.stil.offset; }} return null; }} }};</script>
</head>
<body>
<div id="root" data-composition-id="{cid}" data-start="0" data-duration="{D_wurzel:.6f}"
     data-width="{round(W * skala)}" data-height="{round(H * skala)}">
<div id="buehne">
  <div class="ebene" id="grund-papier"></div>
  <div class="ebene" id="grund-akzent"></div>
  <div class="ebene" id="grund-dunkel"></div>
  {chr(10).join(einspieler)}
  <div id="rahmen"></div>
  <div id="cam"><video id="kamera" src="assets/schnitt.mp4" muted playsinline
       data-start="0" data-duration="{D_wurzel:.6f}" data-media-start="{round(w0 * fps) / fps + 0.25 / fps:.6f}" data-track-index="0"></video></div>
  <div id="ring" style="{ring_stil}"></div>
  <div id="scrim"></div>
  {chr(10).join(gr_markup)}
  {chr(10).join(ut_markup)}
</div>
</div>
<script>
{chr(10).join(skripte)}
</script>
<script>
window.__timelines = window.__timelines || {{}};
{chr(10).join(vorab)}
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tw)}
{chr(10).join(ut_tw)}
tl.set({{}}, {{}}, {D:.3f});
window.__timelines["{cid}"] = tl;
</script>
</body>
</html>
"""
    return doc


def assets_anlegen(job):
    hf = job.p("hf")
    (hf / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (hf / "compositions").mkdir(exist_ok=True)
    (hf / "grafiken").mkdir(exist_ok=True)
    if not (VORLAGEN / "gsap.min.js").exists() or not (VORLAGEN / "schriften").exists():
        fehler("Schriften/GSAP fehlen - einmal: sm.py einrichten --holen")
    for f in (VORLAGEN / "schriften").iterdir():
        ziel = hf / "assets" / "fonts" / f.name
        if not ziel.exists():
            shutil.copy2(f, ziel)
    shutil.copy2(VORLAGEN / "gsap.min.js", hf / "assets" / "gsap.min.js")
    quelle = job.p("schnitt", "schnitt.mp4")
    ziel = hf / "assets" / "schnitt.mp4"
    if ziel.exists() and (not os.path.samefile(quelle, ziel)):
        ziel.unlink()
    if not ziel.exists():
        try:
            os.link(quelle, ziel)          # fester Link: kein Platz verbraucht, kein Symlink-Aerger
        except OSError:
            shutil.copy2(quelle, ziel)
    json_schreiben(hf / "hyperframes.json", {"paths": {"blocks": "compositions", "assets": "assets"},
                                             "media": {"autoProxy": True}})


def bauen(job, skala=0.5):
    if not job.p("schnitt", "schnitt.mp4").exists():
        fehler("kein Schnitt - erst: sm.py schnitt <job>")
    if not beatmap_pruefen(job, still=True):
        beatmap_pruefen(job)
        fehler("Beatmap besteht die Pruefung nicht - erst beheben (sm.py beatmap <job> pruefen)")
    bm = json_lesen(job.p("beatmap.json"))
    worte = json_lesen(job.p("schnitt", "worte.json"))["worte"]
    stil = stil_laden(job)
    face = gesicht(job)
    geo, face_px = geometrie(job, face)
    assets_anlegen(job)
    hf = job.p("hf")
    def datei_von(b):
        g = b["grafik"]
        return g.get("datei", f"grafiken/{b['id']}.html" if g["art"] == "eigen" else f"assets/einspieler_{b['id']}.mp4")
    fehlend = [b["id"] for b in bm["beats"] if (b.get("grafik") or {}).get("art") in ("eigen", "einspieler")
               and not hf.joinpath(datei_von(b)).exists()]
    job.cfg.setdefault("stand", {})["eigen_fehlt"] = fehlend
    if fehlend:
        print(f"  ACHTUNG: eigene Grafiken fehlen noch ({', '.join(fehlend)}) - Platzhalter gesetzt, "
              "rendern verweigert, bis sie da sind")
    gueltig = {f"{a['id']}.html" for a in bm["abschnitte"]}
    for alt in (hf / "compositions").glob("*.html"):
        if alt.name not in gueltig:
            alt.unlink()

    def schreiben_wenn_neu(pfad, inhalt):
        # Unveraenderte Abschnitte behalten ihre Zeit - dann rendert `rendern`
        # wirklich nur, was sich geaendert hat.
        if not pfad.exists() or pfad.read_text(encoding="utf-8") != inhalt:
            pfad.write_text(inhalt, encoding="utf-8")
            return True
        return False

    schreiben_wenn_neu(hf / "index.html", komposition(job, bm, worte, geo, face_px, stil, 0.0,
                                                      bm["dauer"], "main", skala, face))
    geaendert = [a["id"] for a in bm["abschnitte"] if schreiben_wenn_neu(
        hf / "compositions" / f"{a['id']}.html",
        komposition(job, bm, worte, geo, face_px, stil, a["von"], a["bis"], a["id"], skala, face))]
    if geaendert:
        print(f"  geaendert: {', '.join(geaendert)}")
    job.cfg.setdefault("stand", {})["gebaut_skala"] = skala
    job.speichern()
    print(f"  gebaut: hf/index.html + {len(bm['abschnitte'])} Abschnitte, Skala {skala:g} "
          f"({'Entwurf' if skala < 1 else 'Endfassung'})")
    p = subprocess.run(hf_befehl("lint", hf), capture_output=True, text=True, env=hf_umgebung())
    aus = re.sub(r"\x1b\[[0-9;]*m", "", (p.stdout or "") + (p.stderr or ""))
    m = re.search(r"(\d+) error\(s\), (\d+) warning", aus)
    n_err = int(m.group(1)) if m else (0 if p.returncode == 0 else 1)
    print(f"  lint: {n_err} Fehler" + (f", {m.group(2)} Warnungen" if m else ""))
    for z in aus.splitlines():
        if z.strip().startswith(("✗", "⚠")) and "timeline_track_too_dense" not in z:
            print("    " + z.strip()[:220])
    job.cfg.setdefault("stand", {})["lint_ok"] = n_err == 0
    job.speichern()
    if n_err:
        fehler("HyperFrames-lint meldet Fehler - erst beheben")
    return p.returncode == 0
