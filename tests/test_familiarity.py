"""Eingeübte Taktik („Taktische Effektivität“): Mannschaftssatz, Spielerlisten, Mittelwerte."""
import struct

import pytest

from cotrainer import familiarity as F

IP, OOP = [100 << 6 | 51] * 11, [234 << 6 | 51] * 11
OPTIONS = (8, 20, 1, 19, 10, 16)


def team_bytes(team=356, options=OPTIONS, refs=range(101, 112)):
    def codes(c): return b''.join(b'\x05' + struct.pack('<H', x) for x in c)
    refs = list(refs) + [0xffffffff] * 15
    return (struct.pack('<I', team) + b'\x00' + b'\xff' * 4 + b'\x03\x04\x02' + codes(IP) + b'\x03\x04\x02' + codes(OOP)
            + struct.pack('<26I', *refs) + bytes(26) + b'\xa9\x80\x53\x42' + struct.pack('<3I', 200, 192, 100)
            + bytes([19, 20, 10, 0, 14]) + bytes(options) + b'\x0a' + bytes(4))


def section(*teams):
    return b'\x03\x01tad.' + bytes(13) + struct.pack('<I', 356) + bytes(40) + b''.join(teams)


def player_bytes(forms, lists):
    out = bytes(500) + struct.pack('<I', len(forms))
    for code, value in forms:
        out += b'\x05' + struct.pack('<H', code) + b'\x01' + b'\xf0' * 11 + struct.pack('<I', value)
    for items in lists:
        out += struct.pack('<I', len(items)) + b''.join(bytes([o]) + struct.pack('<I', v) for o, v in items)
    return out + bytes(300)


def test_team_state_reads_lineup_codes_and_current_settings():
    t = F.team_state(section(team_bytes(77, (10,) * 6), team_bytes()))
    assert t['options'] == OPTIONS
    assert t['lineup'] == list(range(100, 111))             # Verweis = Index + 1
    assert t['codes'] == list(zip(IP, OOP))
    assert F.team_state(b'') is None and F.team_state(section(team_bytes(77))) is None


def test_team_state_without_lineup_is_unknown():
    assert F.team_state(section(team_bytes(refs=[0xffffffff] * 11))) is None


def test_player_values_take_current_setting_and_best_formation_entry():
    rec = player_bytes([(IP[0], 2000), (IP[0], 5000), (OOP[0], 3000)],
                       [[(19, 6000), (8, 1300)], [(20, 3500)], [(10, 6000)], [(19, 1200)], [(10, 1700)], [(16, 1600)]])
    assert F.player_values(rec, (IP[0], OOP[0]), OPTIONS) == {
        'fmb': 5000, 'pass': 1300, 'chancen': 3500, 'aufbau': 0, 'fob': 3000, 'linie': 1200, 'intens': 1700, 'falle': 1600}


def test_player_values_unreadable_record():
    assert F.player_values(bytes(900), (IP[0], OOP[0]), OPTIONS) is None


def test_segments_match_screenshot_of_osijek():
    # Osijek 17.12.2026: Mittel der Startelf und gefüllte Segmente (von 10) der acht Anzeigen („Taktische Effektivität“)
    for value, segments in ((3808, 5), (3057, 4), (2924, 4), (1729, 4), (1699, 4), (1609, 3), (1547, 3), (1252, 3)):
        assert F.segments(value / 100) == segments
    assert F.segments(100) == 10


def test_team_mean_hides_areas_whose_lists_could_be_swapped():
    one = dict(fmb=3808, **{'pass': 1547}, chancen=2924, aufbau=1699, fob=3057, linie=1252, intens=1729, falle=1609)
    assert F.team_mean([one] * 11) == {'fmb': 38.1, 'pass': 15.5, 'chancen': 29.2, 'aufbau': 17.0, 'fob': 30.6,
                                      'linie': 12.5, 'intens': 17.3, 'falle': 16.1}
    # Passstil, Linie und Falle sind untereinander nicht zu unterscheiden, ebenso Spielaufbau und Intensität
    other = F.team_mean([dict(one, linie=6000)] * 11)
    assert [k for k, v in other.items() if v is None] == ['pass', 'linie', 'falle'] and other['aufbau'] == 17.0
    other = F.team_mean([dict(one, intens=6000)] * 11)
    assert [k for k, v in other.items() if v is None] == ['aufbau', 'intens'] and other['pass'] == 15.5
    assert F.team_mean([one] * 7) is None                   # zu wenige lesbare Startspieler


@pytest.mark.save
def test_osijek_27_familiarity(osijek_27_2_data):
    fam = osijek_27_2_data['tactic']['fam']
    assert list(fam) == list(F.KEYS) and all(v is None or 0 <= v <= 100 for v in fam.values())
    assert fam['fmb'] > fam['pass'] and fam['chancen'] > fam['pass']
