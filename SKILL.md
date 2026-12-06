---
name: schnittmeister
description: Use when raw talking-head footage (someone speaking to camera) should become a finished, edited video with motion graphics, or when a cut needs fixing from notes. Triggers - "schneide mein Video", "mach aus meiner Aufnahme ein fertiges Video", "Versprecher/Takes rausschneiden", "Motion Graphics wie bei Duncan", "Claude als Cutter", "edit my raw footage", "Notizen zum Schnitt", "das blitzt / Text kommt zu spaet / Grafik liegt auf meinem Gesicht", "Hooks aus erfolgreichen Videos fuer mein Skript". Not for footage without speech, game trailers or pure explainer animations (use vox-explainer, video-edit or hyperframes).
---

# Schnittmeister — Claude schneidet in sechs Jobs

**Nie das fertige Video in einem Rutsch.** Daran scheitert KI-Schnitt: zu viele
Entscheidungen auf einmal, also schlechte Entscheidungen. Stattdessen sechs Jobs,
einer nach dem anderen, jeder mit eigener Pruefung:

| # | Job | Befehl | Ergebnis | Regeln |
|---|---|---|---|---|
| 1 | Skript | `sm.py ausreisser <kanal>` | Hooks in `bibliothek/hooks.md`, `skript.md` | `regeln/1-skript.md` |
| 2 | Schnitt | `sm.py schnitt <job>` | `schnitt/schnitt.mp4` + Schnittbericht | `regeln/2-schnitt.md` |
| 3 | Design | `sm.py referenz …`, `sm.py beatmap <job> entwurf\|pruefen` | Leitfaden, `beatmap.json` | `regeln/3-design.md` |
| 4 | Grafik | `sm.py bauen` → `storyboard` → `rendern` | `render/entwurf.mp4`, spaeter `final.mp4` | `regeln/4-grafik.md` |
| 5 | Pruefung | `sm.py pruefen <job>` | Bericht, Kontaktboegen, `urteil.md` | `regeln/5-pruefung.md` |
| 6 | Notizen | `sm.py notiz` / `erledigt` | Regel umgeschrieben, `lernlog.md` | `regeln/6-notizen.md` |

`sm.py` ist `python3 ~/.claude/skills/schnittmeister/scripts/sm.py`. Jobs liegen unter
`~/Videos/schnittmeister/<job>/`. `sm.py status <job>` zeigt, wo ein Job steht.

**Das Regelwerk ist das Gedaechtnis.** Lies vor jedem Job seine Datei in `regeln/`.
Jede Notiz des Nutzers endet als umgeschriebene Regel (Job 6). Deshalb wird das
naechste Video besser, schneller und billiger. Keine einzelne Anweisung macht ein
gutes Video, sondern Monate von Notizen.

## Ablauf

```
sm.py einrichten                                   # einmal: prueft Werkzeuge, legt OpenCV-venv an
sm.py neu ~/Videos/roh.mp4 mein-video --sprache de --vokabular "Claude,HyperFrames"
sm.py schnitt mein-video                           # Job 2
#   -> schnitt/schnittbericht.md LESEN: alles Entfernte, "Bitte pruefen"-Stellen mit sm.py hoeren
sm.py beatmap mein-video entwurf                   # Job 3: Geruest, ein Beat je Satz
#   -> beatmap.json ausfuellen (Ideen, Modus, Grafik), dann:
sm.py beatmap mein-video pruefen                   # bis BESTANDEN
sm.py bauen mein-video && sm.py storyboard mein-video   # Job 4: erst Standbilder
#   -> JEDEN Storyboard-Bogen ansehen, korrigieren; ABNAHME 1 (siehe unten)
sm.py rendern mein-video                           # Entwurf, halbe Groesse, max. 4 parallel
sm.py pruefen mein-video                           # Job 5 - jeden Bogen ansehen, urteil.md
#   -> beheben, neu rendern (nur geaenderte Abschnitte), pruefen, bis alles ✓; ABNAHME 2
sm.py rendern mein-video --final && sm.py pruefen mein-video --final
```

