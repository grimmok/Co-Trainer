"""Programmeinstellungen des Nutzers in %APPDATA%\\Kaderkompass\\settings.json."""
import json
import os
import shutil
from dataclasses import asdict, dataclass

THEMES = {'dark', 'light'}
INFO_LEVELS = {'aus', 'scoutbericht', 'werte'}


@dataclass
class Settings:
    saves_dir: str | None = None            # Spielstand-Ordner
    game_dir: str | None = None             # Spielinstallation (für die Sprachdatenbank)
    theme: str = 'dark'
    info_level: str = 'aus'                 # Informationsstufe der Transfervorschläge (ab Teil 2 benutzt)
    skip_spoiler_warning: bool = False      # „Nicht mehr fragen“ (ab Teil 2 benutzt)


APP_DIR = 'Kaderkompass'
OLD_APP_DIR = 'Co-Trainer'          # Name bis Version 1.0.1


def _appdata():
    return os.environ.get('APPDATA') or os.path.join(os.path.expanduser('~'), 'AppData', 'Roaming')


def settings_path():
    return os.path.join(_appdata(), APP_DIR, 'settings.json')


def take_over_old_folder():
    """Einstellungen und Fensterspeicher (gemerkte Wochenpläne, Rollen) aus dem Ordner des alten Namens kopieren,
    wenn es den neuen Ordner noch nicht gibt. Der alte bleibt für ältere Versionen erhalten. Erst in einen
    Zwischenordner, dann umbenennen: Scheitert das Kopieren (z. B. weil die alte Version läuft), bleibt nichts
    Halbes liegen, und das Programm startet ohne die alten Daten."""
    old, new = os.path.join(_appdata(), OLD_APP_DIR), os.path.join(_appdata(), APP_DIR)
    if os.path.exists(new) or not os.path.isdir(old):
        return False
    tmp = new + '.uebernahme'
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(old, tmp)
        os.rename(tmp, new)
        return True
    except OSError:
        shutil.rmtree(tmp, ignore_errors=True)
        return False


def load(path=None):
    """Fehlende oder beschädigte Datei ergibt Standardwerte; unbekannte Schlüssel und falsche Werte werden verworfen."""
    try:
        with open(path or settings_path(), encoding='utf-8') as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    s = Settings()
    for name in ('saves_dir', 'game_dir'):
        if isinstance(raw.get(name), str) and raw[name]:
            setattr(s, name, raw[name])
    if raw.get('theme') in THEMES:
        s.theme = raw['theme']
    if raw.get('info_level') in INFO_LEVELS:
        s.info_level = raw['info_level']
    if isinstance(raw.get('skip_spoiler_warning'), bool):
        s.skip_spoiler_warning = raw['skip_spoiler_warning']
    return s


def save(s, path=None):
    path = path or settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(asdict(s), f, ensure_ascii=False, indent=2)
