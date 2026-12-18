import os

import pytest

# Feste Kopien der Testspielstände (18.12.): Weiterspielen im Spiel ändert sie nicht. Stand: Ravenna 7.11.,
# Osijek 19.7.2026 (Spielzeit), Osijek2 6.7.2026 mit 27.2.1. Andere Pfade über die Umgebungsvariablen.
TEST_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Kaderkompass Testspielstände")
GAMES_DIR = os.path.join(os.path.expanduser("~"), "Documents", "Sports Interactive", "Football Manager 26", "games")   # Varianten
DEFAULT_SAVE = os.path.join(TEST_DIR, "Haribaert Kachinski – Ravenna.fm")


@pytest.fixture(scope="session")
def ravenna_save():
    path = os.environ.get("COTRAINER_TEST_SAVE") or DEFAULT_SAVE
    if not os.path.isfile(path):
        pytest.skip(f"Testspielstand fehlt: {path}")
    return path


@pytest.fixture(scope="session")
def ravenna_data(ravenna_save):
    from cotrainer import extract
    return extract.analyse(ravenna_save)


@pytest.fixture(scope="session")
def ravenna_game_db(ravenna_save):
    from cotrainer import extract
    frames, offs = extract.read_frames(ravenna_save)
    names = extract.directory(frames, offs)
    if 'game_db' not in names:
        pytest.skip("game_db fehlt im Testspielstand")
    return frames[names['game_db']]


@pytest.fixture(scope="session")
def lang_db_path():
    from cotrainer import extract
    path = extract.find_lang_db({})
    if not path:
        pytest.skip("lang_db.dat nicht gefunden")
    return path


@pytest.fixture(scope="session")
def osijek_save():
    path = os.environ.get("COTRAINER_TEST_SAVE_OSIJEK") or os.path.join(
        os.path.dirname(DEFAULT_SAVE), "Ivan Kurasic – NK Osijek.fm")
    if not os.path.isfile(path):
        pytest.skip(f"Testspielstand fehlt: {path}")
    return path


@pytest.fixture(scope="session")
def osijek_27_2_save():
    """Osijek am selben Spieltag, mit dem Spiel 27.2.1 gespeichert (neues Format bei Taktik, Scouting, Kontostand)."""
    path = os.environ.get("COTRAINER_TEST_SAVE_OSIJEK2") or os.path.join(
        os.path.dirname(DEFAULT_SAVE), "Ivan Kurasic – NK Osijek2.fm")
    if not os.path.isfile(path):
        pytest.skip(f"Testspielstand fehlt: {path}")
    return path


@pytest.fixture(scope="session")
def osijek_27_2_data(osijek_27_2_save):
    from cotrainer import extract
    return extract.analyse(osijek_27_2_save)
