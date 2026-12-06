# Job 1 · Skript

Ein gutes Video funktioniert nicht mit schlechtem Skript. Hooks und Formate kommen
aus Videos, die in der Nische nachweislich funktioniert haben, nicht aus dem Bauch.

## Regeln

- [1-01] Quellen sind **Ausreisser**: Videos mit mindestens 1,5× den Median-Aufrufen
  ihres eigenen Kanals (`sm.py ausreisser`). Dann lag es am Video, nicht an der
  Reichweite. Mindestens drei Quellen aus der Nische des Videos.
- [1-02] Jede Quelle wird in `bibliothek/hooks.md` nach dem Schema dort zerlegt: Hook
  woertlich (erste 5–10 s), Hook-Typ, Versprechen, Aufbau, wiederkehrende Elemente,
  Schluss. Erst zerlegen, dann schreiben.
- [1-03] Aufbau, der sich bewaehrt hat (Vorbild "I taught Claude how to edit videos"):
  1. Beweis zuerst: Das Ergebnis ist im ersten Satz zu sehen oder zu hoeren.
  2. Glaubwuerdigkeit in einem Satz ("15 Jahre Cutter fuer …").
  3. Versprechen: "Hier ist der Teil, den du heute kopieren kannst."
  4. Einwand vorwegnehmen ("Ist es perfekt? Nein.").
  5. Offene Schleife, die erst am Ende aufgeht (z. B. "am Ende zeige ich die Kosten").
  6. Schritte. Je Schritt: Problem → Loesung → **"Probier das:"** mit einer konkreten
     Handlung, die der Zuschauer heute machen kann.
  7. Schleife aufloesen, Ergebnis zusammenfassen, Aufruf.
- [1-04] Zum Sprechen geschrieben: hoechstens ~15 Woerter je Satz, eine Aussage je
  Satz, als nummerierte **Satzliste**. Das Bild haengt sich spaeter an Saetze, nie
  umgekehrt. Saetze nie fuer eine Grafik zurechtbiegen.
- [1-05] Keine erfundenen Zahlen, Kunden oder Erfolge. Jede Zahl im Skript ist echt und
  belegbar (z. B. aus `schnittbericht.md` oder echten Messungen).
- [1-06] Namen und Fachwoerter des Skripts gehen beim Anlegen des Jobs als
  `--vokabular` mit, damit whisper sie richtig hoert.
