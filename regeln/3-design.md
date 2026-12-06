# Job 3 · Design

Grafiken ohne Plan werden langweilige Folien, weil niemand gesagt hat, wie gut
aussieht. Erst Vorlagen vermessen, dann die Beatmap, dann (Job 4) bauen.
`sm.py beatmap <job> pruefen` prueft die Regeln [3-01] bis [3-11] maschinell.

## Plan-Regeln (maschinell geprueft)

- [3-01] Beats decken den Schnitt lueckenlos von 0 bis Ende ab, auf dem Bildraster.
- [3-02] Jeder Beat traegt **genau eine Idee** (Feld `idee`, ein kurzer Satz). Saetze,
  die dieselbe Idee tragen, werden zu einem Beat zusammengelegt.
- [3-03] Felder gueltig. `blase` und `grafik` nur mit Grafik, sonst ist der Bildschirm leer.
- [3-04] Eine Idee bekommt **eine** Grafik, nicht mehrere hintereinander.
- [3-05] Beats mindestens 1,2 s. Der Bildaufbau (Modus) wechselt nicht oefter als alle 2,5 s.
- [3-06] Lesbar ist eine Grafik erst nach dem Einblenden (bei Moduswechsel +0,35 s,
  dann +0,3 s bis lesbar) und nur bis zum Abgang (−0,32 s). Diese Zeit muss mindestens
  `max(2 s, 0,6 + Zeichen/14)` betragen. Prompts zaehlen nur Kopf + erste 50 Zeichen,
  Listen 1,2 s + 0,7 s je Punkt.
- [3-07] Ein `anker` muss in diesem Beat gesagt werden.
- [3-08] Textmengen: titel ≤ 48 Zeichen, karte ≤ 110, prompt ≤ 240, schritt-Titel ≤ 40,
  Liste 2–6 Punkte.
- [3-09] **Zeigen statt beschriften.** Wird eine Sache benannt, muss sie im Bild
  passieren: "Motion Graphics" heisst Zaehler, die laufen, und Balken, die wachsen,
  keine Karte mit dem Wort "Motion Graphics". Eine Grafik, die nur das Gesagte
  wiederholt, ist noch nicht fertig gedacht.
- [3-10] Grafik auf hoechstens 75 % der Laufzeit. Der Sprecher braucht Luft. (Im Vorbild
  bekam frueher fast jeder Satz eine Grafik, und die Zuschauer fanden es zu viel.)
- [3-11] Abschnitte (Renderteile) schneiden nur an Beatgrenzen und sind ≤ 45 s lang.
  Eine Grafik ueber eine Abschnittsnaht spielt an der Naht doppelt.

## Gestaltungs-Regeln (Urteil)

- [3-12] Vorlagen erst vermessen (`sm.py referenz`): erst die **Mechanik** (wie kommt
  Text rein, wie gehen Szenen ueber, wann wechselt der Bildaufbau), dann die
  **Machart** (Schrift, Farbe gemessen, Textur). Ergebnis in `bibliothek/design/leitfaden.md`.
- [3-13] Ein Stil durchgehend: eine Titelschrift, eine Akzentfarbe, ein Uebergangstyp,
  je Beat ein gezielter Effekt. Lieber ruhig und durchgestaltet als ein Effektfeuerwerk.
- [3-14] Modus nach Inhalt waehlen:
  `vollbild` fuer Naehe, Emotion, Ueberleitungen (ohne Grafik oder mit kurzem Titel unten).
  `karte` fuer Schritt oder Kontext neben dem Sprecher (Schrittkarte links).
  `blase` wenn die Grafik die Flaeche braucht und die Stimme praesent bleiben soll.
  `grafik` fuer den Vollbild-Moment (Zahl, Wendepunkt), sparsam.
  `zoom` fuer die Betonung eines Satzes.
- [3-15] Wo der Sprecher hinzeigt, sitzt die Grafik: Einzelbilder an den Wortzeiten
  ziehen, Zielpunkt der Geste ausmessen, als `"lage": [x, y, b, h]` (Buehnenpixel)
  eintragen. Die Standardlage ist Ausgangspunkt, nicht Urteil.
- [3-16] Wiederkehrende Elemente geben Rhythmus: eine `schritt`-Karte je Schritt,
  ein "so probier das"-`prompt` am Ende jedes Schritts, Titel mit `"sync": true`
  (Wort fuer Wort zum Gesprochenen) fuer Kernsaetze.
- [3-17] Text im Bild mit echten Umlauten und ß (Prüfung, für, Größe), nie ae/oe/ue/ss
  als Ersatz. Die Beatmap-Pruefung warnt bei deutschen Jobs vor verdaechtigen Woertern.
- [3-18] Bewusste Ausnahme von einer Plan-Regel nur mit Begruendung im Beat:
  `"ausnahme": {"3-06": "Name aus zwei Woertern, Szenenwechsel nach 1,7 s"}`. Die Pruefung
  meldet dann eine Warnung mit dem Grund statt eines Fehlers; im Urteil (Job 5) steht derselbe Grund.
- [3-19] Wird an einer Tafel, einem Whiteboard oder einem Plakat erklaert, entstehen die
  Notizen AUF dieser Flaeche: Stichworte in Kreide-/Marker-Handschrift (Caveat), Unterstriche,
  Kreise, Pfeile, Haken, die sich zeichnen, wenn das Wort gesagt wird. Die Flaeche aus
  Einzelbildern ausmessen und als `lage` eintragen. Karten auf einer Farbflaeche sind dort
  die schwaechere Wahl - die Tafel ist schon im Bild. (Notiz N-001, Schul-Sketch)
- [3-20] "Tuff" heisst: jede Szene bekommt EINE echte Bewegung, die zeigt, was gesagt wird -
  ein Balken, der bei "gar nichts geschafft" auf 0 % faellt; ein Weg zum Tisch, der im X
  endet; ein Stoppschild bei "Stopp"; ein Notenstempel bei "Eins". Knackige Eases mit leichtem
  Ueberschwingen, gezeichnete Linien. Nicht mehr Effekte, sondern gezieltere. Fuer einen
  Vergleich darf ein kurzer Collage-Einspieler (vox-explainer, `einspieler`) stehen - sparsam,
  hoechstens einer je Video.
- [3-21] Eine Notiz, die sich Wort fuer Wort aufbaut, muss nach ihrem letzten Wort noch
  stehen: ab dem ersten sichtbaren Teil gerechnet mindestens die Lesezeit des ganzen Texts
  (0,6 s + 14 Zeichen/s). Reicht der Beat nicht, die Beat-Grenze in die naechste
  Sprechpause legen (Nahtstelle zwischen zwei Woertern, bildgenau), nicht die Schrift
  frueher zeigen, als sie gesagt wird. (Schul-Sketch: eine Definition stand nur
  0,3 s komplett.)
- [3-22] In einer Reihe gleichartiger Karten (Namenskarten, Schritte) steht die Beschriftung
  ("IN DIESEM FILM") nur auf der ersten; danach `"label": ""`. Jede wiederholte Beschriftung
  kostet ~1 s Lesezeit, die in kurzen Beats fehlt.
