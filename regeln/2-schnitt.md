# Job 2 · Schnitt

Rohmaterial ist unordentlich: Versprecher, neu begonnene Saetze, Stille. Behalten
wird der **letzte saubere Take jeder Zeile**, alles andere fliegt raus, und zwar
nachvollziehbar.

## Regeln

- [2-01] Von mehreren Anlaeufen derselben Zeile bleibt der letzte vollstaendige. Ein
  Anlauf gilt als ueberholt, wenn ein spaeterer (bis 3 Anlaeufe / 40 s weiter) mit
  denselben Woertern beginnt.
- [2-02] Alles Entfernte steht mit Zeit, Text und Grund in `schnitt/schnittbericht.md`.
  Den Bericht vor Job 3 vollstaendig lesen.
- [2-03] Automatisch fallen als Fueller nur reine Zoegerlaute, **je Sprache**: deutsch
  äh, ähm, öh, hm, mhm; englisch uh, um, er, erm. Englisches "er", "um", "eh" sind im
  Deutschen echte Woerter ("Er kommt gleich, er wartet …" flog sonst raus).
  "also", "genau", "halt", "like" bleiben: Am Satzanfang tragen sie den Satz.
- [2-20] **Fuellsaetze** (ganze Saetze ohne neue Information, die nur Zustimmung holen:
  "you know what I mean", "trust me", "du kennst das sicher", "ihr wisst, was ich meine")
  sucht Claude vor Job 3 im "Behaltenen Text" und **schlaegt sie bei Abnahme 1 vor**. Raus
  per `eingriffe.json` `weg` erst nach Zustimmung (Rohzeit vom Ausklingen des Satzes davor
  bis vor den naechsten Anlaut, am Pegel gemessen). Was gesagt wird, entscheidet der Sprecher.
  (Notiz N-002 in _test-frisch3: Ein solcher Satz stand im Entwurf, der Nutzer wollte ihn nicht.)
- [2-04] Pausen stehen nicht im whisper-Transkript (die Wortluecken sind exakt 0).
  Stille wird am Signal gemessen, die Schwelle aus dem Ruhepegel der Aufnahme gerechnet
  (`ruhe + 0,45 · (sprache − ruhe)`, geklemmt auf −70…−28 dB). Eine feste Schwelle
  ist eine Wette auf den Pegel. Jede Stille ueber 0,60 s wird auf 0,22 s gekuerzt
  (`STILLE_MAX`/`STILLE_REST` in `schnitt.py`); Atmer ueber der Schwelle zaehlen als Ton
  und bleiben. **Notiz "Pause zu lang/zu kurz":** erst am fertigen Ton messen (Luecke vom
  Ausklingen unter −30 dB bis zum naechsten Anlaut, 10–20-ms-Fenster) und den Messwert in
  die Notiz schreiben. Ist die Luecke ≥ 0,3 s, per `eingriffe.json` `weg` auf 0,15–0,25 s
  kuerzen. Ist sie kuerzer, gibt es nichts zu kuerzen (Atmer, Wortsperre [2-05]): nicht
  blind schneiden, sondern mit Messwert zurueckfragen, welche Stelle gemeint ist.
  In _test-frisch3 (N-001) lagen nach dem ersten Satz 0,13 s, die laengste Pause im ganzen
  Schnitt war 0,27 s.
- [2-05] Wortsperre: Ein Schnitt, der ein behaltenes Wort beruehrt, wird nie gemacht.
- [2-06] Schnittkanten gehen nach aussen auf die gemessene Lautstaerkeflanke, dann aufs
  Bildraster. Sonst laufen Bild- und Tonlaenge je Abschnitt auseinander.
- [2-07] Der Ton wird samplegenau in numpy montiert, mit einer Blende je Naht, deren
  einlaufender Teil *vor* dem naechsten Abschnitt liegt. **Nie `acrossfade` hinter
  `concat`**: Es verkuerzt jede Naht um die Blendenlaenge, und bei 100 Schnitten laeuft
  der Ton 2 s vor dem Mund.
- [2-08] Ton zeitgenau dekodieren (`aresample=async=1:first_pts=0`). Sonst verschluckt
  ffmpeg einen verspaeteten Tonbeginn, und jede Messung ist um genau diesen Betrag
  verschoben.
- [2-09] Einmal transkribieren (`transkript/worte.json`), danach nur noch daraus
  ableiten. Rechtschreibung korrigiert `transkript/korrekturen.json`, nur Text, nie
  Zeiten. Namen von Anfang an als `vokabular` (sonst hoert whisper "quad" statt "Claude").
