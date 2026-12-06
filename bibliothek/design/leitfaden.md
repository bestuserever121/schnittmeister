# Design-Leitfaden

Waechst mit jeder Vorlage (`sm.py referenz`) und jeder Geschmacksnotiz des Nutzers.
Erster Stand: vermessen am Vorbild "I taught Claude how to edit videos" von Duncan Rogoff
(youtube.com/watch?v=REAOFI534lk). Die Referenzbilder dazu legt `sm.py referenz` lokal unter
`referenzen/` ab; sie sind fremdes Material und deshalb nicht im Repo.

## Palette (gemessen mit `sm.py referenz`)

| Rolle | Farbe | Anteil |
|---|---|---|
| Akzent (Rot-Orange) | `#CF3310` | 13 % |
| Papier (fast weiss) | `#FEFFFD` | 25 % |
| Schwarz | `#000200` | 28 % |
| Raum/Haut (Kamerabild) | `#B2A8A1` | 14 % |

Steht in `stil.json` und gilt fuer alle Jobs, solange der Job kein eigenes
`design/stil.json` hat.

## Typografie

- Ueberschriften: schwere Grotesk (Poppins Bold), eng gesetzt (−0,025 em), klein- und gross.
- **Akzentwort** in kursiver Serife (Instrument Serif Italic) in der Akzentfarbe:
  "what *good* looks like", "15 *years*", "so *try* this", "Claude *fixes* it".
  Genau ein Akzentwort je Zeile, meist das bedeutungstragende.
- Beschriftungen in Mono, Versalien, gesperrt: "STEP 01 OF 06", "SKILL.md", "RAW.MOV · EVERY TAKE".

## Mechanik (wichtiger als die Optik)

1. **Wort fuer Wort zum Gesprochenen.** Ein Satz baut sich auf, waehrend er gesagt wird. Jedes neue
   Wort kommt unscharf und leicht versetzt herein und wird scharf (`titel` mit `"sync": true`).
2. **Harte Wechsel zwischen ganzen Zustaenden:** Sprecher ↔ weisse, schwarze oder rote Flaeche. Vor
   dem ersten Wort steht die Flaeche einen kurzen Moment leer (~0,2–0,3 s).
3. **Die Blase:** Sobald eine Grafik die ganze Flaeche nimmt, bleibt der Sprecher als runde Blase
   unten rechts mit duennem Akzentring. Die Stimme hat ein Gesicht (Modus `blase`).
4. **Kamera als Karte:** Das Kamerabild schrumpft zur abgerundeten Karte mit weichem Schatten,
   daneben gleitet eine Schrittkarte herein ("STEP 01 OF 06 · scripting") (Modus `karte` + `schritt`).
5. **"So, try this":** rote Flaeche mit Rasterpunkten in einer Ellipse, weisse Ueberschrift mit
   kursivem Akzentwort, darunter eine weisse Karte, in die der Prompt getippt wird (Modus `blase`,
   Hintergrund `akzent`, Grafik `prompt`).
6. **Echte Artefakte statt Symbole:** Dateinamen, Schnittzeitleiste, SKILL.md-Karte, Regeldatei
   `longform/rules/checklist.md`, als saubere Karten mit weichem Schatten (`eigen`).
7. **Zahlen gross,** Einheit als kursives Akzentwort: "600 million *tokens*", "$160", "6 *hours*".
8. **Texturen leise:** Punktraster in einer Ellipse, gepunktete Kreise. Nie Verlaeufe als Selbstzweck.
9. **Viel Leerraum.** Eine Idee je Bildschirm, lange genug zum Lesen stehen lassen.

## Nicht

- Folien mit Aufzaehlungspunkten ("sehr schoen, aber kein Edit").
- Fuer jeden Satz eine Grafik. Das Vorbild hat das nach Zuschauer-Kommentaren abgeschafft.
- Mehrere Schriften, Farben und Uebergangsarten durcheinander.
- Ein Schild mit dem Wort statt der Sache (siehe regeln/3-design.md [3-09]).

## Schulvideos und Sketche (aus einem Schul-Sketch)

- Namen beim Vorstellen als weisse Karte mit Rolle (Art `schritt`, Label "IN DIESEM FILM").
- Erklaerteile an der Tafel: Kreide-Notizen auf der echten Tafel statt Farbflaechen ([3-19]).
- Je Gag/Szene ein gezielter Bewegungsakzent ([3-20]); Zoom auf die Pointe.
- Kein Titel, der nur wiederholt, was die Untertitel schon zeigen.
