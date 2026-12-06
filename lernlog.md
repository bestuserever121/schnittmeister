# Lernlog

Jede Zeile: eine Notiz (oder ein Fund der Pruefung), die eine Regel veraendert hat.
`sm.py erledigt` haengt hier automatisch an. Die ersten Eintraege stammen aus dem Bau
des Skills (2026-12-06), getestet an einem Rohschnitt mit eingebauten Versprechern.

| Datum | Job | Notiz | Regel | Neue Fassung |
|---|---|---|---|---|
| 2026-12-06 | _test-takes | Pruefung: Prompt-Karte steht vor dem Einblenden schon auf dem Gesicht, blinkt weg, kommt neu | [4-01] | Einblenden als fromTo MIT immediateRender; nie immediateRender:false ohne CSS-Startzustand opacity:0 |
| 2026-12-06 | _test-takes | Pruefung zaehlte Auftritte ueber die ganze Grafik, ein sichtbares Nachbarelement verdeckte das Wiederauftauchen | [5-01] | Auftritte je Element zaehlen, nicht je Grafik |
| 2026-12-06 | _test-takes | lint: tl.set bei 0 wird pausiert nicht gezeichnet, Abschnitt 2 startet im falschen Kamerazustand | [4-02] | Anfangszustaende per gsap.set vor der Zeitleiste |
| 2026-12-06 | _test-takes | Storyboard-Bogen zeigte nur 2 leere Kacheln | [4-13] | Bildfolgen fuer tile im selben Pixelformat, sonst verliert tile still alle Bilder davor |
| 2026-12-06 | _test-takes | Prompt-Text lief rechts aus der Karte (&nbsp; zwischen den Zeichen = kein Umbruch) | [4-06] | Tipptext als Zeichen-Spans, wortweise gebuendelt |
| 2026-12-06 | _test-takes | Pruefung: "6 steps" nur 1,7 s lesbar, die Beatmap-Pruefung hatte bestanden | [3-06] | Lesbare Zeit = nach Einblenden (+0,35 bei Moduswechsel, +0,3 bis lesbar), vor Abgang (−0,32) - gleiche Rechnung in Plan und Pruefung |
| 2026-12-06 | _test-takes | Wort-fuer-Wort-Titel an "got *a* lot *better*" statt "built *a better system*" ausgerichtet | [3-16] | sync richtet an der dichtesten passenden Wortfolge aus |
| 2026-12-06 | _test-takes | Mund-gegen-Ton-Korrelation schwankte um ±240 ms, ein 200-ms-Versatz blieb unentdeckt | [5-06] | Lippen = Ton und Bild gegen Rohmaterial an 40 Stellen (exakt), Render gegen Schnitt |
| 2026-12-06 | _test-takes | Versetzter Ton gemessen als −25 statt −203 ms (start_time verschluckt) | [2-08] | Ton zeitgenau dekodieren (aresample=async=1:first_pts=0) |
| 2026-12-06 | _test-takes | acrossfade verkuerzt jede Naht (in schnittraum entdeckt) | [2-07] | Ton samplegenau in numpy, Blende aus Material vor dem naechsten Abschnitt |
| 2026-12-06 | _test-takes | whisper hoerte "quad" statt "Claude" | [2-09] | Namen von Anfang an als vokabular in den Prompt |
| 2026-12-06 | _test-hoch | N-001: In der Liste am Ende steht 'Pruefung' statt 'Prüfung' – Umlaute sind im Bild falsch | [3-17] | [3-17] Text im Bild mit echten Umlauten und ß (Prüfung, für, Größe), nie ae/oe/ue/ss |
| 2026-12-06 | _test-hoch | Boegen: Unter der Kamerakarte im Hochformat hing ein schwarzes Feld (Rahmen mit Buehnen-Seitenverhaeltnis skaliert) | [4-20] | Kartenschatten fest auf dem Kartenrechteck, blendet nur |
| 2026-12-06 | _test-hoch | Boegen: weisse Untertitel auf Papier unsichtbar, Akzentwort auf Video unlesbar - Pruefung war gruen | [4-19] | Untertitelfarbe nach Beat-Hintergrund, Plakette fuers gesprochene Wort, Akzent auf Video weiss+unterstrichen |
| 2026-12-06 | _test-hoch | Kontrast wurde gar nicht maschinell geprueft | [5-11] | hyperframes check (WCAG) als Pruefung, Ein-/Ausblendphasen ausgenommen |
| 2026-12-06 | _test-hoch | Ring der Blase erschien neben der noch fahrenden Kamera | [4-20] | Ring erst bei Ankunft der Kamera |
| 2026-12-06 | _test-hoch | Kamera wurde schlagartig rund (clip-path nicht interpoliert) | [4-18] | Ausschnitt ueber CSS-Variablen, clip-path per calc() |
| 2026-12-06 | _test-hoch | Subagent: Zaehler auf '100 %' ohne Bedeutung | [4-16] | Zahlen in Grafiken echt oder keine |
| 2026-12-06 | _test-hoch | Subagent: Untertitel-Clips ueberlappten 0,02 s (lint-Fehler) | [4-22] | Gruppenende vor dem Start der naechsten Gruppe; rendern verweigert bei lint-Fehlern |
| 2026-12-06 | _test-frisch | Frischer Agent: doppelter Take blieb stehen (whisper stempelte Take-B-Woerter in die Stille) | [2-15] | Woerter den gemessenen Sprechbereichen zuordnen, Wortanfang zuerst |
| 2026-12-06 | _test-frisch | Frischer Agent: kein Hebel fuer Handkorrekturen, er aenderte Wortzeiten | [2-16] | eingriffe.json mit weg/behalten |
| 2026-12-06 | _test-frisch | Frischer Agent: Pruefung haette den doppelten Satz durchgelassen | [5-05] | Fuenf-Wort-Folgen innerhalb 40 s |
| 2026-12-06 | _test-frisch | Frischer Agent: 30 fps als 29,97 erkannt | [2-18] | naechste gaengige Rate |
| 2026-12-06 | _test-frisch | Frischer Agent: beatmap pruefen verlangte eigene Grafik schon in Job 3 | [4-22] | fehlende eigene Grafik = Warnung + Platzhalter, rendern verweigert |
| 2026-12-06 | _test-takes | Regression: Woerter mit Dauer 0 als 'in Stille' gewertet, Schnitt laenger als Rohmaterial | [2-17] | Sperre: Abschnitte geordnet, ueberlappungsfrei, nie laenger als roh |
| 2026-12-06 | _test-frisch | Frischer Agent: zwei graue Bilder am Anfang (Polster reichte in die Fuelltafel) | [2-19] | Szenenwechsel im Polster wird zur Kante |
| 2026-12-06 | _test-takes | Pruefung [5-06]: Abschnitt 2 zeigte durchweg das vorige Bild (data-media-start auf 4 Stellen gerundet) | [4-23] | data-media-start + halbes Bild (gemessen: +1 ms falsch, +1/2 Bild richtig) |
| 2026-12-06 | _test-takes | Pruefung [5-06]: ab Abschnitt 2 Bild 1 Bild hinter dem Ton - HyperFrames rendert ceil(D*fps), D war auf 3 Stellen aufgerundet | [4-24] | Wurzeldauer (N-0,5)/fps, Bildzahl je Abschnitt und gesamt exakt pruefen |
| 2026-12-06 | _test-frisch3 | N-001: Am Anfang ist die Pause nach dem ersten Satz zu lang | [2-04] | Pausenziel ausgeschrieben (>0,60 s -> 0,22 s, Atmer bleiben); Notiz 'Pause zu lang' erst am Ton messen, unter 0,3 s nicht kuerzen, sondern mit Messwert zurueckfragen |
| 2026-12-06 | _test-frisch3 | N-002: ich will den Satz 'If you've ever tried it, you know exactly what I mean' nicht im Video h | [2-03] | Fuellsaetze (nur Zustimmung, keine Information: 'you know what I mean', 'trust me', 'du kennst das') fallen per eingriffe weg, vor Job 3 im Behaltenen Text suchen, bei Abnahme 1 nennen |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: Videostart Abschnittsbeginn (4 Stellen) + 1/2 Bild lag jenseits der Kippkante des fps-Filters | [4-23] | exakt aufs Raster + 1/4 Bild (gemessen: 0-0,5 Bild richtig, ab 0,6 falsch, 30 und 29,97 fps) |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: kaputtes Bild an der Naht zweier Render-Worker, Pruefung sah es nicht | [5-13] | ein Worker je Abschnitt; Einzelbild-Ausreisser ueber alle Bilder pruefen |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: Wortanfang 'Most' abgeschnitten (Schnitt im Redefluss, whisper 0,22 s spaet) | [2-21] | Kante im Redefluss am leisesten Moment vor dem Wort; behalten erweitert den Schnitt |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: Regel generalisierte eine Einzelnotiz zu automatischem Satzloeschen | [2-20] | Fuellsaetze vorschlagen, erst nach Zustimmung raus |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: nicht nachvollziehbare Notiz wurde 'erledigt' | [6-05] | sm.py rueckfrage statt erledigt |
| 2026-12-06 | _test-frisch3 | Zweiter Agent: erledigt pruefte nur, ob die Regel-ID existiert | [6-01] | erledigt verlangt Aenderung der Regeldatei nach der Notiz, Lernlog bekommt den ganzen Regeltext |
| 2026-12-06 | schul-sketch | Schnittbericht: zwei Saetze mit 'Er' am Anfang - beide 'Er' als Fuellaut entfernt (englische Liste) | [2-03] | Fuellaute je Sprache; er/um/eh im Deutschen keine Fueller |
| 2026-12-06 | schul-sketch | Schnittbericht: 'würden-' (Unterbrechung durch den anderen Sprecher) als abgebrochenes Wort entfernt | [2-22] | Abbruch nur kurzes Stueck (<=3) oder Anfang des naechsten Worts |
| 2026-12-06 | schul-sketch | Sketch: Take-Erkennung haette absichtliche Wiederholungen entfernt, harte Pausenkuerzung die Pointen | [2-23] | Sketch: stille 1,0/0,4, Wiederholungen per behalten |
| 2026-12-06 | schul-sketch | Storyboard: 'Note1' ohne Leerzeichen (Flex schluckt Randleerzeichen) | [4-27] | Abstaende als &nbsp; oder margin |
| 2026-12-06 | schul-sketch | Storyboard: Blase schnitt um den Gesichtsmedian des ganzen Videos (wechselnde Einstellungen) | [4-25] | Ausschnitt je Beat am Gesicht dieses Beats |
| 2026-12-06 | schul-sketch | N-001: nutze im video auch motion graphic und so notizen wenn an der tafel erklärt wird und halt  | [3-19] | [3-19] Wird an einer Tafel, einem Whiteboard oder einem Plakat erklaert, entstehen die Notizen AUF dieser Flaeche: Stichworte in Kreide-/Marker-Handschrift (Caveat), Unterstriche, Kreise, Pfeile, Haken, die sich zeichnen, wenn das Wort gesagt wird. Die Flaeche aus Einzelbildern ausmessen und als `lage` eintragen. Karten auf einer Farbflaeche sind dort die schwaechere Wahl - die Tafel ist schon im  |
