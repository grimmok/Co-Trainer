# Kaderkompass

Früher „Co-Trainer“. Wer schon eine ältere Version benutzt hat: Kaderkompass übernimmt beim ersten Start die Einstellungen und gemerkten Wochenpläne automatisch.

Kaderkompass liest deinen Spielstand von **Football Manager 27** und hilft dir, Kader, Transfers, Taktik und Training zu verbessern. Es ist ein Windows-Programm: herunterladen, doppelklicken, fertig.

Kaderkompass ist ein Fanprojekt und steht in keiner Verbindung zu Sports Interactive oder SEGA. Football Manager ist eine Marke von Sports Interactive.

## Was Kaderkompass macht

- **Kaderanalyse:** deine beste Startelf für die eigene Taktik, Stärken und Lücken je Position, Finanzen auf einen Blick.
- **Transfervorschläge:** Spieler, die deine schwächsten Positionen verbessern, mit geschätzter Wechselchance und Marktwert. Berücksichtigt werden alle Spieler deines Scoutinggebiets. Mit der Suche findest du Spieler nach Name, Verein, Liga oder Nation.
- **Taktik:** zeigt die Schwachstellen deiner Taktik in den acht Trainingsbereichen, wer sie verursacht und was hilft (andere Rolle, Training, Transfer), dazu deine Trainerbewertungen und welche Spielstile zu deinem Kader passen.
- **Training:** ein Plan für die nächsten vier Wochen mit den echten FM27-Einheiten, abgestimmt auf Spielstil, Baustellen und das, was deine Startelf noch wenig eingeübt hat. Zwei Wochenpläne im Wechsel, dazu ein dritter für Wochen mit Spiel am Mittwoch. Ein Knopf legt die Pläne als „Kaderkompass A/B/C“ im Spiel ab; dort wählst du sie unter „Eigene Pläne“. Dazu die Trainingsbewertungen deiner Spieler.
- **Kaderliste:** alle Spieler deiner ersten Mannschaft mit Positionen, Vertrag und Gehalt.

Die Transfervorschläge haben drei Informationsstufen: **Aus**, **Scoutbericht** und **Werte**. Voreingestellt ist „Aus“. Dann zeigt Kaderkompass über fremde Spieler nur, was du im Spiel auch ohne Scouting siehst, denn genaue Werte ungescouteter Spieler machen das Spiel leichter. Höhere Stufen schaltest du bewusst ein, mit Hinweis vorher.

Aktuelle und potenzielle Fähigkeit als Zahl sowie versteckte Attribute zeigt Kaderkompass nie, auch nicht in der Stufe „Werte“. Potenzial erscheint höchstens als Text, zum Beispiel „Kann sich zu einem guten Zweitliga-Spieler entwickeln“.

## Starten

1. `Kaderkompass.exe` aus dem neuesten [Release](../../releases/latest) herunterladen.
2. Doppelklick. Beim ersten Start zeigt Windows „Der Computer wurde durch Windows geschützt“, weil das Programm nicht signiert ist. Dann auf **Weitere Informationen** und **Trotzdem ausführen** klicken.
3. Kaderkompass führt dich in drei Schritten zum Ergebnis:
   - **Spielstand-Ordner** wählen (vorgeschlagen wird `Dokumente\Sports Interactive\Football Manager …\games`),
   - den neuesten **Spielstand** bestätigen oder einen anderen wählen,
   - den **Bereich** wählen, mit dem das Ergebnis öffnet. Die anderen erreichst du danach über die Reiter oben.

Das Einlesen dauert je nach Spielstand rund eine Minute.

**Voraussetzungen:**

- Windows 10 oder 11 mit der Microsoft-Edge-WebView2-Laufzeit. Sie ist normalerweise schon installiert; falls nicht, meldet Kaderkompass das, und du bekommst sie über Windows Update oder von microsoft.com.
- Football Manager 27. Aus der Spielinstallation kommen die Namen von Ligen und Rollen. Findet Kaderkompass das Spiel nicht, kannst du den Spielordner selbst wählen; eingelesen wird auch ohne.

## Sicherheit und Daten

- Kaderkompass **liest Spielstände nur** und schreibt nie hinein.
- Nur auf Knopfdruck schreibt es die eigenen Trainingspläne „Kaderkompass A/B/C.fmf“ in den Ordner `schedules` des Spiels. Andere Dateien dort fasst es nicht an.
- Kaderkompass nutzt **keine Internetverbindung**: kein Upload, keine Telemetrie, keine Updates im Hintergrund.
- Einstellungen (Spielstand-Ordner, Spielordner, hell/dunkel, Informationsstufe) liegen in `%APPDATA%\Kaderkompass\settings.json`.
- Zum Entfernen `Kaderkompass.exe` und den Ordner `%APPDATA%\Kaderkompass` löschen (von älteren Versionen auch `Co-Trainer.exe` und `%APPDATA%\Co-Trainer`).
- Speichert das Spiel, während Kaderkompass einliest, kann das Einlesen scheitern. Dann den Spielstand einfach noch einmal einlesen.

## Grenzen

- Nur Windows, nur Deutsch, nur Football Manager 27.
- Noch nicht alle Rollen sind bekannt. Unbekannte Rollen erscheinen mit „?“ und einer Standardrolle; du kannst die Rolle in der Kaderanalyse selbst wählen.
- Kaderkompass braucht einen Verein: Bei Managern ohne Verein und bei reinen Nationaltrainer-Karrieren gibt es keinen Kader, und Kaderkompass sagt das. Bei mehreren menschlichen Managern zeigt es den Verein des ersten.
- Wechselchance und Marktwert sind eigene Schätzungen, keine Werte aus dem Spiel.

## Aus dem Quellcode

Voraussetzung ist Python 3.12.

```powershell
python -m uv venv --python 3.12 .venv
python -m uv pip install --python .venv -e ".[dev]"
.venv\Scripts\python -m cotrainer                         # Programm starten
.venv\Scripts\python -m pytest tests -q -m "not save"     # Tests ohne echte Spielstände
.\build.ps1                                               # baut dist\Kaderkompass.exe
```

Die Tests mit echten Spielständen (Marke `save`) sind auf die Testspielstände des Autors zugeschnitten und werden ohne sie übersprungen; für eigene Prüfungen gibt es den Konsolenlauf `.venv\Scripts\python -m cotrainer.extract`. Die Taktiklogik in `tests/js/` braucht Node.js.

## Lizenz

Kaderkompass steht unter der [MIT-Lizenz](LICENSE). Die Spielstände werden mit [fmsave](https://github.com/rhiever/fmsave) gelesen (MIT). Die Lizenzen aller Pakete, die in `Kaderkompass.exe` stecken, stehen in [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt) und im Programm unter „Über Kaderkompass“.