- [2-10] whisper glaettet: Ein abgebrochener Anlauf verschwindet manchmal aus dem
  Text, sein Ton haengt dann an einem Nachbarwort. Woerter ueber 1,6 s Dauer stehen
  deshalb unter "Bitte pruefen". Jede solche Stelle mit `sm.py hoeren <job> <sek>`
  nachhoeren.
- [2-11] Der erste Wortstempel nach langer Stille ist zu frueh (das Wort schluckt die
  Stille). Kanten deshalb nie allein aus Wortzeiten setzen, sondern Stille am Ton messen.
- [2-12] Kleines Material wird auf die Formatgroesse hochgezogen (nie verkleinert),
  bevor Grafik daraufkommt. Sonst rechnet der Export die Schrift herunter.
- [2-13] GPU-whisper (Vulkan-Build, `whisper_gpu` + `whisper_gpu_geraet` in der Konfiguration) lohnt sich erst ab ~150 s Ton, weil der
  Shader-Anlauf ~150 s kostet. Darunter CPU.
- [2-14] Ohne Sprache halluziniert whisper (endlose Wiederholungen). Die Warnung
  "Halluzinationsverdacht" ernst nehmen: Dann ist dieser Skill der falsche Weg.
- [2-15] Woerter werden den gemessenen Sprechbereichen zugeordnet, nach dieser
  Reihenfolge: wo das Wort **beginnt**, dann wo es endet, dann die Mitte. Liegt es ganz
  in einer Stille, gehoert es zum naechsten Sprechbereich (bis 2,5 s), sonst zum vorigen.
  Danach werden die Zeiten in den Bereich geklemmt, so werden Pausen messbar. whisper
  verlaengert Wortenden gern in die Pause ("Graphics" 7,71–9,21 s, gesprochen 7,48–7,90)
  und stempelt das erste Wort nach einer Pause zu frueh. Beides wuerde sonst Takes
  verschmelzen (ein doppelter Take blieb unerkannt) oder Wortenden kappen.
- [2-16] Handeingriffe nur ueber `transkript/eingriffe.json`: `weg` (Bereiche raus, auch
  ohne Woerter, z. B. graues Bild) und `behalten` (Automatik ueberstimmen). Wortzeiten in
  `worte.json` werden nie von Hand geaendert.
- [2-17] Sperre nach dem Auswaehlen: Abschnitte geordnet, ohne Ueberlappung, Summe nie
  laenger als das Rohmaterial. Sonst bricht der Schnitt ab, statt Material zu verdoppeln.
- [2-18] Bildrate auf die NAECHSTE gaengige Rate schnappen, nicht die erste passende einer
  Liste (aus 30/1 wurde sonst 29,97, und alle 33 s fiel ein Bild weg).
- [2-19] Liegt im Polster vor dem ersten oder nach dem letzten Wort eines Abschnitts ein
  harter Bildwechsel (Szenenwechsel > 0,35), wird er zur Kante. Sonst stehen fremde
  Bilder im Schnitt (graue Tafel, Hand vor der Linse, Klappe).
- [2-21] Schnitt mitten im Redefluss (das entfernte Wort grenzt ohne Stille an das
  behaltene): Die Kante liegt am leisesten 10-ms-Moment vor dem ersten bzw. nach dem
  letzten behaltenen Wort (bis 0,35 s Suchweite), nicht an einer Pegelschwelle. whisper
  stempelte "Most" 0,22 s zu spaet, die Schwelle griff im Redefluss nicht, und der
  Wortanfang fehlte. Reicht das nicht, erweitert `eingriffe.json` `behalten` den Schnitt.
- [2-22] Abgebrochenes Wort heisst: kurzes Wortstueck mit Strich ("wür–", hoechstens 3 Zeichen)
  oder der Anfang des naechsten Worts ("ver, ver, äh, verschiedene"). Ein ganzes Wort mit
  Strich ("würden-", "von-") ist eine Unterbrechung durch den anderen Sprecher und bleibt.
- [2-23] Gespielte Szenen (Sketch, Dialog): Pausen tragen dort das Timing, also in `job.json`
  `"stille_max": 1.0, "stille_rest": 0.4` statt 0,6/0,22. Absichtliche Wiederholungen
  (ein Satz als Running Gag ×2, Hin und Her zweier Sprecher) schuetzt `behalten`,
  sonst haelt die Take-Erkennung sie fuer fruehere Takes.
