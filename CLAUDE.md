# Kaderkompass (früher „Co-Trainer“ und „FM-Scout“)

Windows-Programm, das einen Football-Manager-27-Spielstand (`.fm`) liest und Kader, Transfers, Taktik und Training analysiert. Projektstand, Format-Details und offene Punkte stehen in [HANDOFF.md](HANDOFF.md). Lies diese Datei zuerst. Das freigegebene Design steht in [docs/superpowers/specs/2026-11-09-fm-scout-app-design.md](docs/superpowers/specs/2026-11-09-fm-scout-app-design.md).

## Feste Regeln

- **CA, PA und versteckte Attribute** (Cons, Dirt, ImpM, InjPr, Vers) erscheinen nie in der Oberfläche und verlassen nie den Python-Teil Richtung Oberfläche. Das gilt auch für Persönlichkeitswerte und die Zahlen der Trainerbewertungen und Neigungen. Sie dürfen nur intern gerechnet werden. `cotrainer/guard.py` (`assert_public`) prüft jedes Ergebnis; schlägt die Prüfung an, wird der Leser korrigiert, nicht die Regel gelockert.
- **Potenzial** wird nur als Text angezeigt, z. B. „Kann sich zu einem guten Zweitliga-Spieler entwickeln“, niemals als Zahl.
- **Spielstände nur lesen**, nie schreiben oder verändern.
- **Einzige Datei fürs Spiel:** `cotrainer/plans.py` schreibt auf Knopfdruck die Wochenpläne „Kaderkompass A/B/C.fmf“ in den Ordner `schedules` neben dem Spielstand-Ordner und ersetzt dort nur diese eigenen Dateien. Andere Dateien im Ordner `schedules` und Spielstände werden nie geschrieben.
- **Geld** steht im Spielstand in GBP. Angezeigt wird in EUR: Faktor **1,1641**.
- **Attributblock zuordnen nur über `Block-ID (u32 bei −43) = Personen-ID − 1`.** Der Block liegt *vor* dem Personenkopf. Niemals „nächster Personenkopf“ verwenden.
- **Neue Rollen-Fingerabdrücke** (`ROLE_FP` in `cotrainer/extract.py`) nur eintragen, wenn der Nutzer die Rolle bestätigt hat (Liste oder Screenshot). Nicht raten.
- **Neu dekodierte Werte** (Finanzen, Verträge, Rollen) mit Screenshots des Nutzers abgleichen, bevor sie als korrekt gelten.
- **Programmname „Kaderkompass“** (seit 1.0.2). „Co-Trainer“ steht in der Oberfläche nur noch für den Assistenztrainer im Spiel. Das Python-Paket heißt weiter `cotrainer`, ebenso die Speicherschlüssel der Oberfläche (`cotrainer:…`), damit gemerkte Daten erhalten bleiben.
- **Oberfläche und Texte auf Deutsch**, mit den deutschen FM27-Begriffen (Rollennamen siehe `lang_db`, IDs 1800–1884).
- **Keine Online-Funktionen**, keine erzeugte HTML-Datei auf der Festplatte, keine Batch-Datei.
- **Programmeinstellungen** (Spielstand-Ordner, Spielordner, hell/dunkel) liegen in `%APPDATA%\Kaderkompass\settings.json` (beim ersten Start aus `%APPDATA%\Co-Trainer` übernommen, `settings.take_over_old_folder`). `config.json` ist nur noch Entwicklerhilfe für Kontrollläufe in der Konsole und wird nicht mitgeliefert. Werte aus dem Spielstand haben Vorrang vor `config.json`.

## Arbeitsweise

