# Bausteine

Abgenommene `eigen`-Grafiken, die sich wiederverwenden lassen ([6-04]). Je Baustein
eine Datei `<name>.html` nach dem Vertrag in `regeln/4-grafik.md`, plus eine Zeile hier:
wofuer er taugt und welche Felder angepasst werden.

Bausteine tragen den Platzhalter `BEAT` in Klassen und in `SM.eigen["BEAT"]`. Verwenden:
`sed 's/BEAT/b07/g' <baustein>.html > <job>/hf/grafiken/b07.html`, dann Texte anpassen.

| Baustein | taugt fuer | anpassen |
|---|---|---|
| `preisschild.html` | etwas wirkt billig/ramschig (Haengeschild faellt herein) | Schildtext, Zeile darunter (Farbe erbt vom Hintergrund) |
