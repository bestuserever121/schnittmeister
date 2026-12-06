# Job 4 · Grafik

`sm.py bauen <job>` macht aus der Beatmap ein HyperFrames-Projekt (`hf/`). Das
Kamerabild liegt in der Komposition und wird je Beat umgebaut. Der Ton kommt am
Ende unveraendert aus `schnitt.mp4`.

## Modi (Kamerabild)

| modus | Kamera | Grafik steht |
|---|---|---|
| `vollbild` | ganzes Bild | unten oder neben dem Gesicht (mit Verlauf darunter) |
| `zoom` | Ausschnitt 1,2× aufs Gesicht | wie vollbild |
| `karte` | abgerundete Karte rechts (16:9) / oben (9:16), Schatten | links daneben / darunter |
| `blase` | runder Ausschnitt ums Gesicht unten rechts (9:16 oben rechts) | Mitte, gross |
| `grafik` | aus (Ton laeuft weiter) | ganze Flaeche |

`hintergrund` (bei karte/blase/grafik): `papier` (hell, Punktraster), `akzent`
(Akzentfarbe mit Rasterpunkten), `dunkel`. Moduswechsel gleiten 0,7 s (`power3.inOut`).

## Grafikarten (Feld `grafik` im Beat)

| art | Felder | Bemerkung |
|---|---|---|
| `titel` | `text`, `unter`, `sync`, `anker`, `lage` | `*Wort*` = kursive Serife in Akzentfarbe. `sync: true` = jedes Wort erscheint, wenn es gesagt wird |
| `zahl` | `wert` (Zahl), `vor`, `nach`, `text` | Zaehler laeuft hoch |
| `liste` | `kopf`, `punkte` (2–6), `anker_punkte` | Punkte erscheinen beim gesprochenen Ankerwort, der vorige wird abgeblendet |
| `schritt` | `nr`, `gesamt`, `titel`, `text`, `label` | Karte "SCHRITT 01 VON 06" |
| `prompt` | `kopf` (Std. "so *probier* das"), `text` | Karte, Text wird getippt |
| `karte` | `text`, `unter` | Textkarte |
| `eigen` | `datei` (Std. `grafiken/<beat>.html`) | frei programmiert, siehe unten |
| `einspieler` | `datei` (Std. `assets/einspieler_<beat>.mp4`) | fertiges Video als Grafik, siehe unten |

## Vertrag fuer `eigen` (Subagenten)

Eine Datei `hf/grafiken/<beat>.html` je Beat, genau so aufgebaut:

```html
<div class="eigen-inhalt" style="width:100%;height:100%;display:flex;align-items:center;justify-content:center">
  <div class="b07-balken"></div>   <!-- Klassen/IDs mit Beat-Praefix -->
</div>
<style>#g-b07 .b07-balken { width:600px; height:40px; background:var(--akzent, #CF3310); }</style>
<script>
SM.eigen["b07"] = function (tl, el, t0, t1, S) {
  // el = Grafik-Wurzel (#g-b07), t0/t1 = lokale Zeit von Auftritt und Abgang,
  // S = Stil {akzent, papier, tinte, dunkel, hell, schrift, serif, mono, W, H}
  const balken = el.querySelector(".b07-balken");
  tl.fromTo(balken, {scaleX: 0, transformOrigin: "0 50%"}, {scaleX: 1, duration: 0.8, ease: "power3.out"}, t0);
};
</script>
```

Der Bauer setzt die Datei in die Grafik-Wurzel (Groesse = Platz des Modus oder `lage`)
und blendet am Ende selbst aus.

**An Gesprochenes haengen:** `SM.zeit("Schulsystem", 160)` gibt die LOKALE Zeit des ersten
"Schulsystem" ab Sekunde 160 (globale Schnittzeit) zurueck, oder `null`. Damit stimmt die
Grafik im Gesamtvideo und in jedem Abschnitt. `S.offset` ist der Beginn der Komposition.
Schriften: Poppins, Instrument Serif (kursiv), JetBrains Mono, Caveat (Handschrift, z. B.
Kreide-Notizen auf einer Tafel - Kreideoptik per SVG-Filter feTurbulence/feDisplacementMap).

**Einspieler:** `{"art": "einspieler", "datei": "assets/vox_b27.mp4"}` legt ein fertig
gerendertes, stummes Video (z. B. eine vox-Collage, genau so lang wie der Beat, Buehnengroesse)
unter die Kamera. Mit Modus `blase` bleibt der Sprecher als Blase sichtbar. Die Grafik sieht man im Storyboard (`sm.py storyboard
<job> --nur <beat>`).

## Regeln

