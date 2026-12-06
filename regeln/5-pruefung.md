# Job 5 · Pruefung

Der wichtigste Job. Claude prueft die eigene Arbeit mit 10 Bildern je Sekunde,
erst maschinell, dann wie ein Mensch.

## Die sechs Fehler (maschinell, `sm.py pruefen`)

- [5-01] **Animation laeuft zweimal:** Ein Element (nicht nur die ganze Grafik) geht
  waehrend seiner Lebenszeit mehr als einmal von unter 0,3 auf ueber 0,7 Deckkraft.
  Haeufigste Ursache: [4-01].
- [5-02] **Grafik blitzt nur auf:** sichtbar (> 0,5) kuerzer als 0,5 s, oder nie
  richtig sichtbar.
- [5-03] **Text zu spaet / zu kurz:** laengste lesbare Zeit unter der Lesezeit aus
  [3-06], oder Erscheinen mehr als 0,45 s nach dem Ankerwort.
- [5-04] **Grafik auf dem Gesicht:** Das Grafikrechteck deckt mehr als 8 % des
  Gesichts, mindestens 0,3 s lang. Das Gesicht wird durch die Kamera-Transformation
  gerechnet und gilt auch in Karte und Blase.
- [5-05] **Wort zweimal:** Der fertige Ton wird noch einmal abgeschrieben (whisper
  small). Gesucht werden gleiche Nachbarwoerter, doppelte Wortpaare innerhalb 2 s und
  **doppelte Saetze** (gleiche Fuenf-Wort-Folge innerhalb 40 s, ein Take blieb zweimal).
- [5-06] **Lippen laufen weg:** Ton und Bild des Schnitts liegen an 40 Stellen dort,
  wohin die Schnittliste sie legt (Ton per Kreuzkorrelation gegen das Rohmaterial,
  Toleranz 25 ms, Drift > 20 ms; Bild per Bildvergleich). Der Render liegt Bild fuer
  Bild auf dem Schnitt. Die Spuren sind gleich lang und beginnen gleich. (Eine
  Mund-gegen-Ton-Korrelation wurde gebaut und verworfen: Sie schwankte um ±240 ms und
  haette staendig falsch Alarm geschlagen.)
- [5-11] **Kontrast:** `hyperframes check` misst Text gegen den echten Hintergrund
  (WCAG, 3:1 fuer grosse Schrift). Messungen in Ein- und Ausblendphasen (erste 0,8 s,
  letzte 0,4 s eines Beats) zaehlen nicht, halbtransparenter Text misst dort immer schlecht.
- [5-13] **Einzelbild-Ausreisser:** Jedes Bild des Renders gegen seine Nachbarn. Weicht ein
  Bild von beiden stark ab, waehrend die Nachbarn einander gleichen, ist es ein Glitch
  (z. B. das kaputte Bild an der Naht zweier Render-Worker; seither ein Worker je Abschnitt).
  Die Boegen zeigen auch den Auftritt verankerter Grafiken mitten im Beat.
- [5-12] Die Maschine sieht keine grauen oder eingefrorenen Bilder an Schnittkanten,
  keine unruhigen Uebergaenge und keine Geste. Darum gibt es die Boegen.
- [5-14] Fehler 4 (Gesicht) misst die sichtbaren Teile einer Grafik: Text, SVG-Formen und
  Flaechen mit Hintergrund, beschnitten durch clip-path/overflow der Vorfahren; ungezeichnete
  Striche (dashoffset >= Strichlaenge) zaehlen nicht. Nie das Rechteck der `lage` - ein
  Kreide-SVG ueber die halbe Tafel "deckt" sonst jedes Gesicht. Zwischen zwei weit
  auseinanderliegenden Gesichtsboxen wird nicht interpoliert (zwei Personen, kein
  wanderndes Gesicht; sonst fegt ein Phantom durchs Bild).
- [5-15] Die Gesichtserkennung (Haar, alle 0,5 s) uebersieht Profile, verdeckte und schnell
  bewegte Gesichter. Bei Grafiken neben Personen, die sich bewegen (vor der Tafel, Tanz),
  zusaetzlich je Beat das Bild an Anfang, Mitte und Ende des sichtbaren Laufs ansehen.
  (Schul-Sketch: eine Person lief vor die Kreide-Notiz, der Pruefer sah nichts.)

## Wie ein Mensch

- [5-07] Jeden Kontaktbogen in `pruefung/boegen/` ansehen (markierte `!` zuerst): je
  Beat 10 Bilder/s um Auf- und Abgang. Achten auf: Lesbarkeit gegen das echte Bild,
  Kontrast im Uebergang, Lage zur Geste, Ruhe, die eigene Checkliste unten.
- [5-08] Je Beat eine Zeile in `pruefung/urteil.md`: `- b03: ok` oder
  `- b03: FEHLER Titel liegt halb auf dem Kinn`. Kein `?` darf stehen bleiben.
- [5-09] Ein ✗ im Bericht wird behoben, nicht weggeredet. Ausnahme nur mit Begruendung
  im Urteil (z. B. "schwarz 0:30: kommt so aus dem Rohmaterial, gewollt").
- [5-10] Nach jeder Korrektur: `sm.py rendern` (nur geaenderte Abschnitte) und
  `sm.py pruefen` erneut, bis alles ✓ ist.

## Eigene Checkliste

Die drei Fehler, die beim Ansehen der eigenen Videos immer wieder auffallen. Die drei
unten sind Beispiele aus den ersten Rueckmeldungen: durch die eigenen ersetzen und
ergaenzen, sobald neue auffallen (Job 6). Jede Zeile wird beim
Pruefen auf den Boegen kontrolliert und steht im Pruefbericht.

- [5-E1] Etikett statt Sache: Wird etwas benannt, passiert es auch im Bild? (Kein Schild mit dem Wort.)
- [5-E2] Ruhig statt chaotisch: ein Stil, je Beat ein gezielter Effekt, kein Effektfeuerwerk.
- [5-E3] Sitzt die Grafik dort, wohin der Sprecher zeigt oder schaut, statt irgendwo?
