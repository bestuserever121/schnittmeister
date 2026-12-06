# Job 6 · Notizen

Nach jedem Ansehen gibt es Notizen, dieselben, die man einem menschlichen Cutter
gibt. Claude behebt sie und geht dann einen Schritt weiter: Es findet die Anweisung,
die den Fehler haette verhindern muessen, und schreibt sie um. Kein einzelner Prompt
macht ein gutes Video, sondern Monate von Notizen.

## Ablauf je Notiz

1. **Aufnehmen**, woertlich: `sm.py notiz <job> "<was der Nutzer gesagt hat>" --bei 1:23`.
   Eine Rueckmeldung mit mehreren Punkten wird zu mehreren Notizen, eine je Punkt.
2. **Beheben** am Video (Beatmap, eigene Grafik, Schnitt), neu rendern, `sm.py pruefen`.
3. **Ursache finden:** Welche Regel haette es verhindert? Zuordnung nach Symptom:
   | Symptom | Datei |
   |---|---|
   | Hook schwach, Aufbau zaeh | `1-skript.md` |
   | Versprecher drin, Wort abgeschnitten, Pause zu lang/kurz | `2-schnitt.md` |
   | Satz/Inhalt soll raus oder rein | `2-schnitt.md` (Schnitt) oder `1-skript.md` (Skript) |
   | zu viel/zu wenig Grafik, falsche Idee, Folienoptik, falscher Modus | `3-design.md` |
   | Animation, Uebergang, Lage, Schrift, Render | `4-grafik.md` |
   | Fehler kam durch die Pruefung | `5-pruefung.md` |
4. **Regel umschreiben** (oder neu, naechste freie ID der Datei). Eine gute Regel ist
   konkret und pruefbar: Zahl, Schwelle, Beispiel. Kein "achte auf …". Steht eine
   aehnliche Regel schon da, wird **sie** umgeschrieben, keine zweite daneben.
5. **Maschinell machen**, wenn moeglich: Ist der Fehler messbar, gehoert er zusaetzlich
   in `scripts/beatmap.py` (Plan) oder `scripts/pruefen.py` (Render).
6. **Schliessen:** `sm.py erledigt <job> N-003 --regel 3-17 --fix "…"`. Das bricht ab,
   wenn die Regel-ID nicht in `regeln/` steht oder ihre Datei seit der Notiz nicht
   geaendert wurde, und schreibt die ganze Regel in `lernlog.md`.
   - Geschmack (Farbe, Tempo, Schrift): statt `--regel` `--leitfaden`. Das verlangt,
     dass `bibliothek/design/leitfaden.md` oder `stil.json` seit der Notiz geaendert wurde.
   - Nicht nachvollziehbar (gemessen, nichts gefunden): **nicht** erledigen, sondern
     `sm.py rueckfrage <job> N-003 "Gemessen: … Welche Stelle meinst du?"`. Die Frage
     steht dann in `status` und geht an den Nutzer.

## Regeln

- [6-01] Keine Notiz wird ohne geaenderte oder neue Regel geschlossen (Geschmack: Leitfaden, [6-03]).
- [6-02] Wiederholt sich eine Notiz in einem spaeteren Video, war die Regel zu weich.
  Dann wird sie verschaerft oder maschinell geprueft, nicht nur nochmal behoben.
- [6-03] Geschmacksfragen des Nutzers (Farbe, Tempo, Ton) gehen in
  `bibliothek/design/leitfaden.md` bzw. `stil.json`, nicht als Regel, und werden mit
  `erledigt --leitfaden` geschlossen.
- [6-04] Wiederverwendbare eigene Grafiken (gut geworden, abgenommen) wandern nach
  `bibliothek/bausteine/` mit einer Zeile, wofuer sie taugen. Wiederverwendung macht
  jedes naechste Video billiger.
- [6-05] Eine Notiz, die sich am Material nicht bestaetigen laesst, wird nie still
  erledigt. Sie bekommt eine Rueckfrage mit Messwert.
