import os
from cotrainer import settings as st


def test_roundtrip(tmp_path):
    p = str(tmp_path / "a" / "settings.json")
    st.save(st.Settings(saves_dir=r"C:\x", theme="light"), p)
    s = st.load(p)
    assert s.saves_dir == r"C:\x" and s.theme == "light" and s.info_level == "aus"


def test_missing_file_gives_defaults(tmp_path):
    assert st.load(str(tmp_path / "nix.json")) == st.Settings()


def test_corrupt_file_gives_defaults(tmp_path):      # Review Focus 5
    p = tmp_path / "settings.json"; p.write_text("{kaputt", encoding="utf-8")
    assert st.load(str(p)) == st.Settings()


def test_invalid_values_fall_back(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"theme": "lila", "info_level": "alles", "fremd": 1}', encoding="utf-8")
    s = st.load(str(p))
    assert s.theme == "dark" and s.info_level == "aus"


def test_wrong_types_fall_back(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"saves_dir": 5, "game_dir": ["x"], "skip_spoiler_warning": "ja"}', encoding="utf-8")
    assert st.load(str(p)) == st.Settings()


def test_file_that_is_not_an_object_gives_defaults(tmp_path):
    p = tmp_path / "settings.json"; p.write_text("[1, 2]", encoding="utf-8")
    assert st.load(str(p)) == st.Settings()


def test_path_is_under_appdata(monkeypatch):
    monkeypatch.setenv("APPDATA", r"C:\Users\x\AppData\Roaming")
    assert st.settings_path() == r"C:\Users\x\AppData\Roaming\Kaderkompass\settings.json"


def _old(tmp_path):
    old = tmp_path / "Co-Trainer"
    (old / "webview" / "EBWebView").mkdir(parents=True)
    (old / "settings.json").write_text('{"theme": "light"}', encoding="utf-8")
    (old / "webview" / "EBWebView" / "Local Storage").write_text("Wochenpläne", encoding="utf-8")
    return old


def test_takes_over_the_folder_of_the_old_name(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    old = _old(tmp_path)
    assert st.take_over_old_folder() is True
    new = tmp_path / "Kaderkompass"
    assert st.load().theme == "light"
    assert (new / "webview" / "EBWebView" / "Local Storage").read_text(encoding="utf-8") == "Wochenpläne"
    assert (old / "settings.json").exists()            # alter Ordner bleibt für ältere Versionen erhalten
    assert st.take_over_old_folder() is False          # nur einmal


def test_takes_over_nothing_when_new_folder_exists_or_old_is_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert st.take_over_old_folder() is False and not (tmp_path / "Kaderkompass").exists()
    _old(tmp_path); (tmp_path / "Kaderkompass").mkdir()
    assert st.take_over_old_folder() is False and not (tmp_path / "Kaderkompass" / "settings.json").exists()


def test_failed_copy_leaves_no_half_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    _old(tmp_path)
    def broken(src, dst, **kw):
        os.makedirs(os.path.join(dst, "webview")); raise OSError("gesperrt")   # halb kopiert
    monkeypatch.setattr(st.shutil, "copytree", broken)
    assert st.take_over_old_folder() is False
    assert [p.name for p in tmp_path.iterdir()] == ["Co-Trainer"]
