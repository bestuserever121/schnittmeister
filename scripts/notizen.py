"""Job 6: Notizen -> Korrektur am Video -> Regel im Skill.

Jede Notiz durchlaeuft drei Stationen und ist erst danach erledigt:
  1. Am Video beheben.
  2. Die Regel in regeln/*.md finden, die den Fehler haette verhindern muessen,
     und sie umschreiben (oder eine neue anlegen). Regeln tragen IDs wie [4-07].
  3. `sm.py erledigt <job> N-003 --regel 4-07 --fix "..."` - prueft, dass die
     Regel-ID wirklich in regeln/ steht, und schreibt die Zeile ins lernlog.md.

Ohne Station 2 lernt das System nichts, und das naechste Video hat denselben Fehler.
"""
import re
from datetime import date, datetime

from gemeinsam import LERNLOG, REGELN, fehler, zeit_lesen, zeit_text

KOPF = re.compile(r"^## (N-\d{3}) \[(offen|erledigt|rueckfrage)\]", re.M)


def _lesen(job):
    pfad = job.p("notizen.md")
    if not pfad.exists():
        pfad.write_text(f"# Notizen — {job.cfg['name']}\n\n", encoding="utf-8")
    return pfad, pfad.read_text(encoding="utf-8")


def alle(job):
    _, text = _lesen(job)
    teile = KOPF.split(text)
    raus = []
    for i in range(1, len(teile), 3):
        kopf, _, rumpf = teile[i + 2].partition("\n")
        raus.append({"id": teile[i], "status": teile[i + 1], "kopf": kopf.strip(),
                     "text": rumpf.strip() or kopf.strip()})
    return raus


def offene(job):
    return [n for n in alle(job) if n["status"] == "offen"]


def aufnehmen(job, text, bei=None):
    pfad, inhalt = _lesen(job)
    nr = len(alle(job)) + 1
    nid = f"N-{nr:03d}"
    stelle = f" bei {zeit_text(zeit_lesen(bei))}" if bei else ""
    runde = job.cfg.get("pruef_laeufe", 0)
    jetzt = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    inhalt = inhalt.rstrip() + (f"\n\n## {nid} [offen]{stelle} · nach Pruefung {runde} · {jetzt}\n\n"
                                f"{text.strip()}\n")
    pfad.write_text(inhalt, encoding="utf-8")
    print(f"  {nid} aufgenommen{stelle}")


def zeigen(job, alle_zeigen=False, alle=False):
    liste = globals()["alle"](job)
    zeig = liste if (alle or alle_zeigen) else [n for n in liste if n["status"] == "offen"]
    if not zeig:
        print("  keine offenen Notizen")
    for n in zeig:
        print(f"  {n['id']} [{n['status']}] {n['kopf'].split('·')[0].strip()}: {n['text'].splitlines()[0][:100]}")


def regel_text(rid):
    """Sucht die Regel - [rid] in regeln/*.md und gibt Datei und VOLLEN Text zurueck
    (mit Folgezeilen bis zur naechsten Regel)."""
    for datei in sorted(REGELN.glob("*.md")):
        zeilen = datei.read_text(encoding="utf-8").splitlines()
        for i, zeile in enumerate(zeilen):
            if zeile.lstrip().startswith(f"- [{rid}]"):
                teile = [zeile.strip()]
                for z in zeilen[i + 1:]:
                    if not z.startswith("  ") or z.lstrip().startswith("- ["):
                        break
                    teile.append(z.strip())
                return datei, " ".join(teile)
    return None, None


def _notiz_zeit(notiz):
    m = re.search(r"(\d{4}-\d{2}-\d{2})(?: (\d{2}:\d{2}:\d{2}))?", notiz["kopf"])
    if not m:
        return 0.0
    return datetime.strptime(f"{m.group(1)} {m.group(2) or '00:00:00'}", "%Y-%m-%d %H:%M:%S").timestamp()