- [4-01] Einblenden als `fromTo` **mit** immediateRender (Standard, also nicht angeben).
  Mit `immediateRender:false` steht das Element bis zum Tween-Start in seinem
  CSS-Zustand, also sichtbar, verschwindet beim Start und kommt neu: "Animation laeuft
  zweimal". Wer es doch braucht, legt das Element in CSS mit `opacity:0` an.
- [4-02] Anfangszustaende der Komposition per `gsap.set` *vor* der Zeitleiste. Ein
  `tl.set` bei 0 wird im pausierten Zustand nicht gezeichnet (lint:
  `gsap_timeline_set_initial_hide`), und Bild 0 waere falsch.
- [4-03] Zustaende nur ueber `opacity` schalten, nie `visibility`/`display` auf Clips
  oder deren Kindern. GSAP schreibt den Wert fest ins Element, und er entkommt dem
  Ausblenden des Clips.
- [4-04] Kein CSS-`transform` auf Elementen, die GSAP bewegt. Bei SVG mit
  `transform="translate()"` eine Huelle bewegen, nie absolute `x`/`y` (springt zum Ursprung).
- [4-05] Jedes `<svg>` mit `width`, `height` und `viewBox`. Ohne Masse ist es 300×150 gross.
- [4-06] Zaehler und Tipptext als Eigenschafts-Tween (`textContent` + `snap`, oder
  Zeichen-Spans mit `stagger`), nie per `onUpdate`. Rueckrufe fallen beim Springen in
  der Zeitleiste aus.
- [4-07] Eine eigene Grafik tweent nur Elemente unter `el` und nur zwischen `t0` und `t1`.
  Klassen, IDs und Styles tragen das Beat-Praefix (`#g-b07 …`).
- [4-08] Subagenten bauen, rendern aber nie. Gerendert wird zentral mit `sm.py rendern`,
  hoechstens 4 gleichzeitig (`SCHNITTMEISTER_MAX_RENDER`).
- [4-09] Erst Standbild einer Grafik, dann Storyboard, dann Entwurf in halber Groesse
  (`sm.py bauen` = Skala 0,5). Volle Groesse (`--final`) erst nach Abnahme 2.
  `rendern` rendert nur Abschnitte neu, deren Komposition sich geaendert hat.
- [4-10] HyperFrames ist auf 0.8.4 festgelegt (lokaler Klon ueber `hyperframes` in der Konfiguration, sonst `npx hyperframes@0.8.4`). Neuere Fassungen haben andere Render-Optionen. `snapshot`
  schickt Bilder an Gemini, sobald `GEMINI_API_KEY` gesetzt ist. Die Skripte entfernen
  den Schluessel. Von Hand immer `env -u GEMINI_API_KEY`.
- [4-11] Der Bild-Cache von HyperFrames liegt im Jobordner (`.hf-cache`), nie in `/tmp`
  (tmpfs, 7,7 GB). Auch sonst lebt nichts in `/tmp`.
- [4-12] Der Ton geht nie durch HyperFrames: Die Videos in der Komposition sind stumm,
  der Ton kommt beim Zusammensetzen aus `schnitt.mp4`. So kann nichts auseinanderlaufen.
- [4-13] Bildfolgen fuer `ffmpeg … tile` alle im selben Pixelformat (z. B. rgb24-PNG).
  Wechselt das Format mitten in der Folge, baut ffmpeg den Filtergraphen neu, und `tile`
  verliert stillschweigend alle Bilder davor.
- [4-14] Schriften: Poppins, Instrument Serif (kursiv), JetBrains Mono liegen in
  `assets/fonts` und sind per `@font-face` eingebunden. Neue Schriften nur als Datei
  plus `@font-face`, sonst nimmt der Renderer still eine Ersatzschrift.
- [4-15] Der Taktgeber der Pruefung liest die Komposition ueber `.g`-Wurzeln und deren
  Textelemente. Eigene Grafiken zeigen Text darum als echten Text (oder `<img>`/`<svg>`),
  nicht als Pseudo-Element (`::before`). Sonst sieht die Pruefung ihn nicht.
- [4-16] Zahlen in Grafiken sind echt, oder es gibt keine. Erlaubt sind Zahlen aus dem
  Gesagten oder aus genau diesem Job (Schnitte, entfernte Takes, Sekunden, Woerter aus
  `schnittbericht.md`). Ein Zaehler, der auf "100 %" laeuft, ohne dass etwas 100 % ist,
  ist Deko und luegt. Lieber Balken und Formen ohne Beschriftung.