- **Umgebung:** Python 3.12 in `.venv` (installiert ist sonst 3.10): `python -m uv venv --python 3.12 .venv`, dann `python -m uv pip install --python .venv -e ".[dev]"`.
- **fmsave:** Die Bibliothek `fmsave` (fest `0.18.7`, braucht `backports.zstd`) liefert Spieler, Vereine und Ligen (`cotrainer/fms.py`); der eigene Leser bleibt Rückfall (`meta.source`: `fmsave` oder `eigener Leser`). Personen-IDs der beiden Leser nie über die Zahl miteinander verbinden. Ein Einlesen dauert rund eine Minute (Osijek, 268 MB Datenbank; davon rund 35–45 s fmsave).
- **Programm starten:** `.venv\Scripts\python -m cotrainer`.
- **Tests:** `.venv\Scripts\python -m pytest tests -q`. Die 29 Tests mit echten Spielständen (Marke `save`) dauern zusammen rund vier Minuten; ohne sie: `-m "not save"` (wenige Sekunden). Schneller geht es in Teilen nebeneinander über `-k` (rund zwei Minuten). `tests/js/` (Taktiklogik) braucht Node.js und wird ohne Node übersprungen. Die Tests nehmen feste Kopien aus `%USERPROFILE%\Documents\Kaderkompass Testspielstände` (seit 18.12., damit Weiterspielen sie nicht ändert); Varianten wie „Ravenna europa“ und „Trainertest“ liegen weiter im Spielstand-Ordner. Der Testspielstand ist `Haribaert Kachinski – Ravenna.fm` (anderer Pfad über `COTRAINER_TEST_SAVE`); zweiter Testspielstand ist `Ivan Kurasic – NK Osijek.fm` (Pfad über `COTRAINER_TEST_SAVE_OSIJEK`); `Ivan Kurasic – NK Osijek2.fm` ist derselbe Spieltag, gespeichert mit 27.2.1 (Pfad über `COTRAINER_TEST_SAVE_OSIJEK2`).
- **`.exe` bauen:** `.\build.ps1` → `dist\Kaderkompass.exe`.
- **Kontrolllauf in der Konsole:** `.venv\Scripts\python -m cotrainer.extract [Pfad.fm | Nummer]`, `--list` zeigt die Spielstände mit Nummer, `--dump Datei.json` schreibt das Ergebnis. Zum Prüfen einzelner Spieler die Umgebungsvariable `FMS_DEBUG=Name1,Name2` setzen. Dann werden Rohwerte inkl. CA/PA in die Konsole geschrieben; diese Werte nur zur Kontrolle verwenden, nie in die Oberfläche übernehmen. `FMS_ROLES=1` gibt die Rollen-Fingerabdrücke aus.
- **Oberfläche:** `cotrainer/ui/index.html` (Vanilla JS). Änderungen an der Oberfläche immer dort vornehmen. Die Taktiklogik (Bereiche, Verursacher) liegt in `cotrainer/ui/taktik.js`, die Suche der Transfervorschläge in `cotrainer/ui/suche.js` (beide mit Tests in `tests/js/`; neue Skripte auch in `build.ps1` eintragen). Python und Oberfläche reden über `cotrainer/api.py` (Methoden der Klasse `Api`) und das JS-Objekt `CT`.
- **Oberfläche im Browser prüfen:** einmal `.venv\Scripts\python -m cotrainer.extract --dump cotrainer/ui/dev-data.json` (Datei ist in `.gitignore`), dann die Vorschau „fmscout“ (`.claude/launch.json`, Port 8765) starten und `http://127.0.0.1:8765/cotrainer/ui/index.html?dev=1&v=<irgendwas>` laden. Ohne `v=` kommt eine gecachte Seite. Im Entwicklermodus stellt die Seite Python nach (`cotrainer/ui/dev.js`, wird nicht mitgeliefert). Danach die Konsole auf Fehler prüfen.
- Erkundungsskripte und entpackte Spielstand-Teile gehören in das Scratchpad, nicht in diesen Ordner.
- Nutzerpfade:
  - Spielstände: `%USERPROFILE%\Documents\Sports Interactive\Football Manager 26\games\`
  - Spiel: `G:\SteamLibrary\steamapps\common\Football Manager 27`