def erledigen(job, nid, regel, fix, leitfaden=False):
    from gemeinsam import BIBLIOTHEK
    pfad, inhalt = _lesen(job)
    stand = next((n for n in alle(job) if n["id"] == nid), None)
    if not stand or stand["status"] not in ("offen", "rueckfrage"):
        fehler(f"{nid} ist nicht offen (oder gibt es nicht)")
    if stand["status"] == "rueckfrage":
        inhalt = inhalt.replace(f"## {nid} [rueckfrage]", f"## {nid} [offen]", 1)
    notiz = stand
    seit = _notiz_zeit(notiz)
    if leitfaden:
        kand = [BIBLIOTHEK / "design" / "leitfaden.md", BIBLIOTHEK / "design" / "stil.json",
                job.p("design", "stil.json")]
        if not any(k.exists() and k.stat().st_mtime > seit for k in kand):
            fehler("Leitfaden/stil.json wurde seit der Notiz nicht geaendert - erst den Geschmack eintragen")
        datei, zeile = kand[0], "Leitfaden/Stil angepasst"
        regel = "Leitfaden"
    else:
        datei, zeile = regel_text(regel)
        if not zeile:
            fehler(f"Regel [{regel}] steht in keiner Datei unter {REGELN}. Erst die Regel schreiben "
                   f"oder umschreiben - das ist der Punkt dieses Jobs - dann erledigen.")
        if datei.stat().st_mtime <= seit:
            fehler(f"{datei.name} wurde seit der Notiz nicht geaendert - die Regel [{regel}] erst "
                   "umschreiben (oder neu anlegen), dann erledigen.")
    inhalt = inhalt.replace(f"## {nid} [offen]", f"## {nid} [erledigt]", 1)
    # Ergebnis unter die Notiz schreiben
    teile = inhalt.split(f"## {nid} [erledigt]", 1)
    rest = teile[1]
    naechste = rest.find("\n## N-")
    block, danach = (rest, "") if naechste < 0 else (rest[:naechste], rest[naechste:])
    block = block.rstrip() + f"\n\n- **Behoben:** {fix}\n- **Regel:** [{regel}] in `{datei.name}`\n"
    inhalt = teile[0] + f"## {nid} [erledigt]" + block + danach
    pfad.write_text(inhalt, encoding="utf-8")

    if not LERNLOG.exists():
        LERNLOG.write_text("# Lernlog\n\nJede Zeile: eine Notiz, die eine Regel veraendert hat.\n\n"
                           "| Datum | Job | Notiz | Regel | Neue Fassung |\n|---|---|---|---|---|\n",
                           encoding="utf-8")
    kurz = notiz["text"].splitlines()[0].replace("|", "/")[:90]
    neu_fassung = zeile.lstrip("-* ").replace("|", "/")[:400]
    with LERNLOG.open("a", encoding="utf-8") as f:
        f.write(f"| {date.today().isoformat()} | {job.cfg['name']} | {nid}: {kurz} | [{regel}] | {neu_fassung} |\n")
    print(f"  {nid} erledigt, [{regel}] ({datei.name}) im Lernlog vermerkt")


def rueckfragen(job, nid, frage):
    """Notiz laesst sich am Material nicht bestaetigen: nicht erledigen, sondern fragen."""
    pfad, inhalt = _lesen(job)
    if f"## {nid} [offen]" not in inhalt:
        fehler(f"{nid} ist nicht offen")
    inhalt = inhalt.replace(f"## {nid} [offen]", f"## {nid} [rueckfrage]", 1)
    teile = inhalt.split(f"## {nid} [rueckfrage]", 1)
    rest = teile[1]
    naechste = rest.find("\n## N-")
    block, danach = (rest, "") if naechste < 0 else (rest[:naechste], rest[naechste:])
    block = block.rstrip() + f"\n\n- **Rueckfrage:** {frage}\n"
    pfad.write_text(teile[0] + f"## {nid} [rueckfrage]" + block + danach, encoding="utf-8")
    print(f"  {nid}: Rueckfrage notiert - dem Nutzer stellen: {frage}")
