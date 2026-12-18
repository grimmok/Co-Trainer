"""Wochenpläne als FM27-Plandateien (.fmf) für den Ordner schedules."""
import os
import struct

import pytest
import zstandard

from cotrainer import plans

WEEK = [
    ['Erholung', 'Individuelle Entwicklung', 'Pause'],
    ['Leichtes Konditionstraining', 'Passstil', 'Spielaufbau'],
    ['Angriffsspiel mit Ball', 'Formation ohne Ball', 'Pressinglinie'],
    ['Defensivarbeit mit Ball', 'Formation mit Ball', 'Pressingfalle'],
    ['Geheimtraining', 'Chancen kreieren', 'Ecken'],
    ['Pause', 'Spiel', 'Pause'],
    ['Erholung', 'Teamgeist', 'Pause'],
]
USER_PLAN = os.path.join(os.path.expanduser('~'), 'Documents', 'Sports Interactive', 'Football Manager 26',
                         'schedules', 'Benutzerdefinierte Spielpläne 1.fmf')


def _str(m, p):
    n = struct.unpack_from('<I', m, p)[0]
    return m[p + 4:p + 4 + n].decode('utf-8'), p + 4 + n


def read_fmf(data):
    """Liest eine Plandatei: {Pfad: Rohdaten}. Nur für die Tests."""
    assert data[:9] == b'\x02\x01afe.\x08\x00\x00'
    foot = struct.unpack_from('<Q', data, 9)[0] + 9
    assert data[foot:foot + 9] == b'\x02\x01fmf.\x08\x00\x00'
    man = zstandard.ZstdDecompressor().decompress(data[foot + 9:], max_output_size=1 << 20)
    files = {}

    def directory(p, parent):
        name, p = _str(man, p)
        prefix = '' if parent is None else parent + name + '/'
        n = struct.unpack_from('<I', man, p)[0]; p += 4
        for _ in range(n):
            fname, p = _str(man, p); ext, p = _str(man, p)
            off, size, raw = struct.unpack_from('<QQQ', man, p); p += 40
            rec = data[26 + off:26 + off + size]
            assert struct.unpack_from('<II', rec) == (16, 16)
            frame = plans.aes_ctr(rec[8:24], rec[24:40], rec[40:])
            body = zstandard.ZstdDecompressor().decompress(frame, max_output_size=1 << 20)
            assert len(body) == raw
            files[prefix + fname + ext] = body
        n = struct.unpack_from('<I', man, p)[0]; p += 4
        for _ in range(n):
            p = directory(p, prefix)
        return p
    assert directory(0, None) == len(man)
    return _str(man, 0)[0], files


def days_of(tsc):
    return [[plans.NAMES[c] for c in struct.unpack_from('<HHH', tsc, 15 + 8 * i)] for i in range(7)]


def test_aes_matches_fips_197_example():
    key = bytes(range(16))
    assert plans.aes_block(key, bytes.fromhex('00112233445566778899aabbccddeeff')).hex() == '69c4e0d86a7b0430d8cdb78070b4c55a'


def test_aes_ctr_counts_the_whole_block_up():
    key, iv = bytes(16), b'\x00' * 15 + b'\xff'
    stream = plans.aes_ctr(key, iv, bytes(32))
    assert stream[16:] == plans.aes_block(key, b'\x00' * 14 + b'\x01\x00')


def test_plan_file_round_trip():
    name, files = read_fmf(plans.plan_file('Kaderkompass A', WEEK))
    assert name == 'Kaderkompass A' and set(files) == {'Kaderkompass A.tsc', '_data/details.aom'}
    assert days_of(files['Kaderkompass A.tsc']) == WEEK
    assert b'Kaderkompass A' in files['_data/details.aom']


@pytest.mark.skipif(not os.path.exists(USER_PLAN), reason='Plan des Nutzers fehlt')
def test_parts_match_a_plan_exported_by_the_game():
    data = open(USER_PLAN, 'rb').read()
    name, files = read_fmf(data)
    tsc, aom = files[name + '.tsc'], files['_data/details.aom']
    days = days_of(tsc)
    assert days[5] == ['Pause', 'Spiel', 'Pause']
    desc, _ = _str(tsc, 70)
    creator, _ = _str(aom, aom.index(b'\xff' * 16) + 16)
    assert plans.tsc_bytes(days, desc) == tsc
    assert plans.aom_bytes(name, creator) == aom


def test_plan_file_rejects_unknown_sessions_and_wrong_shapes():
    with pytest.raises(ValueError):
        plans.plan_file('Kaderkompass A', [['Pause', 'Pause', 'Zaubertraining']] + WEEK[1:])
    with pytest.raises(ValueError):
        plans.plan_file('Kaderkompass A', WEEK[:6])
    with pytest.raises(ValueError):
        plans.plan_file('Kaderkompass A', [d[:2] for d in WEEK])


def test_export_writes_only_kaderkompass_plans(tmp_path):
    out = plans.export(str(tmp_path), [{'name': 'Kaderkompass A', 'days': WEEK}, {'name': 'Kaderkompass C', 'days': WEEK}])
    assert sorted(os.listdir(tmp_path)) == ['Kaderkompass A.fmf', 'Kaderkompass C.fmf'] and len(out) == 2
    for bad in ['..\\x', 'Kaderkompass D', 'Benutzerdefinierte Spielpläne 1']:
        with pytest.raises(ValueError):
            plans.export(str(tmp_path), [{'name': bad, 'days': WEEK}])
    assert sorted(os.listdir(tmp_path)) == ['Kaderkompass A.fmf', 'Kaderkompass C.fmf']


def test_export_overwrites_its_own_plan(tmp_path):
    plans.export(str(tmp_path), [{'name': 'Kaderkompass A', 'days': WEEK}])
    other = [d[:] for d in WEEK]; other[3][0] = 'Ballbesitzarbeit'
    plans.export(str(tmp_path), [{'name': 'Kaderkompass A', 'days': other}])
    _, files = read_fmf((tmp_path / 'Kaderkompass A.fmf').read_bytes())
    assert days_of(files['Kaderkompass A.tsc'])[3][0] == 'Ballbesitzarbeit'
    assert os.listdir(tmp_path) == ['Kaderkompass A.fmf']


def test_schedules_dir_next_to_the_saves_folder(tmp_path):
    fm = tmp_path / 'Football Manager 26'; (fm / 'games').mkdir(parents=True)
    assert plans.schedules_dir(str(fm / 'games')) == str(fm / 'schedules')       # legt den Ordner an
    assert (fm / 'schedules').is_dir()
    other = tmp_path / 'irgendwo'; other.mkdir()
    assert plans.schedules_dir(str(other), docs=str(tmp_path / 'leer')) is None   # kein FM-Ordner: nichts anlegen
    assert not (tmp_path / 'schedules').exists()