- [4-17] Stagger mit Ease (`stagger: {each, ease}`): Die Ease verteilt die Startzeiten.
  Vorher im Storyboard (`--nur`, fuenf Bilder) pruefen, ob die Starts dort dicht liegen,
  wo sie sollen. `power2.in` und `.out` vertauscht man leicht.
- [4-18] Den Kamera-Ausschnitt animiert der Bauer ueber CSS-Variablen (`--ct --cr --cb
  --cl --crad`), die der clip-path per `calc()` liest. Eine clip-path-Zeichenkette
  `inset(… round …)` interpoliert GSAP nicht: Es haelt den Start und springt am Ende
  (die Blase wurde schlagartig rund). Der Browser kuerzt ausserdem `inset()` beim
  Auslesen (drei statt vier Werte, `round 0px` faellt weg). Wer ihn liest, muss die
  CSS-Kurzschreibweise parsen.
- [4-19] Lesbarkeit auf dem Kamerabild: Akzentrot direkt auf Video ist unlesbar (WCAG 1,1:1).
  Auf dem Bild sind Akzentwoerter deshalb weiss mit roter Unterstreichung, Untertitel
  stehen auf einer dunklen Unterlage, und das gesprochene Wort ist eine Plakette.
  Auf Papier ist die Untertitelschrift dunkel. Die Farbe richtet sich nach dem Beat,
  in dem die Mitte der Untertitelgruppe liegt.
- [4-20] Der Kartenschatten (`#rahmen`) steht fest auf dem Kartenrechteck und blendet nur.
  Eine Buehnenflaeche darauf zu skalieren stimmt im Hochformat nicht (die Karte ist dort
  quadratisch, darunter hing ein schwarzes Feld). Der Ring der Blase erscheint erst,
  wenn die Kamera angekommen ist.
- [4-21] Keine Objekt-Spread-Syntax (`{...{}}`) in Tweens: lint liest Objekte statisch
  und meldet sonst falsche Fehler (`gsap_cold_seek_hidden_fromto_missing_reveal`).
  Kamera-Uebergaenge sind `fromTo` mit dem bekannten Vorzustand und
  `immediateRender:false` (die Kamera ist vorher sichtbar, [4-01] gilt fuer Auftritte).
- [4-22] `rendern` baut neu, wenn sich Beatmap, Schnitt, eigene Grafiken, Stil oder der
  Bauer selbst geaendert haben, und verweigert, solange lint Fehler meldet oder eine
  eigene Grafik als Platzhalter steht. Unveraenderte Abschnitte werden nicht neu gerendert.
- [4-23] `data-media-start` = Abschnittsbeginn **exakt aufs Bildraster** plus **1/4 Bild**.
  HyperFrames zieht Bilder mit `-ss start … fps=` heraus, das fps-Filter nimmt das
  naechstgelegene Bild und kippt bei 1/2 Bild. Gemessen bei 30 und 29,97 fps: 0 bis 0,5 Bild
  richtig, ab 0,6 ein Bild zu spaet. Ein auf vier Stellen gerundeter Beginn plus 1/2 Bild
  lag schon jenseits der Kante (gefunden von [5-06] und einem frischen Agenten).
- [4-24] HyperFrames rendert `ceil(Dauer × fps)` Bilder. Die Wurzeldauer jeder Komposition
  ist deshalb `(N − 0,5)/fps` mit voller Genauigkeit (N = Bilder des Abschnitts). Jeder
  Abschnitt muss **exakt** N Bilder haben und das Ganze exakt so viele wie der Schnitt,
  ohne Toleranz. Eine auf drei Stellen gerundete Dauer gab ein Bild zu viel je Abschnitt,
  und ab der ersten Naht lief das Bild dem Ton davon ([5-06] fand es).
- [4-25] Ausschnitt (Karte, Blase, Zoom) und Grafiklage richten sich je Beat nach dem Gesicht
  in DIESEM Beat (Median der Boxen in seiner Zeit), nicht nach dem Median ueber das ganze Video.
  Bei wechselnden Einstellungen und Personen lag der Gesamtmedian sonst daneben.
- [4-26] Clip-Zeiten: Beginn auf drei Stellen, Dauer **ab**gerundet mit 1 ms Luft. Einzeln
  gerundet endete ein Clip 1 ms nach dem Start des naechsten (lint-Fehler). Jedes Ausblenden
  auf 0 bekommt direkt danach ein `tl.set(opacity:0)` als harten Endpunkt.
- [4-27] Leerzeichen am Rand eines Flex-Kinds verschwinden ("Note " + "1" wurde "Note1").
  Feste Abstaende in Grafiken als `&nbsp;` oder per Abstand (margin), nie als Randleerzeichen.
