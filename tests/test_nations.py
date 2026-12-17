# tests/test_nations.py
import pytest
from cotrainer import nations as N

def test_label_fallback():
    assert N.nation_label({776: ('Italien', 'ITA')}, 776) == ('ITA', 'Italien')
    assert N.nation_label({}, 999) == ('–', '')
    assert N.nation_label({}, None) == ('–', '')

def test_geo_without_table():
    assert N.nation_geo(b'\x00' * 1000) == {}

@pytest.mark.save
def test_geo_ravenna(ravenna_game_db):
    g = N.nation_geo(ravenna_game_db)
    assert g[776] == (2, 11)          # Italien: Europa, Südeuropa (vom Nutzer bestätigt)
    assert g[769] == (2, 25)          # Frankreich
    assert g[771] == (2, 4)           # Deutschland
    assert g[1657] == (5, 21)         # Uruguay
    assert len(g) == 251

@pytest.mark.save
def test_names_lang_db(lang_db_path):
    n = N.nation_names(lang_db_path)
    assert n[776] == ('Italien', 'ITA') and n[769] == ('Frankreich', 'FRA')
    assert n[771] == ('Deutschland', 'GER') and n[1657] == ('Uruguay', 'URU')
    assert len(n) >= 230


def _liste(eintraege, spitznamen):
    """Ländername-Frame wie in lang_db.dat; seit FM27 27.2 steht hinter dem Adjektiv noch ein Spitzname."""
    def text(s):
        b = s.encode('utf-8')
        return len(b).to_bytes(4, 'little') + b
    raw = b'\x03\x01tad.\xae\x0e' + len(eintraege).to_bytes(4, 'little')
    for nr, name, code, adj, spitz in eintraege:
        raw += nr.to_bytes(4, 'little') + text(name) + b'\x00' + text(name) + b'\x00' + text(code) + text(adj) + b'\x00'
        if spitznamen:
            raw += text(spitz) + b'\x00'
    return raw

_LAENDER = [(776, 'Italien', 'ITA', 'Italienisch', 'Azzurri'), (771, 'Deutschland', 'GER', 'Deutsch', ''),
            (9, 'Ohnekürzel', '', 'Österreichisch', 'Das Team')]


@pytest.mark.parametrize('spitznamen', [False, True])
def test_parse_names_with_and_without_nickname(spitznamen):
    assert N._parse_names(_liste(_LAENDER, spitznamen)) == {
        776: ('Italien', 'ITA'), 771: ('Deutschland', 'GER'), 9: ('Ohnekürzel', '')}


def test_parse_names_rejects_truncated_list():
    assert N._parse_names(_liste(_LAENDER, True)[:-3]) is None
