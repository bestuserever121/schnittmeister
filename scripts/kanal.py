"""Job 1: Hooks und Formate von Videos, die ihren eigenen Kanal schlagen.

  sm.py ausreisser <kanal-url> [<kanal-url> ...] [--top 3] [--anzahl 30] [--faktor 1.5]

Ein Video ist ein Ausreisser, wenn es deutlich mehr Aufrufe hat als der Median
seines Kanals - dann lag es am Video (Hook, Format), nicht an der Reichweite.
Fuer die besten wird das Transkript geholt und als Quelle in
bibliothek/quellen/ abgelegt. Daraus schreibt Claude bibliothek/hooks.md fort.

Lehrgeld:
  * KI-synchronisierte Videos haben viele "<sprache>-orig"-Untertitel. yt-dlp waehlt
    sonst die erste (z. B. Arabisch). Hier wird die Spur der echten Videosprache
    genommen ("language" in den Metadaten -> "en-orig").
  * YouTube antwortet schnell mit 429. Dann warten und erneut versuchen, nicht
    Schluessel/Clients wechseln.
"""
import json
import re
import statistics
import subprocess
import tempfile
import time
from datetime import date
from pathlib import Path

from gemeinsam import BIBLIOTHEK, fehler, zeit_text


def ytdlp(args, versuche=4):
    warte = 20
    for i in range(versuche):
        p = subprocess.run(["yt-dlp", "--no-warnings", *args], capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout
        if "429" in p.stderr and i + 1 < versuche:
            print(f"    YouTube bremst (429) - warte {warte} s ...")
            time.sleep(warte)
            warte *= 2
            continue
        raise RuntimeError(p.stderr.strip()[-600:])
    raise RuntimeError("yt-dlp: zu viele Versuche")


def kanal_liste(url, anzahl):
    if re.search(r"youtube\.com/(@[^/]+|channel/[^/]+|c/[^/]+)/?$", url):
        url = url.rstrip("/") + "/videos"
    d = json.loads(ytdlp(["--flat-playlist", "-J", "--playlist-end", str(anzahl), url]))
    eintraege = [e for e in d.get("entries", []) if e and e.get("id")]
    return d.get("channel") or d.get("uploader") or d.get("title") or url, eintraege


def vtt_zu_text(vtt):
    """Rollende Auto-Untertitel zu sauberen Zeilen mit Zeit."""
    zeilen, letzte = [], ""
    t = None
    for z in vtt.splitlines():
        m = re.match(r"(\d+):(\d+):([\d.]+) -->", z)
        if m:
            t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            continue
        z = re.sub(r"<[^>]+>", "", z).strip()
        if not z or z == "WEBVTT" or z.startswith(("Kind:", "Language:")) or t is None:
            continue
        if z == letzte or letzte.endswith(z):
            continue
        neu = z[len(letzte):].strip() if z.startswith(letzte) and letzte else z
        letzte = z
        if neu:
            zeilen.append((t, neu))
    return zeilen


def transkript(video_id):
    info = json.loads(ytdlp(["-J", "--skip-download", f"https://www.youtube.com/watch?v={video_id}"]))
    sprache = (info.get("language") or "en").split("-")[0]
    auto = info.get("automatic_captions") or {}
    manuell = info.get("subtitles") or {}
    wahl = None
    for kand in (sprache, f"{sprache}-orig"):
        if kand in manuell:
            wahl = ("manuell", kand)
            break
    if not wahl:
        for kand in (f"{sprache}-orig", sprache):
            if kand in auto:
                wahl = ("auto", kand)
                break
    if not wahl:
        return info, sprache, []
    with tempfile.TemporaryDirectory() as tmp:
        art = "--write-subs" if wahl[0] == "manuell" else "--write-auto-subs"
        ytdlp([art, "--skip-download", "--sub-langs", wahl[1], "--sub-format", "vtt",
               "-o", f"{tmp}/v.%(ext)s", f"https://www.youtube.com/watch?v={video_id}"])
        dateien = list(Path(tmp).glob("*.vtt"))
        if not dateien:
            return info, sprache, []
        return info, sprache, vtt_zu_text(dateien[0].read_text(encoding="utf-8"))


def quelle_schreiben(info, sprache, zeilen, verh, kanal):
    vid = info["id"]
    name = re.sub(r"[^\w-]+", "-", kanal.lower()).strip("-")[:30]
    pfad = BIBLIOTHEK / "quellen" / f"{name}_{vid}.md"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    hook = [f"[{zeit_text(t)}] {x}" for t, x in zeilen if t < 45]
    absaetze, akt, start = [], [], 0.0
    for t, x in zeilen:
        if not akt:
            start = t
        akt.append(x)
        if t - start > 25:
            absaetze.append(f"[{zeit_text(start)}] " + " ".join(akt))
            akt = []
    if akt:
        absaetze.append(f"[{zeit_text(start)}] " + " ".join(akt))
    kapitel = "\n".join(f"- {zeit_text(c['start_time'])} {c['title']}" for c in info.get("chapters") or [])
    text = f"""# {info.get('title')}

- Kanal: {kanal} · Aufrufe: {info.get('view_count', 0):,} ({verh:.1f}× Kanal-Median) · Dauer {zeit_text(info.get('duration') or 0)}
- URL: https://www.youtube.com/watch?v={vid} · Sprache: {sprache} · geholt {date.today().isoformat()}

## Erste 45 Sekunden (der Hook)

{chr(10).join(hook) or '(kein Transkript)'}

## Kapitel

{kapitel or '(keine)'}

## Transkript

{chr(10).join(absaetze) or '(kein Transkript)'}

## Beschreibung

{(info.get('description') or '').strip()[:1500]}
"""
    pfad.write_text(text, encoding="utf-8")
    return pfad


def ausreisser(kanaele, top=3, anzahl=30, faktor=1.5):
    kandidaten = []
    for url in kanaele:
        print(f"  lese {url} ...")
        try:
            kanal, eintraege = kanal_liste(url, anzahl)
        except RuntimeError as e:
            print(f"    uebersprungen: {e}")
            continue
        mit = [e for e in eintraege if e.get("view_count")]
        if len(mit) < 5:
            print(f"    zu wenige Videos mit Aufrufzahl ({len(mit)})")
            continue
        median = statistics.median(e["view_count"] for e in mit)
        for e in mit:
            kandidaten.append((e["view_count"] / median, kanal, e))
        print(f"    {kanal}: {len(mit)} Videos, Median {median:,.0f} Aufrufe")
    if not kandidaten:
        fehler("keine Videos gefunden")
    kandidaten.sort(key=lambda x: -x[0])
    print("\n  Ausreisser (Aufrufe ÷ Kanal-Median):")
    for verh, kanal, e in kandidaten[:12]:
        mark = "→" if verh >= faktor else " "
        print(f"   {mark} {verh:5.1f}×  {e['view_count']:>11,}  {kanal[:22]:22s}  {e.get('title', '')[:60]}")
    auswahl = [k for k in kandidaten if k[0] >= faktor][:top]
    if not auswahl:
        print(f"  kein Video schlaegt seinen Kanal um {faktor}× - nehme die {top} staerksten")
        auswahl = kandidaten[:top]
    print("\n  hole Transkripte ...")
    for verh, kanal, e in auswahl:
        try:
            info, sprache, zeilen = transkript(e["id"])
            pfad = quelle_schreiben(info, sprache, zeilen, verh, kanal)
            print(f"    {pfad.relative_to(BIBLIOTHEK.parent)} ({len(zeilen)} Zeilen)")
        except RuntimeError as err:
            print(f"    {e['id']}: {err}")
        time.sleep(3)
    print("\n  Jetzt: jede Quelle lesen, Hook + Format + Struktur in bibliothek/hooks.md eintragen,")
    print("  dann das Skript im selben Muster schreiben (regeln/1-skript.md).")
