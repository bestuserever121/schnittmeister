# Hook- und Format-Bibliothek

Waechst mit jedem Video (Job 1). Quellen sind Ausreisser (`sm.py ausreisser`), ihre
Transkripte liegen lokal in `quellen/` (fremde Texte, nicht im Repo). Hier stehen nur die
Zerlegung und kurze Zitate mit Quelle. Neue Eintraege oben anfuegen, Schema beibehalten.

Schema:

```
## <Titel> — <Kanal> (<Faktor>× Kanal-Median)
- Quelle: quellen/<datei>.md
- Hook (woertlich, erste 5–10 s): …
- Hook-Typ: Beweis zuerst | Schmerz/Defizit | Widerspruch | Transformation | Zeitbox | …
- Glaubwuerdigkeit: …
- Versprechen: …
- Aufbau: …
- Wiederkehrend: …
- Schluss: …
- Uebertragbar als: <Satzschablone mit <Platzhaltern>>
```

---

## Give Me 13 Minutes and I'll Make You Disgustingly Good With Claude — Duncan Rogoff (107× Kanal-Median)
- Quelle: quellen/duncan-rogoff-learn-claude-cod_OUbEeJOxjyw.md
- Hook (woertlich): "If you've been using Claude to chat, you're getting a tiny fraction of what it can
  actually do for you. I'll take you from typing questions into a chat box to having Claude do real work
  for you, like a pro."
- Hook-Typ: Schmerz/Defizit ("tiny fraction") + Transformation ("von X zu Y") + Zeitbox im Titel ("13 Minutes").
- Glaubwuerdigkeit: "never written a single line of code by hand", frueher Art Director fuer Apple,
  PlayStation, Nissan, Community mit 8.000 Mitgliedern.
- Versprechen: Die wenigen Dinge, die Leute mit guten Ergebnissen anders machen. "Get those wrong and
  you're re-explaining yourself every time … get them right and a job that used to take an hour or two
  now runs from one command."
- Aufbau: Warum mehr als Chat → Anweisungen (Ablauf vs. Ziel) → Kontextdateien → Plan-Modus → sieben
  Teile eines Ziel-Prompts → Ablaeufe als Skills → Ergebnisse verfeinern. Lernpfad mit sieben Kapiteln.
- Wiederkehrend: Gegenueberstellung "die einen … die anderen …".
- Schluss: Community-Angebot.
- Uebertragbar als: "Wenn du <Werkzeug> fuer <Anfaengerzweck> nutzt, holst du einen Bruchteil raus.
  Ich bringe dich von <Zustand A> zu <Zustand B> – in <N> Minuten."

## I taught Claude how to edit videos and it's INSANE — Duncan Rogoff (~7× Kanal-Median)
- Quelle: https://www.youtube.com/watch?v=REAOFI534lk (das Vorbild dieses Skills)
- Hook (woertlich): "Claude Code edited this entire video, and people are racking up tons of engagement
  across social media with systems like these. The captions, the motion graphics, the cards flying out
  from behind me – I didn't touch an editing timeline once."
- Hook-Typ: Beweis zuerst (das Video selbst ist der Beweis) + sozialer Beweis + Aufzaehlung von drei
  sichtbaren Details.
- Glaubwuerdigkeit: "I was a video editor for 15 years for brands like Apple, PlayStation, and Nissan,
  so I know what a cheap AI edit looks like, and this isn't one."
- Versprechen: "Here's the part that you can copy today": sechs Jobs, je Job was man Claude sagt, was man
  prueft, was man im eigenen Projekt macht.
- Aufbau: offene Schleife ("at the end, I'll show you exactly what this edit costs") → Einwand
  vorwegnehmen ("Is it perfect? No … this is the worst it will ever be") → Warum sechs Schritte
  (5 Monate, One-Shot scheitert) → Schritt 1–6 → Kosten (600 Mio. Tokens, ~160 $, 6 h) → Vergleich mit
  klassischem Schnitt (3 Tage bis 1 Woche) → Angebot.
- Wiederkehrend: Jeder Schritt endet mit **"So, try this:"** und einer konkreten Uebung fuer heute.
  Kapitel tragen die Schrittnummer.
- Schluss: Starter-Version des Skills in der Community, 9 $/Monat.
- Uebertragbar als: "<Werkzeug> hat <dieses ganze Ergebnis> gemacht – <Detail 1>, <Detail 2>,
  <Detail 3>. Ich habe <ueblichen Arbeitsschritt> kein einziges Mal angefasst. Ich war <N Jahre>
  <Rolle>, ich weiss, wie <die billige Version> aussieht – und das hier ist keine."