Job 1 nur, wenn noch nicht gedreht ist. Bei fertigem Rohmaterial beginnt es mit Job 2.

## Abnahmen: hier zeigst du dem Nutzer etwas und wartest

Sonst ziehst du durch, entscheidest selbst und benennst es hinterher.

1. **Storyboard** (`storyboard/storyboard_*.jpg`): Bildsprache und Grafiken, bevor Renderzeit fliesst.
2. **Entwurf** (`render/entwurf.mp4` + Pruefbericht): erst danach `--final`.

Der Nutzer dreht selbst und hat das letzte Wort. Sein Geschmack unterscheidet das
Video, nicht die Werkzeuge.

## Job 1 · Skript (nur vor dem Dreh)

Ein gutes Video funktioniert nicht mit schlechtem Skript.
`sm.py ausreisser <kanal-url> [<kanal-url> …]` findet Videos, die den Median ihres
Kanals schlagen, und legt ihre Transkripte in `bibliothek/quellen/` ab. Hook,
Format und Aufbau jeder Quelle traegst du in `bibliothek/hooks.md` ein (Schema dort).
Dann schreibst du `skript.md` im selben Muster, als Satzliste zum Vorlesen.
Details: `regeln/1-skript.md`.

## Job 2 · Schnitt

`sm.py schnitt <job>` transkribiert einmal (whisper large-v3 lokal, der Ton bleibt
auf dem Rechner) und behaelt den **letzten sauberen Take jeder Zeile**. Entfernt
werden fruehere Takes, Neustarts im Satz, Stotterer, abgebrochene Woerter, Regie
("okay nochmal") und Zoegerlaute. Lange Stillen werden gekuerzt. Danach:
- `schnitt/schnittbericht.md` vollstaendig lesen. Jede "Bitte pruefen"-Zeile mit
  `sm.py hoeren <job> <sek>` nachhoeren.
- Falsch gehoerte Namen: `transkript/korrekturen.json` (`{"quad": "Claude"}`) und
  kuenftig `--vokabular` beim Anlegen. Danach `sm.py schnitt <job>` erneut.
  Es wird nicht neu transkribiert.
- Was die Automatik falsch macht, korrigierst du in `transkript/eingriffe.json` (Zeiten
  im Rohmaterial): `{"weg": [[3.9, 5.3]], "behalten": [[12.0, 14.5]]}`. `weg` nimmt
  den Bereich auch ohne Woerter heraus (graues Bild, Huster). Wortzeiten nie von Hand aendern.
- `--trocken` liefert nur Bericht und Schnittliste, ohne Render.

## Job 3 · Design

Grafiken ohne Plan werden PowerPoint-Folien, weil niemand gesagt hat, wie gut aussieht.
1. **Vorlagen zerlegen** (nur wenn eine neue Optik gewuenscht ist oder der vorhandene
   `bibliothek/design/leitfaden.md` nicht passt, sonst den Leitfaden wiederverwenden):
   `sm.py referenz <url|datei> --name <editor>` zieht Standbilder
   an Szenenwechseln, Bewegungsstreifen (10 Bilder/s) und die gemessene Palette.
   Jedes Bild ansehen. Wie kommt Text rein, wie gehen Szenen ineinander ueber?
   Ergebnis in `bibliothek/design/leitfaden.md` (+ Farben in `stil.json`).
   Fundgrube fuer Beispiele mit Prompt: promptmotion.com.
2. **Die Beatmap**, bevor eine einzige Grafik entsteht: `sm.py beatmap <job> entwurf`,
   dann Saetze zu **Ideen** zusammenlegen. **Eine Idee, eine Grafik, lange genug zum
   Lesen.** Nicht jeder Satz bekommt eine Grafik, und der Sprecher braucht Luft.
   Felder und Grafikarten: Kopf von `scripts/beatmap.py` und `regeln/4-grafik.md`.
3. `sm.py beatmap <job> pruefen` bis BESTANDEN. Eine Zeile im Plan zu aendern kostet
   nichts, eine fertige Grafik umzubauen kostet einen Render. Beats mit `"art": "eigen"`
   sind hier nur geplant (Warnung "noch nicht gebaut"), die Dateien entstehen in Job 4.

## Job 4 · Grafik

`sm.py bauen` erzeugt aus der Beatmap ein HyperFrames-Projekt (`hf/`). Das Kamerabild
liegt *in* der Komposition und kann Vollbild, Karte, Blase, Zoom oder weg sein.
Eingebaute Grafikarten: titel (mit `"sync": true` Wort fuer Wort zum Gesprochenen),
zahl, liste, schritt, prompt, karte. Alles Besondere ist `eigen`. Fehlt eine eigene
Grafik noch, setzt `bauen` einen sichtbaren Platzhalter, und `rendern` verweigert, bis
alle da sind. So koennen mehrere Subagenten parallel bauen. Untertitel Wort fuer Wort
sind im Hochformat Standard (`--untertitel ja|nein` beim Anlegen, oder `"untertitel"`
in `job.json`).

**Modellaufteilung.** Die teuren Modelle (Opus, Fable) denken: Beatmap, Leitfaden,
Gestaltungsentscheidungen. Die billigen, schnellen (Sonnet) bauen: Bei mehr als zwei
`eigen`-Grafiken bekommt **jeder Abschnitt einen eigenen Subagenten** (Agent-Tool,
`model: "sonnet"`), parallel in einer Nachricht. Auftrag an jeden Subagenten, in dieser Form:

> Baue die eigenen Grafiken fuer Abschnitt `<sid>` von Job `<job>`: Beats `<ids>`.
> Vertrag und Regeln: `~/.claude/skills/schnittmeister/regeln/4-grafik.md` (Abschnitt
> "eigen"). Leitfaden: `bibliothek/design/leitfaden.md`. Je Beat genau eine Datei
> `~/Videos/schnittmeister/<job>/hf/grafiken/<beat>.html`. Die Idee jedes Beats: <…>.
> Danach `python3 ~/.claude/skills/schnittmeister/scripts/sm.py bauen <job>` (lint muss
> 0 Fehler melden) und `… sm.py storyboard <job> --nur <ids>`, Bilder ansehen, nachbessern.
> Zahlen nur echte (aus dem Gesagten oder dem Schnittbericht), sonst keine.
> Nicht rendern. Melde: Dateien, was jede Grafik zeigt, offene Zweifel.

Subagenten rendern **nie**. Gerendert wird zentral mit `sm.py rendern`, hoechstens 4
Renders gleichzeitig (`SCHNITTMEISTER_MAX_RENDER`). Neun gleichzeitige Renders haben
im Vorbild den Rechner ausgereizt und sich gegenseitig abgebrochen.

**Reihenfolge, die Zeit und Tokens spart:** eine Grafik als Standbild
(`storyboard --nur b03`), dann das ganze Storyboard, dann der Entwurf in halber Groesse.
Volle Groesse erst nach Abnahme 2. Lange Endrenders laufen ueber Nacht und ueberleben
die Sitzung:
`systemd-run --user --unit sm-final-<job> python3 ~/.claude/skills/schnittmeister/scripts/sm.py rendern <job> --final`

## Job 5 · Pruefung

Der wichtigste Job. `sm.py pruefen <job>` tastet mit **10 Bildern je Sekunde** ab und
sucht die sechs Fehler:

| # | Fehler | gemessen an |
|---|---|---|
| 1 | Animation laeuft zweimal | Deckkraft jedes Elements in der Zeitleiste |
| 2 | Grafik blitzt nur auf (< 0,5 s) | sichtbare Laeufe je Grafik |
| 3 | Text zu spaet / zu kurz zum Lesen | Lesezeit, Abstand zum Ankerwort |
| 4 | Grafik auf dem Gesicht | Grafikrechteck gegen Gesicht (durch die Kamera gerechnet) |
| 5 | Wort zweimal hintereinander | fertiger Ton noch einmal abgeschrieben |
| 6 | Lippen laufen vom Ton weg | Ton und Bild gegen das Rohmaterial, Render gegen Schnitt (bildgenau) |
| + | Kontrast | `hyperframes check` (WCAG) gegen den echten Hintergrund |

Dann pruefst du **wie ein Mensch, nicht wie ein Computer**: Du siehst jeden Kontaktbogen
in `pruefung/boegen/` an, markierte (`!`) zuerst, auch die eigene Checkliste aus
`regeln/5-pruefung.md`, und traegst je Beat `ok` oder den Fehler in
`pruefung/urteil.md` ein. Fertig ist es erst, wenn der Bericht nur ✓ zeigt (oder jede
Ausnahme im Urteil begruendet ist) und kein `?` mehr im Urteil steht.

## Job 6 · Notizen

Jede Rueckmeldung zum Schnitt ist eine Notiz (je Punkt eine), wie an einen menschlichen Cutter:
1. `sm.py notiz <job> "Text blitzt bei 1:23" --bei 1:23`
2. Am Video beheben. Wurde dafuer neu geschnitten (`sm.py schnitt`), zuerst
   `sm.py beatmap <job> anpassen`: Das legt jeden Beat ueber seine Woerter an die
   neue Zeitachse.
3. **Die Regel finden, die den Fehler haette verhindern muessen**, und sie in
   `regeln/*.md` umschreiben (oder neu anlegen, mit naechster freier ID). Ist der
   Fehler maschinell erkennbar, auch den Pruefer erweitern.
4. `sm.py erledigt <job> N-001 --regel 4-12 --fix "…"`. Das bricht ab, wenn die
   Regel nicht in `regeln/` steht oder ihre Datei seit der Notiz unveraendert ist, und
   schreibt die Regel ins `lernlog.md`. Geschmack (Farbe, Tempo): `--leitfaden` statt
   `--regel`. Laesst sich eine Notiz am Material nicht bestaetigen: nicht erledigen,
   sondern `sm.py rueckfrage <job> N-001 "Gemessen …, welche Stelle meinst du?"`.

Keine Notiz wird ohne Regel geschlossen. Sonst hat das naechste Video denselben Fehler.

## Typische Fehler

| Fehler | Richtig |
|---|---|
| Ganzes Video in einem Prompt | Sechs Jobs, jeder mit Pruefung |
| Grafiken bauen ohne Beatmap | Erst Plan, `beatmap pruefen` bis BESTANDEN |
| Jeder Satz bekommt eine Grafik | Eine Idee, eine Grafik, lange genug stehen lassen |
| Karte mit dem gesagten Wort drauf | Die Sache im Bild passieren lassen (regeln/3-design.md) |
| Subagenten rendern selbst | Zentral rendern, hoechstens 4 gleichzeitig |
| Gleich in voller Groesse rendern | Storyboard, dann halbe Groesse, voll erst nach Abnahme |
| Pruefbericht gruen = fertig | Jeden Bogen ansehen, Urteil schreiben: graue Bilder, Lesbarkeit und Ruhe sieht nur das Auge |
| Notiz behoben, Regel nicht | Notiz gilt erst als erledigt, wenn die Regel umgeschrieben ist |
| Renders, Bilder, Caches in `/tmp` | `/tmp` ist ein kleines tmpfs, alles Grosse liegt im Jobordner |
| Wortzeiten von Hand verschieben | `eingriffe.json` (`weg`/`behalten`), sonst nichts |
