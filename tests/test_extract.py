import datetime
import os

import struct

import pytest
from cotrainer import extract


@pytest.mark.save
def test_analyse_ravenna(ravenna_data):
    m = ravenna_data["meta"]
    assert m["manager"] == "Haribaert Kachinski"
    assert m["club"] == "Ravenna Football Club 1913"
    assert m["scout_area"] == 4 and m["scout_area_name"] == "Eigenes Land"
    assert m["finances"]["transfer_budget"] == 604815
    assert m["finances"]["wage_budget_week"] == 98362
    assert ravenna_data["tactic"]["source"] == "Spielstand"
    assert ravenna_data["tactic"]["style_name"] == "Gegenpressing"
    assert len(ravenna_data["squad"]) > 20 and len(ravenna_data["pool"]) > 1000
    assert ravenna_data["coach"]["coaching"]["Torhüter"] == "Sehr schlecht"


@pytest.mark.save
def test_progress_steps_in_order(ravenna_save):
    seen = []
    extract.analyse(ravenna_save, progress=seen.append)
    assert tuple(seen) == extract.PROGRESS_STEPS


def test_no_config_and_no_own_tactic_still_has_slots():
    # Review Focus 3: read_tactics liefert nichts, cfg ist leer
    t = extract.default_tactic()
    assert len(t["slots"]) == 11 and t["source"] == "Standard"


def test_unreadable_file_raises_clear_error(tmp_path):
    f = tmp_path / "kaputt.fm"; f.write_bytes(b"kein spielstand" * 100)
    with pytest.raises(extract.SaveReadError, match="kein lesbarer FM27-Spielstand"):
        extract.analyse(str(f))


def test_save_is_opened_read_only(monkeypatch, tmp_path):
    f = tmp_path / "x.fm"; f.write_bytes(b"x")
    modes = []
    real_open = open
    monkeypatch.setattr("builtins.open", lambda p, mode="r", *a, **k: (modes.append((str(p), mode)), real_open(p, mode, *a, **k))[1])
    with pytest.raises(extract.SaveReadError):
        extract.analyse(str(f))
    assert all("w" not in m and "a" not in m and "+" not in m for p, m in modes if p.endswith(".fm"))


def test_result_without_own_squad_is_a_clear_error():
    # z. B. Nationaltrainer: der Leser findet keinen eigenen Kader
    with pytest.raises(extract.SaveReadError, match="kein Kader des eigenen Vereins"):
        extract.require_squad([], "Südkorea.fm")
    assert extract.require_squad([{"id": 1}], "x.fm") is None


@pytest.mark.save
def test_two_manager_save_shows_first_manager():
    import os
    from conftest import GAMES_DIR
    path = os.path.join(GAMES_DIR, "Trainertest .fm")
    if not os.path.isfile(path):
        pytest.skip("Trainertest .fm fehlt")
    data = extract.analyse(path)
    m = data["meta"]
    assert m["manager"] == "Trainer Test" and m["club"] == "Albion FC" and m["source"] == "fmsave"
    assert len(data["squad"]) >= 20 and data["coach"]["source"] == "Spielstand"


def test_coach_with_empty_manager_name_is_not_searched():
    assert extract.read_coach(b"\x00" * 5000, "") is None


def _readable(monkeypatch, result):
    monkeypatch.setattr(extract, "read_frames", lambda p: ([b""], [0]))
    monkeypatch.setattr(extract, "directory", lambda f, o: {s: 0 for s in extract.REQUIRED_SECTIONS})
    monkeypatch.setattr(extract, "_analyse", result)


def test_error_in_analysis_is_not_reported_as_unreadable_save(monkeypatch):
    def broken(*a): raise KeyError("rolle")
    _readable(monkeypatch, broken)
    with pytest.raises(KeyError):
        extract.analyse("x.fm")


def test_every_result_passes_the_guard(monkeypatch):
    from cotrainer.guard import HiddenValueError
    _readable(monkeypatch, lambda *a: {"squad": [{"ca": 150}]})
    with pytest.raises(HiddenValueError):
        extract.analyse("x.fm")


def _pair(name, short):
    n, s = name.encode(), short.encode()
    return bytes([len(n)]) + b'\x00\x00\x00' + n + bytes([len(s)]) + b'\x00\x00\x00' + s + b'\x00'


def test_find_club_record_prefers_exact_pair_with_finances(monkeypatch):
    d = b'\x00' * 50 + _pair('NK Osijek', 'Osijek') + b'\x00' * 200 + _pair('NK Osijek', 'NK Osijek') + b'\x00' * 50
    d += b'\x00' * (len(d) * 10)              # Namen liegen im ersten Zehntel
    db = extract.DB(d)
    monkeypatch.setattr(extract, 'club_finances', lambda db, c: {'transfer_budget': 1} if c['end'] > 200 else {})
    r = extract.find_club_record(db, 'NK Osijek', 'NK Osijek')
    assert r['short'] == 'NK Osijek' and r['end'] > 200
    assert extract.find_club_record(db, 'Gibt es nicht', 'X') is None
    assert extract.find_club_record(db, 'nk osijek', 'NK Osijek') is None


def _budget_block(wage_budget=None, payroll=45680, pad=37):
    import struct
    b = b'\x01' + struct.pack('<iii', 1000000, 900000, 800000) + b'\x00' + struct.pack('<iii', 1, 2, payroll)
    if wage_budget is not None:
        b += b'\x00' * pad + struct.pack('<i', wage_budget)    # Blockstart + 63
    return b'\x00' * 10 + b


def test_club_finances_wage_budget_is_read_at_block_start_plus_63():
    d = _budget_block(wage_budget=43339) + b'\x00' * 20
    f = extract.club_finances(extract.DB(d), {'end': 0})
    assert f['wage_budget_week'] == round(43339 * extract.GBP_TO_EUR)
    assert f['wage_payroll_week'] == round(45680 * extract.GBP_TO_EUR)
    assert f['transfer_budget'] == round(900000 * extract.GBP_TO_EUR)


def test_club_finances_wage_budget_falls_back_to_payroll(capsys):
    for tail in (None, 0, 10 ** 8):                      # Daten zu kurz, Wert <= 0, Wert >= 1e8
        d = _budget_block(wage_budget=tail) + (b'' if tail is None else b'\x00' * 20)
        f = extract.club_finances(extract.DB(d), {'end': 0})
        assert 'Rückfall' in capsys.readouterr().out
        assert f['wage_budget_week'] == f['wage_payroll_week'] == round(45680 * extract.GBP_TO_EUR)


def test_map_ratings_by_name_and_birthdate():
    d1, d2 = datetime.date(2000, 1, 1), datetime.date(1999, 2, 2)
    old = {101: {'name': 'Nicolas Viola', 'dob': d1}, 102: {'name': 'Ohne Treffer', 'dob': d2}}
    new = {7: {'name': 'nicolas viola ', 'dob': d1}, 8: {'name': 'Anders Geschrieben', 'dob': d2}}
    assert extract.map_ratings({101: (6.8, 7.1), 102: (6.0, 6.2)}, old, new) == {7: (6.8, 7.1)}


def test_map_ratings_uses_first_and_last_name_for_common_names():
    d = datetime.date(1995, 3, 3)
    old = {101: {'name': 'Otávio Edmilson da Silva Monteiro', 'dob': d}}
    new = {7: {'name': 'Otávio', 'first': 'Otávio Edmilson', 'last': 'da Silva  Monteiro', 'dob': d}}
    assert extract.map_ratings({101: (6.8, 7.1)}, old, new) == {7: (6.8, 7.1)}


def test_squad_and_pool_scope_depend_on_source():
    me = 5
    first = dict(club=me, team_slot=0, loan_parent=None)
    reserve = dict(club=me, team_slot=1, loan_parent=None)
    loaned_out = dict(club=9, team_slot=0, loan_parent=me)
    other = dict(club=9, team_slot=0, loan_parent=None)
    assert [extract.in_squad(p, me, True) for p in (first, reserve, other)] == [True, False, False]
    assert extract.in_squad(reserve, me, False) is True          # eigener Leser: kein team_slot
    assert [extract.in_pool_scope(p, me, True) for p in (first, loaned_out, other)] == [False, False, True]
    assert extract.in_pool_scope(loaned_out, me, False) is True


def test_tactic_head_variants():
    # Kopf einer eigenen Taktik: 22 44 00 1b 00 <?> 00 <Art> <Länge u32> Name; das Byte <?> ist bei
    # „Ravenna vert tiki taka.fm“ 01 statt 00 (15.11.), dort wurde sonst keine Taktik gefunden
    ravenna = bytes.fromhex('2244001b 000000 00 2b000000')
    tiki = bytes.fromhex('2244001b 000100 02 06000000')
    for raw, kind, ln in ((ravenna, b'\x00', 0x2b), (tiki, b'\x02', 6)):
        m = X.TACTIC_HEAD.match(raw)
        assert m and m.group(1) == kind and m.group(2)[0] == ln
    assert not X.TACTIC_HEAD.match(bytes.fromhex('2244001b 000000 05 06000000'))   # Art nur 00 oder 02


def test_cup_words_skip_testimonials_but_not_leagues():
    # „Testimonial“ (Abschiedsspiele) wurde bei Sligo Rovers und Portsmouth als Liga angezeigt (15.11.)
    for name in ('Testimonial', 'Coppa Italia', 'Friendly', 'Champions League'):
        assert X.CUP_WORDS.search(name), name
    for name in ('Serie C/B', 'Premier League', 'First Division', 'Sky Bet League One', '3. Liga'):
        assert not X.CUP_WORDS.search(name), name


def test_read_scout_area_variants():
    def area(b):
        return extract.read_scout_area({0: bytes(20) + b + bytes(20)}, {'humans': 0})
    date = bytes.fromhex('b41aea07 01006c07')
    assert area(bytes.fromhex('3300 04 01000000 2000 0100') + date) == 4      # Ravenna
    assert area(bytes.fromhex('3300 07 07000000 2000 0500') + date) == 7      # Osijek (15.11.): 05 statt 01
    assert area(bytes.fromhex('3300 01 00000000 0000 0000') + date) is None   # kein „20 00“
    assert area(bytes.fromhex('3300 03 01000000 2000 0100 b41a 0000')) is None  # kein Jahr 2000–2047
    assert extract.read_scout_area({}, {}) is None


@pytest.mark.save
def test_osijek_reads_first_team_from_fmsave(osijek_save):
    data = extract.analyse(osijek_save)
    m = data["meta"]
    assert m["source"] == "fmsave" and m["club"] == "NK Osijek" and m["manager"] == "Ivan Kurasic"
    assert m["league"] == "First League" and len(m["rivals"]) == 9
    assert 20 <= len(data["squad"]) <= 30 and len(data["pool"]) > 1000
    f = m["finances"]
    # Stand 19.7.2026 (Testspielstand seit 18.12.): gelesen 500.129 und 44.782, noch ohne Screenshot. Am 6.7. waren
    # Transferbudget 499.998 und Gehaltskosten 45.680 per Screenshot bestätigt (14.11. und 17.12.); Ausgangsbudget gleich.
    assert f["wage_budget_week"] == 50451 and f["transfer_budget"] == 500129 and f["start_budget"] == 499998
    # Der Kontostand ändert sich, wenn der Nutzer weiterspielt (Screenshots: 14.11. 6.713.387, 15.11. 6,82 Mio. =
    # gelesen 6.824.841)
    assert isinstance(f["balance"], int) and f["balance"] > 0
    assert m["scout_area"] == 7 and m["scout_filter"] == 7          # Weltweit (Bytes 15.11., Screenshot passt)
    assert f["wage_payroll_week"] == 44782              # Gehaltskosten gesamt (6.7. laut Screenshot 45.680)


@pytest.mark.save
def test_ravenna_reads_first_team_from_fmsave(ravenna_data):
    m = ravenna_data["meta"]
    assert m["source"] == "fmsave" and m["league"] == "Serie C/B"
    assert 24 <= len(ravenna_data["squad"]) <= 28                    # 27 in der ersten Mannschaft
    assert sum(1 for p in ravenna_data["squad"] if p.get("tr")) >= 23  # Bewertungen zugeordnet (gemessen: 23)
    assert len(m["rivals"]) == 18


# ---------------------------------------------------------------- Ligastufe und Scoutinggebiet
X = extract


def test_league_base():
    assert X.league_base('Serie C/B') == 'Serie C'
    assert X.league_base('Serie A') == 'Serie A'
    assert X.league_base('Regionalliga Gruppe Nord') == 'Regionalliga'


def test_league_tiers_groups_and_order():
    clubs = {i: dict(nat=776, rep=r) for i, r in [(1, 7000), (2, 7200), (3, 5600), (4, 5500), (5, 4300), (6, 4400), (7, 4500)]}
    ll = {22: dict(name='Serie A', teams=[1, 2]), 23: dict(name='Serie BKT', teams=[3, 4]),
          3484: dict(name='Serie C/A', teams=[5]), 3485: dict(name='Serie C/B', teams=[6]), 3486: dict(name='Serie C/C', teams=[7])}
    t = X.league_tiers(ll, clubs)
    assert t[22] == (776, 1) and t[23] == (776, 2)
    assert t[3484] == t[3485] == t[3486] == (776, 3)


def _ctx(area):
    geo = {776: (2, 11), 1: (2, 11), 769: (2, 25), 1657: (5, 21)}
    cm = {10: dict(nat=776), 11: dict(nat=776), 12: dict(nat=769), 13: dict(nat=1657), 14: dict(nat=1)}
    return X.ScoutCtx(area=area, nat=776, continent=2, region=11, league_teams={10}, adjacent_teams={10, 11},
                      geo=geo, club_map=cm)


@pytest.mark.parametrize('area,club,nat,expected', [
    (1, 0, 776, True), (1, 0, 769, False), (1, 10, 776, False),
    (2, 10, 769, True), (2, 11, 776, False),
    (3, 11, 776, True), (3, 12, 776, False),
    (4, 11, 769, True), (4, 0, 776, True), (4, 12, 776, False),
    (5, 14, 769, True), (5, 12, 776, False),
    (6, 12, 1657, True), (6, 13, 776, False),
    (7, 13, 1657, True),
])
def test_in_scout_area(area, club, nat, expected):
    assert X.in_scout_area(dict(club=club, nat=nat), _ctx(area)) is expected


def test_no_ctx_means_worldwide():
    assert X.in_scout_area(dict(club=12, nat=None), None) is True


def test_club_without_league_outside_league_areas():
    pl = dict(club=99, nat=776)                     # Verein ohne spielbare Liga
    ctx = _ctx(2); ctx.club_map[99] = dict(nat=776)
    assert X.in_scout_area(pl, ctx) is False
    ctx.area = 4
    assert X.in_scout_area(pl, ctx) is True


def test_weaker_league_compares_groups():
    clubs = {1: dict(nat=776, rep=4500), 2: dict(nat=776, rep=4500), 3: dict(nat=776, rep=4200),
             4: dict(nat=776, rep=3000), 5: dict(nat=776, rep=4268), 6: dict(nat=769, rep=4000)}
    ll = {1: dict(name='Serie C/B', teams=[1, 2]), 2: dict(name='Serie C/A', teams=[3]),
          3: dict(name='Serie D/A', teams=[4]), 4: dict(name='Eccellenza', teams=[5]),
          5: dict(name='3. Liga', teams=[6])}
    g = X.league_groups(ll, clubs)
    assert g[1] == g[2] == (776, 'Serie C', 4400)    # eigene Gruppe: Mittel aller Staffeln
    assert X.weaker_league(g, 1, 2) is False         # gleiche Gruppe, obwohl die Staffel C/A schwächer ist
    assert X.weaker_league(g, 1, 3) is True          # 3000 gegen 4400
    assert X.weaker_league(g, 1, 4) is False         # 4268 = 97 % der eigenen Gruppe
    assert X.weaker_league(g, 1, 5) is True          # anderes Land, gleiche Regel: 4000 < 0,95 × 4400
    assert X.weaker_league(g, 1, None) is False      # Verein ohne Liga
    assert X.weaker_league(g, None, 3) is False      # eigene Liga unbekannt


def test_weaker_league_for_club_without_league():
    clubs = {1: dict(nat=776, rep=4500), 2: dict(nat=776, rep=4300)}
    g = X.league_groups({1: dict(name='Serie C/B', teams=[1, 2])}, clubs)      # Gruppenmittel 4400
    assert X.weaker_league(g, 1, None, dict(nat=776, rep=3500)) is True        # Serie-D-Verein: 3500 < 4180
    assert X.weaker_league(g, 1, None, dict(nat=776, rep=4300)) is False       # 98 % des Mittels
    assert X.weaker_league(g, 1, None, dict(nat=769, rep=1000)) is False       # anderes Land
    assert X.weaker_league(g, 1, None, dict(nat=776, rep=0)) is False          # ohne Reputation
    assert X.weaker_league(g, 1, None, dict(nat=776)) is False
    assert X.weaker_league(g, 1, None, {}) is False
    assert X.weaker_league(g, None, None, dict(nat=776, rep=1000)) is False    # eigene Liga unbekannt


def test_scout_context_needs_own_league_for_league_areas():
    tiers = {22: (776, 1), 23: (776, 2), 24: (776, 3), 30: (769, 1)}
    comps = {22: dict(teams=[1]), 23: dict(teams=[2]), 24: dict(teams=[3]), 30: dict(teams=[4])}
    geo = {776: (2, 11)}
    for area in (2, 3):
        ctx, note = X.scout_context(area, 776, None, tiers, comps, geo, {})
        assert ctx is None and note == X.SCOUT_NOTE_MISSING
    ctx, note = X.scout_context(3, 776, 23, tiers, comps, geo, {})
    assert note is None and ctx.league_teams == {2} and ctx.adjacent_teams == {1, 2, 3}
    ctx, note = X.scout_context(4, 776, None, tiers, comps, geo, {})
    assert note is None and ctx.area == 4
    assert X.scout_context(5, 769, 30, tiers, comps, geo, {}) == (None, X.SCOUT_NOTE_MISSING)   # keine Geodaten
    assert X.scout_context(None, 776, 22, tiers, comps, geo, {}) == (None, X.SCOUT_NOTE_MISSING)


def test_own_league_includes_all_staffeln():
    # Spiel (Screenshot 15.11.): „Serie C – Umfasst Spieler in unserer Liga“ = alle drei Staffeln
    tiers = {21: (776, 2), 31: (776, 3), 32: (776, 3), 33: (776, 3), 40: (769, 3)}
    comps = {21: dict(teams=[1]), 31: dict(teams=[2]), 32: dict(teams=[3]), 33: dict(teams=[4]),
             40: dict(teams=[5])}
    ctx, note = X.scout_context(2, 776, 32, tiers, comps, {776: (2, 11)}, {})
    assert note is None and ctx.league_teams == {2, 3, 4}


def test_willingness_uses_club_reputation():
    cm = {1: dict(rep=4300), 2: dict(rep=7100), 3: dict(rep=4000), 4: dict(rep=0), 5: dict()}
    assert X.club_rep_diff(2, 1, cm) == 56                       # Serie A gegen Serie C
    assert X.club_rep_diff(4, 1, cm) == X.club_rep_diff(5, 1, cm) == X.club_rep_diff(9, 1, cm) == 0
    assert X.club_rep_diff(2, 4, cm) == 0                        # eigene Reputation unbekannt: neutral
    assert X.club_rep_diff(0, 1, cm) == X.FREE_AGENT_DIFF

    def will(club, free=False):
        return X.willingness_score(X.club_rep_diff(club, 1, cm), free, 2.0, 26)
    assert will(2) < will(4) < will(3)                           # größerer Verein → geringere Chance
    assert will(4) == will(5) == will(1)                         # unbekannt = gleich groß
    assert will(0, free=True) > will(3)


def test_vis_selection_ignores_ca_and_pa():
    import random
    rnd = random.Random(7)
    area = [dict(id=i, club=i % 30, nat=776 if i % 3 else 769, age=16 + i % 20, ca=rnd.randint(40, 160),
                 pa=rnd.randint(60, 190), attrs=[rnd.randint(1, 100) for _ in range(54)]) for i in range(400)]
    will = {pl['id']: rnd.randint(2, 97) for pl in area}
    con = {pl['id']: dict(end=None if pl['id'] % 9 == 0 else f'202{pl["id"] % 5 + 6}-06-30') for pl in area}
    rep = {c: rnd.randint(0, 5000) for c in range(1, 30)}
    club_map = {c: dict(nat=776 if c % 4 else 769, rep=rep[c]) for c in range(1, 30)}
    league_of = {c: 100 + c % 6 for c in range(1, 30) if c % 5}
    near = {101, 102, 103}

    def rel(pl):
        return X.pool_relevance(pl, club_map, 776, near, league_of)

    def run():
        out = X.select_pool(area, will, con, rep, lambda pl: 80 <= pl['ca'] <= 130, lambda pl: -pl['ca'],
                            relevance=rel, my_rep=2500, vis_ok=lambda pl: pl['club'] != 0 or pl['age'] >= 18,
                            vis_n=250, quality_n=80)
        return [pl['id'] for pl, v in out if v], [pl['id'] for pl, v in out if not v]
    vis1, qual1 = run()
    cas, pas = [pl['ca'] for pl in area], [pl['pa'] for pl in area]
    rnd.shuffle(cas); rnd.shuffle(pas)
    for pl, ca, pa in zip(area, cas, pas):
        pl['ca'], pl['pa'] = ca, pa
        rnd.shuffle(pl['attrs'])
    vis2, qual2 = run()
    assert len(vis1) == 250 and vis1 == vis2                      # Auswahl und Reihenfolge gleich
    assert qual1 != qual2 and not set(vis1) & set(qual1)          # Qualitätsteil darf sich ändern, keine Doppelten
    byid = {pl['id']: pl for pl in area}
    keys = [(rel(byid[i]), -(will[i] // 10)) for i in vis1]
    assert keys == sorted(keys)                                   # Nähe, dann Wechselchance-Stufe
    assert len({k[0] for k in keys}) > 1


def test_vis_order_within_band_by_reputation_gap():
    area = [dict(id=1, club=5), dict(id=2, club=6), dict(id=3, club=0), dict(id=4, club=6), dict(id=5, club=7),
            dict(id=6, club=8)]
    will = {1: 91, 2: 95, 3: 97, 4: 95, 5: 80, 6: 93}
    con = {1: dict(end='2027-06-30'), 2: dict(end='2028-06-30'), 4: dict(end='2026-12-31'), 5: dict(end=None)}
    rep = {5: 3000, 6: 4500, 7: 4300, 8: 5300}
    out = X.select_pool(area, will, con, rep, lambda pl: False, lambda pl: 0, my_rep=4300)
    # Stufe 90er: Verein 6 (Abstand 200) vor Verein 8 (1000) vor Verein 5 (1300) vor vereinslos (ohne Reputation);
    # bei gleichem Verein entscheidet das Vertragsende; Stufe 80er (trotz Abstand 0) zuletzt
    assert [pl['id'] for pl, v in out] == [4, 2, 6, 1, 3, 5] and all(v for _, v in out)


def test_vis_relevance_before_willingness_band():
    # Serie-B-Verein (Liga Stufe ± 1) vor Verein ohne Liga und vor fremdem Land, alle in derselben Wechselchance-Stufe
    club_map = {1: dict(nat=776, rep=4300), 10: dict(nat=776, rep=5200), 11: dict(nat=776, rep=4300),
                12: dict(nat=769, rep=4300), 13: dict(nat=776, rep=7000)}
    league_of = {1: 103, 10: 102, 13: 101}            # 11 und 12 ohne spielbare Liga
    near = {102, 103, 104}
    area = [dict(id=1, club=11, nat=776), dict(id=2, club=10, nat=776), dict(id=3, club=12, nat=776),
            dict(id=4, club=0, nat=776), dict(id=5, club=0, nat=769), dict(id=6, club=13, nat=776),
            dict(id=7, club=10, nat=776)]
    will = {1: 75, 2: 72, 3: 79, 4: 97, 5: 97, 6: 70, 7: 55}
    rep = {c: v['rep'] for c, v in club_map.items()}

    def rel(pl):
        return X.pool_relevance(pl, club_map, 776, near, league_of)
    assert [rel(pl) for pl in area] == [1, 0, 2, 1, 2, 2, 0]
    out = X.select_pool(area, will, {}, rep, lambda pl: False, lambda pl: 0, relevance=rel, my_rep=4300)
    order = [pl['id'] for pl, _ in out]
    assert order.index(2) < order.index(1)            # Serie B vor Verein ohne Liga, gleiche Stufe 70er
    assert order == [2, 7, 4, 1, 5, 3, 6]
    # vis_ok schließt aus (z. B. Vereinslose unter 18)
    out = X.select_pool(area, will, {}, rep, lambda pl: False, lambda pl: 0, relevance=rel, my_rep=4300,
                        vis_ok=lambda pl: pl['club'] != 0)
    assert 4 not in [pl['id'] for pl, _ in out] and 5 not in [pl['id'] for pl, _ in out]


def test_own_reader_willingness_ignores_ca():
    # Eigener Leser: kein Vereinsabstand aus Stärke; CA/PA/Attribute ändern die Wechselchance nicht
    base = dict(id=1, club=5, pers=[10, 15, 12] + [10] * 5)
    cm = {5: dict(), 1: dict()}
    outs = set()
    for ca in (40, 90, 150, 199):
        pl = dict(base, ca=ca, pa=ca + 10, attrs=[ca % 100] * 54)
        outs.add(X.player_willingness(pl, 1, cm, False, 2.0, 26))
    assert len(outs) == 1
    assert X.club_diff(5, 1, cm, False) == 0 and X.club_diff(0, 1, cm, False) == X.FREE_AGENT_DIFF
    assert X.player_willingness(dict(base, club=1), 1, cm, False, 2.0, 26) is None


def test_willingness_ignores_personality():
    # Ehrgeiz und Loyalität sieht man im Spiel ohne Scouting nicht → keine Wirkung auf die Wechselchance
    cm = {1: dict(rep=4300), 2: dict(rep=7100), 3: dict(rep=3000)}
    for club in (2, 3, 0):
        outs = {X.player_willingness(dict(id=1, club=club, pers=pers), 1, cm, True, 2.0, 26)
                for pers in ([10] * 8, [1, 20, 20] + [10] * 5, [20, 1, 1] + [1] * 5, None)}
        assert len(outs) == 1


def test_rep_diff_cap_for_small_clubs():
    cm = {1: dict(rep=4300), 2: dict(rep=1000), 3: dict(rep=4100)}
    assert X.club_diff(2, 1, cm, True) == X.REP_DIFF_MIN == -4
    assert X.club_diff(3, 1, cm, True) == -4
    assert X.club_diff(0, 1, cm, True) == X.FREE_AGENT_DIFF


def test_has_lower_tier():
    tiers = {22: (776, 1), 23: (776, 2), 24: (776, 3), 30: (769, 1)}
    assert X.has_lower_tier(tiers, 23) is True
    assert X.has_lower_tier(tiers, 24) is False
    assert X.has_lower_tier(tiers, 30) is False
    assert X.has_lower_tier(tiers, None) is False


@pytest.mark.save
def test_ravenna_scout_area(ravenna_data):
    m = ravenna_data['meta']
    assert m['scout_filter'] == m['scout_area'] and m['nat'] == 'ITA'
    pool = ravenna_data['pool']
    assert pool and all(p['nat'] != '–' for p in pool[:200])
    inside = [p for p in pool if not p.get('out')]
    out = [p for p in pool if p.get('out')]
    # im Scoutinggebiet alle Spieler, keine Vorauswahl; sichtbar ohne Scouting sind alle außer Vereinslosen unter 18
    assert all(p['vis'] == bool(p['club'] or p['age'] >= 18) for p in inside)
    assert all(isinstance(p['weaker_league'], bool) and isinstance(p['near_league'], bool) for p in pool)
    # Schalter „Auch außerhalb meines Scoutinggebiets suchen“: eigene, markierte Auswahl außerhalb von Italien
    assert m['scout_outside'] is True and out and len(out) <= X.OUT_VIS_POOL + X.OUT_QUALITY_POOL
    assert any(p['vis'] for p in out) and sum(p['vis'] for p in out) <= X.OUT_VIS_POOL
    italian = ('Serie A', 'Serie BKT', 'Serie C/A', 'Serie C/B', 'Serie C/C')
    assert not any(p['lg'] in italian for p in out)
    assert all(p['nat'] != 'ITA' for p in out if not p['club'])                 # Vereinslose: eigene Nationalität
    assert all(p['lg'] in italian or not p['lg'] for p in inside)
    assert not {p['id'] for p in inside} & {p['id'] for p in out}
    assert all(p['out'] is True for p in out) and all('out' not in p for p in inside)
    vis = [p for p in inside if p['vis']]
    assert any(p['lg'] == 'Serie BKT' for p in vis) and any(p['weaker_league'] for p in vis)
    assert not any(not p['club'] and p['age'] < 18 for p in vis)


def test_pick_tactic_takes_first_slot():
    assert extract.pick_tactic([{'name': f'T{i}', 'slot': i} for i in range(3)])['name'] == 'T0'
    assert extract.pick_tactic([]) is None


def _tactics_man(idx, *names, broken=(), head='2244001b00000000'):
    """Synthetischer Block tactics_man: <u32 Index> <u16 Index+1>, dann je Taktik Kopf, Name und 22 Slots.
    Taktiken in broken bekommen eine unbekannte Position und sind damit nicht lesbar."""
    import struct
    sub = b'\x02\x02\x02' + bytes(8) + b'\xff' + bytes(4) + struct.pack('<Q', 1)
    out = b'..' + struct.pack('<IH', idx, idx + 1)
    for k, name in enumerate(names):
        raw = name.encode()
        out += bytes.fromhex(head) + struct.pack('<I', len(raw)) + raw
        for i in range(22):
            pos = 0 if k in broken and i == 5 else 0x400
            out += b'\x44\x00\x02' + struct.pack('<HH', pos, 0) + b'\x00\x01\x01' + struct.pack('<IQ', 1, 1) + sub
    return extract.read_tactics({0: out}, {'tactics_man': 0})


def test_read_tactics_places_two_and_three():
    for idx in (1, 2):
        saved = _tactics_man(idx, 'T0', 'T1', 'T2')
        assert [s['slot'] for s in saved] == [0, 1, 2]
        assert extract.pick_tactic(saved)['name'] == f'T{idx}'
        assert extract.chosen_unread(saved) is None
        assert all(len(s['slots']) == 11 for s in saved)


def test_read_tactics_skipped_head_keeps_numbering():
    saved = _tactics_man(2, 'T0', 'T1', 'T2', broken={1})
    assert [(s['name'], s['slot']) for s in saved] == [('T0', 0), ('T2', 2)]
    assert extract.pick_tactic(saved)['name'] == 'T2'
    assert extract.chosen_unread(saved) is None


def test_read_tactics_chosen_head_unreadable():
    saved = _tactics_man(1, 'T0', 'T1', 'T2', broken={1})
    assert extract.pick_tactic(saved)['name'] == 'T0'
    assert extract.chosen_unread(saved) == 2          # Platz 2 gewählt, aber nicht lesbar


def test_read_tactics_index_out_of_range_or_missing():
    saved = _tactics_man(5, 'T0', 'T1')
    assert not any(s['chosen'] for s in saved) and extract.chosen_unread(saved) is None
    assert extract.pick_tactic(saved)['name'] == 'T0'
    assert extract.chosen_unread([{'name': 'T0', 'slot': 0}]) is None
    assert extract.chosen_unread([]) is None


def test_active_index():
    head = bytes.fromhex('2244001b 000000 00 2b000000')
    ai = extract.active_index
    assert ai(b'..' + bytes.fromhex('000000000100') + head, 8) == 0
    assert ai(b'..' + bytes.fromhex('010000000200') + head, 8) == 1
    assert ai(b'..' + bytes.fromhex('010000000100') + head, 8) is None     # u16 != u32 + 1
    assert ai(b'abcde' + head, 5) is None                                  # erster Kopf bei Position < 6


def test_pick_tactic_prefers_chosen():
    saved = [{'name': 'T0'}, {'name': 'T1', 'chosen': True}, {'name': 'T2'}]
    assert extract.pick_tactic(saved)['name'] == 'T1'
    assert extract.pick_tactic([{'name': 'T0'}, {'name': 'T1'}])['name'] == 'T0'
    assert extract.pick_tactic([{'name': 'T0', 'chosen': False}])['name'] == 'T0'
    assert extract.pick_tactic([]) is None


def test_style_codes_known():
    keys = {'vertical_tikitaka', 'tikitaka', 'gegenpress', 'counter', 'wings', 'direct'}
    codes = ['TREV', 'EGEG', 'TNOC', 'IKIT', 'TUOR', 'GNIW', 'ERID', 'ETAC', 'KRAP', 'IULF']
    assert all(extract.STYLE_CODES[c] in keys for c in codes)
    exp = dict(TREV='vertical_tikitaka', EGEG='gegenpress', TNOC='tikitaka', IKIT='tikitaka', TUOR='direct',
               GNIW='wings', ERID='counter', ETAC='counter', KRAP='counter', IULF='counter')
    assert {c: extract.STYLE_CODES[c] for c in exp} == exp


@pytest.mark.save
@pytest.mark.parametrize('suffix,code', [(' ball', 'TNOC'), (' gegenpressing', 'EGEG'), ('  tiki taka', 'IKIT'),
                                         (' langer hafer', 'TUOR'), (' vert tiki taka', 'TREV')])
def test_newest_ravenna_saves_pick_first_tactic(suffix, code):
    import os
    from conftest import GAMES_DIR
    path = os.path.join(GAMES_DIR, f"Haribaert Kachinski – Ravenna{suffix}.fm")
    if not os.path.isfile(path):
        pytest.skip(f"Spielstand fehlt: {path}")
    frames, offs = extract.read_frames(path)
    names = extract.directory(frames, offs)
    saved = extract.read_tactics(frames, names)
    assert len(saved) == 3
    assert extract.pick_tactic(saved)['style_code'] == code


@pytest.mark.save
@pytest.mark.parametrize('suffix,name,code', [
    (' 2 spieltaktik', '5-2-3 DM Breit (Kontrolliert) – Ballbesitzspiel', 'TNOC'),
    (' beton anrühren', None, 'KRAP'), (' catanaccio', None, 'ETAC'),
    (' Dire  Konter', None, 'ERID'), (' Dyn Konter', None, 'IULF')])
def test_ravenna_saves_pick_chosen_tactic(suffix, name, code):
    import os
    from conftest import GAMES_DIR
    path = os.path.join(GAMES_DIR, f"Haribaert Kachinski – Ravenna{suffix}.fm")
    if not os.path.isfile(path):
        pytest.skip(f"Spielstand fehlt: {path}")
    frames, offs = extract.read_frames(path)
    names = extract.directory(frames, offs)
    t = extract.pick_tactic(extract.read_tactics(frames, names))
    assert t['style_code'] == code
    if name:
        assert t['name'] == name


# ---- Spielstandformat von FM27 27.2.1 (Vergleich „NK Osijek“ / „NK Osijek2“, 17.12.2026)
def test_read_tactics_27_2_header():
    saved = _tactics_man(1, 'T0', 'T1', head='2244001b02000100')
    assert [s['name'] for s in saved] == ['T0', 'T1'] and extract.pick_tactic(saved)['name'] == 'T1'


@pytest.mark.parametrize('head', ['2244001b00010001', '2244001b02000101'])
def test_read_tactics_skips_formation_templates(head):
    assert _tactics_man(0, '4-4-2', head=head) == []


def test_read_scout_area_27_2():
    h = bytes(20) + bytes.fromhex('3300070700000022000500b41aea07') + bytes(20)
    assert extract.read_scout_area({0: h}, {'humans': 0}) == 7


@pytest.mark.parametrize('neu', ['', '0001006c07', '00b41aea07'])
def test_club_finances_balance_old_and_27_2(neu):
    # 27.2 schiebt zwischen „ff 00“ und den Kontostand ein Byte 00 und ein Datum ein
    d = bytes(50) + bytes.fromhex('ff00' + neu + '6a75590000000000' + '01006c07' * 3) + bytes(20)
    assert extract.club_finances(extract.DB(d), {'end': 0})['balance'] == 6824841


@pytest.mark.save
def test_osijek_27_2_1_reads_tactic_scouting_and_balance(osijek_27_2_data):
    data = osijek_27_2_data
    # Rollen aus den Screenshots vom 17.12.; die Rolle mit Ball am rechten Flügel hat der Nutzer genannt
    abbr = {(s[0], s[1]): (s[5], s[6]) for s in data['tactic']['slots']}
    assert abbr == {('GK', 50): ('TW', 'TW'), ('DR', 86): ('AV', 'AV'), ('DC', 64): ('IV', 'IV'), ('DC', 36): ('IV', 'IV'),
                    ('DL', 14): ('FV', 'AV'), ('DM', 50): ('DM', 'As6'), ('MC', 70): ('Spm', 'DM'), ('MC', 30): ('ZM', 'MaMS'),
                    ('AMR', 85): ('AS', 'ÄMF'), ('AML', 15): ('FL', 'ÄMF'), ('ST', 50): ('MS', 'AUS')}
    m = data['meta']
    assert m['source'] == 'fmsave' and m['club'] == 'NK Osijek' and len(data['squad']) >= 20
    assert m['scout_area'] == 7 and m['finances']['balance'] > 0
    assert data['tactic']['name'] == '4-3-3 DM Breit – Flügelspiel'
    assert len(data['training']['weeks']) == 2


@pytest.mark.parametrize('kennung', ['0b', '0c'])            # 0c seit FM27 27.2
def test_training_weeks_old_and_27_2(kennung):
    name = 'Erholungswoche'.encode()
    woche = bytes.fromhex(kennung + '981aea0701' + '042c012c012c0100' * 7) + len(name).to_bytes(4, 'little') + name
    _, weeks = extract.training({0: bytes(40) + woche + bytes(20)}, {'training_man': 0})
    assert weeks == [[['2026-06-01', 'Erholungswoche']]]


# ---- Einlesen: jeder Block darf nur sich selbst kosten, nicht den ganzen Rest der Datei
def test_read_frames_returns_all_frames_and_offsets(tmp_path):
    import random
    import zstandard
    rnd = random.Random(1)
    inhalte = [rnd.randbytes(n) for n in (10, 700_000, 0, 300_000, 5)]
    c, daten, offs = zstandard.ZstdCompressor(), b'K' * 26, []
    for x in inhalte:
        offs.append(len(daten)); daten += c.compress(x)
    p = tmp_path / 'x.fm'; p.write_bytes(daten)
    assert extract.read_frames(str(p)) == (inhalte, offs)


def test_read_frames_is_linear(tmp_path):
    # früher wurde je Block der Rest der Datei kopiert (Osijek: 67 s für 1208 Blöcke)
    import time
    import zstandard
    klein, gross = zstandard.compress(b'x'), zstandard.compress(os.urandom(40_000_000))
    p = tmp_path / 'x.fm'; p.write_bytes(bytes(26) + klein * 1500 + gross)
    t = time.perf_counter()
    frames, _ = extract.read_frames(str(p))
    assert len(frames) == 1501 and time.perf_counter() - t < 5


# ---- mehrere menschliche Manager („Trainertest .fm“)
def _eintrag(manager, verein, nr=b'\xd3\x69\xa6\x04'):
    m, v = manager.encode(), verein.encode()
    return len(m).to_bytes(4, 'little') + m + len(v).to_bytes(4, 'little') + v + nr


def test_parse_summary_takes_first_of_several_managers():
    kopf, datum = b'27.0.0\x01\x00\x00\x00\xaa\x0e\x02', b'\x05\x1a\xea\x07'
    einer = extract.parse_summary(kopf + _eintrag('Ivan Kurasic', 'NK Osijek') + datum)
    assert einer == dict(manager='Ivan Kurasic', club='NK Osijek', game_date=datetime.date(2026, 1, 5), others=[])
    drei = extract.parse_summary(kopf + _eintrag('Trainer Test', 'Albion') + _eintrag('Trainer Test Zwei', 'Defensor Sporting')
                                 + _eintrag('Dritte', 'Boca') + datum)
    assert (drei['manager'], drei['club'], drei['others']) == ('Trainer Test', 'Albion', ['Trainer Test Zwei', 'Dritte'])
    assert drei['game_date'] == datetime.date(2026, 1, 5)


def _trainer(name, wert, abstand=450):
    """Staff-Block (0c, 26 Neigungen, 26 Attribute, ff×4) und dahinter der Personenkopf mit Name."""
    block = b'\x0c' + bytes([10] * 26) + bytes([wert] * 26) + b'\xff' * 4
    n = name.encode()
    kopf = b'\xff' * 4 + b'\x00' + len(n).to_bytes(4, 'little') + n + bytes(22) + bytes([11] * 8)
    return block + bytes(abstand - len(block) - 9) + kopf + bytes(400)


def test_read_coach_needs_the_exact_name():
    d = bytes(3000) + _trainer('Trainer Test', 50) + _trainer('Trainer Test Zwei', 90)
    assert extract.read_coach(d, 'Trainer Test')['coaching']['Offensive'] == 10
    assert extract.read_coach(d, 'Trainer Test Zwei')['coaching']['Offensive'] == 18


def test_read_coach_ignores_block_of_another_person():
    # der Block liegt 450–575 Byte vor dem Namen; weiter vorn gehört er zu jemand anderem
    assert extract.read_coach(bytes(3000) + _trainer('Ivan Kurasic', 50, abstand=1500), 'Ivan Kurasic') is None


def test_read_coach_rejects_impossible_personality():
    d = (bytes(3000) + _trainer('Ivan Kurasic', 50)).replace(bytes([11] * 8), bytes([0] * 8))
    assert extract.read_coach(d, 'Ivan Kurasic') is None


def _namen(start, n):
    return b''.join((start + i).to_bytes(4, 'little') + len(x).to_bytes(4, 'little') + x
                    for i, x in ((i, f'Näme{i}'.encode()) for i in range(n)))


def test_name_tables_finds_the_two_largest_quickly():
    import time
    vor, nach, klein = _namen(7, 5000), _namen(1, 8000), _namen(3, 1200)
    d = bytes(6_000_000) + b'\x05' + vor + b'\xff' * 9 + klein + bytes(2_000_000) + nach + bytes(12_000_000)
    t = time.perf_counter()
    v, n = extract.name_tables(extract.DB(d))
    assert (len(v), v[7], len(n), n[8000]) == (5000, 'Näme0', 8000, 'Näme7999')
    assert time.perf_counter() - t < 0.8                 # Byte für Byte waren es mehrere Sekunden


def test_analyse_restores_garbage_collection(monkeypatch):
    import gc
    seen = []
    _readable(monkeypatch, lambda *a: seen.append(gc.isenabled()) or {'meta': {}})
    extract.analyse('x.fm')
    assert seen == [False] and gc.isenabled()


def test_manager_without_club_gets_a_clear_message(monkeypatch):
    # „Arbeitslos (v02).fm“: Vereinsname leer, Vereinsnummer ff×4; früher „kein lesbarer FM27-Spielstand“
    name = 'Haribaert Kachinski'.encode()
    raw = b'27.0.0\x00\xaa\x0e\x01' + len(name).to_bytes(4, 'little') + name + bytes(4) + b'\xff' * 4 + b'2\x01\xea\x07'
    s = extract.parse_summary(raw)
    assert (s['manager'], s['club'], s['game_date']) == ('Haribaert Kachinski', '', datetime.date(2026, 11, 2))
    with pytest.raises(extract.SaveReadError, match='keinen Verein'):
        extract.require_club(s)
    extract.require_club(dict(manager='A', club='B'))


def _slot_entry(pos, side, grp, subs, trail=b''):
    def mask(bits): return sum(1 << b for b in bits)
    out = b'\x44\x00\x02' + struct.pack('<HH', pos, side) + b'\x00\x01\x01' + struct.pack('<IQ', len(subs), mask([grp]))
    return out + b''.join(b'\x02\x02\x02' + bytes(8) + b'\xff' + bytes(4) + struct.pack('<Q', mask(s)) for s in subs) + trail


def test_osijek_roles_confirmed_by_screenshots():
    # Screenshots vom 17.12.: Petrusenko (DM) ist gegen den Ball „As6“, Vrbančić (ZM rechts) „DM“.
    fp = extract.ROLE_FP
    assert fp[('oop', 15, ((18,), (50, 53)))][1] == 'As6'
    assert fp[('oop', 15, ((20,), (47, 53)))][1] == 'DM'
    assert fp[('ip', 5, ((15,), (28,), (57,), (54,)))][1] == 'Spm'
    assert fp[('ip', 5, ((7,), (16,), (46,), (37, 54)))][1] == 'ZM'
    assert fp[('ip', 2, ((3,), (35, 54)))][1] == 'FV'
    assert fp[('ip', 2, ((3,), (34, 54)))][1] == 'AV'
    assert fp[('oop', 42, ((45,), (55,)))][1] == 'AUS'
    assert fp[('ip', 5, ((7,), (27,), (43,), (45,), (49,), (55,)))][1] == 'AS'   # Dolček, vom Nutzer genannt


def test_unknown_role_gets_default_of_its_own_phase_position():
    # ZM, der gegen den Ball Stürmer ist: Ersatzrolle muss eine Stürmerrolle sein, nicht „Zentraler Mittelfeldspieler“
    entries = [_slot_entry(0x400, 0, 60, [(1,)]), _slot_entry(0x4000, 0, 60, [(1,)])] * 11
    name = b'Test'
    head = b'\x22\x44\x00\x1b\x00\x00\x00\x00' + struct.pack('<I', len(name)) + name + bytes(16)
    t = extract.read_tactics({0: head + b''.join(entries)}, {'tactics_man': 0})
    assert len(t) == 1 and t[0]['unknown'] == 22
    assert t[0]['slots'][0][3:5] == ['cm', 'cfo']


def _tactic_bytes(entries, name=b'Test'):
    return b'\x22\x44\x00\x1b\x00\x00\x00\x00' + struct.pack('<I', len(name)) + name + bytes(16) + b''.join(entries)


INVERS = [(3,), (38,), (44,), (52,), (53,)]


def test_inverted_wing_back_differs_from_inverted_full_back_only_in_the_trail():
    # Ravenna: RV „IFV“ (schiebt zum DM) und LV „IAV“ (schiebt zum IV) haben gleiche Unterblöcke
    for trail, kurz, rolle in ((bytes.fromhex('00100000'), 'IFV', 'iwb'), (bytes.fromhex('00001000'), 'IAV', 'ifb')):
        entries = [_slot_entry(0x4, 0, 2, INVERS, trail), _slot_entry(0x4, 0, 9, [(41, 53)], bytes(5))] * 11
        t = extract.read_tactics({0: _tactic_bytes(entries)}, {'tactics_man': 0})
        assert (t[0]['slots'][0][3], t[0]['slots'][0][5]) == (rolle, kurz)


def _team_record(team, ip, oop):
    def codes(c): return b''.join(b'\x05' + struct.pack('<H', x) for x in c)
    return struct.pack('<I', team) + b'\x00' + b'\xff' * 4 + b'\x03\x04\x02' + codes(ip) + b'\x03\x04\x02' + codes(oop)


def _rv_tactic(subs_ip, team, ip, oop, other=b''):
    kopf = b'\x03\x01tad.' + bytes(13) + struct.pack('<I', team)
    entries = [_slot_entry(0x4, 0, 2, subs_ip, bytes(4)), _slot_entry(0x4, 0, 9, [(41, 53)], bytes(5))] * 11
    return extract.read_tactics({0: kopf + _tactic_bytes(entries) + other + _team_record(team, ip, oop)}, {'tactics_man': 0})[0]


def test_team_record_names_a_role_whose_fingerprint_is_changed_by_instructions():
    fv, av = 100 << 6 | 51, 234 << 6 | 51
    fremd = [(3,), (22,), (34, 54)]                          # Unterblock 22: unbekannte Spieleranweisung
    t = _rv_tactic(fremd, 356, [fv] * 11, [av] * 11, other=_team_record(77, [99 << 6 | 51] * 11, [av] * 11))
    assert t['slots'][0][3:7] == ['wb', 'fb', 'FV', 'AV'] and t['unknown'] == 0


def test_outdated_team_record_is_ignored():
    fremd = [(3,), (22,), (34, 54)]
    fv, av, prav = 100 << 6 | 51, 234 << 6 | 51, 235 << 6 | 51
    # andere Positionen (die Mannschaft spielte zuletzt eine andere Taktik)
    assert _rv_tactic(fremd, 356, [100 << 6 | 55] * 11, [av] * 11)['unknown'] == 11
    # gleiche Positionen, aber eine andere Rolle als die sicher erkannte
    assert _rv_tactic(fremd, 356, [fv] * 11, [prav] * 11)['unknown'] == 11
    # unbekannter Code: bleibt „?“
    t = _rv_tactic(fremd, 356, [17 << 6 | 51] * 11, [av] * 11)
    assert t['unknown'] == 11 and t['slots'][0][5] == '?'


def test_role_codes_agree_with_role_names():
    namen = {v[:2]: v for v in extract.ROLE_FP.values()} | {v[:2]: v for v in extract.ROLE_FP_TRAIL.values()}
    assert all(namen[v[:2]] == v for v in extract.ROLE_CODES.values())
    assert {v[:2] for v in extract.ROLE_CODES.values()} == set(namen)      # jede bestätigte Rolle hat ihren Code


@pytest.mark.save
def test_ravenna_role_codes_match_confirmed_roles(ravenna_save):
    frames, offs = extract.read_frames(ravenna_save)
    names = extract.directory(frames, offs)
    t = extract.pick_tactic(extract.read_tactics(frames, names))
    assert [(s[5], s[6]) for s in t['slots']] == [
        ('BTW', 'TW'), ('IFV', 'PrAV'), ('SpIV', 'IV'), ('IV', 'IV'), ('IAV', 'AbAV'), ('TSm', 'As6'), ('F', 'MaMS'),
        ('Spm', 'DM'), ('AS', 'ÄMF'), ('FL', 'ÄMF'), ('HRS', 'MS')]
    codes = extract.team_role_codes(frames[names['tactics_man']])
    assert [(extract.ROLE_CODES[a >> 6][1], extract.ROLE_CODES[b >> 6][1]) for a, b in codes] == [(s[5], s[6]) for s in t['slots']]


def test_tactic_knows_whether_the_team_record_belongs_to_it():
    fv, av = 100 << 6 | 51, 234 << 6 | 51
    assert _rv_tactic([(3,), (35, 54)], 356, [fv] * 11, [av] * 11)['played'] is True
    assert _rv_tactic([(3,), (35, 54)], 356, [fv] * 11, [235 << 6 | 51] * 11)['played'] is False    # andere Rolle
    assert _rv_tactic([(3,), (35, 54)], 356, [100 << 6 | 55] * 11, [av] * 11)['played'] is False


# ---- Teamanweisungen im Taktikkopf: Bitfelder aus den Stil-Spielständen (Ravenna) und von Osijek, Listen aus den
# Screenshots vom 17.12. (Stil-Dialoge „Mit Ball“/„Ohne Ball“, bei Osijek der Reiter „Teamanweisungen“)
HOCH = {'Pressinglinie': 'Hohes Pressing', 'Defensivlinie': 'Höher', 'Pressingauslösung': 'Häufiger',
        'Defensives Umschalten': 'Gegenpressing', 'Torwart – Spielaufbau kurz': 'Ja'}
TIEF = {'Pressinglinie': 'Tiefer Block', 'Defensivlinie': 'Tiefer', 'Verhalten Defensivlinie': 'Weiter zurückziehen'}
TEMPO_TW = 'Spielaufbau TW (Geschwindigkeit)'
STYLE_BITS = {
    'Tiki-Taka': (5, 'd0 50 03 00 08 14 82 22 64 88 00', {
        'Passspiel': 'Viel kürzer', 'Pass-Aufnahme': 'Pass in den Fuß', 'Spielaufbau-Strategie': 'Durch Pressing spielen',
        'Flankenstil': 'Flache Flanken', 'Spielaufbau TW': 'Innenverteidiger', TEMPO_TW: 'Schneller',
        'Abstöße': 'Kurz', 'Tempo': 'Viel geringer', 'Offensives Umschalten': 'Formation halten'}, HOCH),
    'Gegenpressing': (4, '80 00 00 00 0a 40 50 22 62 90 00', {
        'Spielaufbau-Strategie': 'Durch Pressing spielen', 'Spielaufbau TW': 'Innenverteidiger', 'Tempo': 'Viel höher',
        'Angriffsbreite': 'Enger', 'Offensives Umschalten': 'Konter'},
        {**HOCH, 'Pressingauslösung': 'Viel häufiger', 'Verhalten Defensivlinie': 'Mehr aufrücken'}),
    'Vertikales Tiki-Taka': (4, '88 10 8a 10 0a 10 61 22 64 80 00', {
        'Passspiel': 'Kürzer', 'Spielaufbau-Strategie': 'Durch Pressing spielen', 'Flankenstil': 'Flache Flanken',
        'Kreative Freiheit': 'Kreativer spielen', 'Aufbauspiel': 'Zentrum', 'Unterstützende Läufe': 'Beide Flügel',
        'Spielaufbau TW': 'Innenverteidiger', 'Abstöße': 'Kurz', 'Tempo': 'Geringer', 'Angriffsbreite': 'Viel enger',
        'Offensives Umschalten': 'Konter'}, HOCH),
    'Ballbesitzspiel': (5, '88 00 02 00 0a 10 01 22 64 80 00', {
        'Passspiel': 'Kürzer', 'Spielaufbau-Strategie': 'Durch Pressing spielen', 'Spielaufbau TW': 'Innenverteidiger',
        'Abstöße': 'Kurz', 'Tempo': 'Geringer'}, HOCH),
    'Langer Hafer': (4, '02 03 14 00 00 a0 40 44 80 01 02', {
        'Passspiel': 'Viel vertikaler', 'Spielaufbau-Strategie': 'Pressing umgehen', 'Geduld': 'Flanken früh schlagen',
        'Standards rausholen': 'Ja', 'Kreative Freiheit': 'Disziplinierter spielen', 'Abstöße': 'Lang', 'Tempo': 'Höher',
        'Offensives Umschalten': 'Konter'},
        {'Pressinglinie': 'Mittlerer Block', 'Defensivlinie': 'Tiefer', 'Defensives Umschalten': 'Neu formieren',
         'Tackling': 'Mehr in die Zweikämpfe gehen', 'Pressingfalle': 'Außen'}),
    'Catenaccio': (2, '04 01 14 00 00 08 61 84 88 66 00', {
        'Passspiel': 'Vertikaler', 'Spielaufbau-Strategie': 'Pressing umgehen', 'Standards rausholen': 'Ja',
        'Kreative Freiheit': 'Disziplinierter spielen', TEMPO_TW: 'Langsamer', 'Tempo': 'Geringer',
        'Angriffsbreite': 'Viel enger', 'Offensives Umschalten': 'Konter'},
        {**TIEF, 'Pressingauslösung': 'Seltener', 'Defensives Umschalten': 'Neu formieren', 'Tackling': 'Auf den Beinen bleiben'}),
    'Beton anrühren': (2, '24 03 14 00 04 28 11 84 88 65 02', {
        'Passspiel': 'Vertikaler', 'Pass-Aufnahme': 'Pass in die Tiefe', 'Spielaufbau-Strategie': 'Pressing umgehen',
        'Geduld': 'Flanken früh schlagen', 'Standards rausholen': 'Ja', 'Kreative Freiheit': 'Disziplinierter spielen',
        TEMPO_TW: 'Langsamer', 'Abstöße': 'Lang', 'Tempo': 'Geringer', 'Angriffsbreite': 'Enger'},
        {**TIEF, 'Pressingauslösung': 'Seltener', 'Defensives Umschalten': 'Neu formieren',
         'Tackling': 'Mehr in die Zweikämpfe gehen', 'Pressingfalle': 'Außen'}),
    'Direktes Kontern': (3, '24 01 00 00 00 84 40 84 04 21 00', {
        'Passspiel': 'Vertikaler', 'Pass-Aufnahme': 'Pass in die Tiefe', 'Spielaufbau-Strategie': 'Pressing umgehen',
        TEMPO_TW: 'Schneller', 'Tempo': 'Höher', 'Offensives Umschalten': 'Konter'},
        {**TIEF, 'Pressingauslösung': 'Häufiger', 'Tackling': 'Mehr in die Zweikämpfe gehen'}),
    'Dynamisches Kontern': (3, '28 20 00 00 00 84 40 44 44 21 00', {
        'Passspiel': 'Kürzer', 'Pass-Aufnahme': 'Pass in die Tiefe', TEMPO_TW: 'Schneller', 'Tempo': 'Höher',
        'Offensives Umschalten': 'Konter'},
        {**TIEF, 'Pressinglinie': 'Mittlerer Block', 'Pressingauslösung': 'Häufiger', 'Defensives Umschalten': 'Gegenpressing',
         'Tackling': 'Mehr in die Zweikämpfe gehen'}),
    'Osijek (individuell)': (4, '02 02 00 11 10 84 44 44 42 20 02', {
        'Passspiel': 'Viel vertikaler', 'Tempo': 'Höher', 'Angriffsbreite': 'Viel breiter', 'Offensives Umschalten': 'Konter',
        'Geduld': 'Flanken früh schlagen', 'Unterstützende Läufe': 'Beide Flügel', 'Aufbauspiel': 'Beide Flügel',
        TEMPO_TW: 'Schneller', 'Spielaufbau TW': 'Außenverteidiger'},
        {**TIEF, 'Pressinglinie': 'Mittlerer Block', 'Pressingauslösung': 'Viel häufiger',
         'Defensives Umschalten': 'Gegenpressing', 'Pressingfalle': 'Außen'}),
}
MENTALITY = {2: 'Defensiv', 3: 'Vorsichtig', 4: 'Ausgewogen', 5: 'Kontrolliert'}


def _settings(mentality, bits):
    return bytes(12) + bytes([4, 2, mentality, 7, 2, 3]) + bytes.fromhex(bits) + b'\x00\xff'


@pytest.mark.parametrize('style', STYLE_BITS)
def test_team_instructions_match_style_screenshots(style):
    mentality, bits, ip, oop = STYLE_BITS[style]
    assert extract.team_instructions(_settings(mentality, bits)) == (MENTALITY[mentality], ip, oop)


def test_team_instructions_leave_out_what_is_not_proven():
    # Stufe 7 und das einzelne Bit 2/04 kamen nie vor
    assert extract.team_instructions(_settings(7, '00 00 04 00 00 00 08 00 00 00 00')) == (None, {}, {})
    assert extract.team_instructions(b'\x00' * 40) == (None, None, None)                  # anderer Aufbau: nicht gelesen


@pytest.mark.save
@pytest.mark.parametrize('suffix,style', [(' tiki taka', 'Tiki-Taka'), (' gegenpressing', 'Gegenpressing'),
                                          (' ball', 'Ballbesitzspiel'), (' catanaccio', 'Catenaccio')])
def test_ravenna_style_saves_carry_instructions(suffix, style):
    import glob
    import os
    from conftest import GAMES_DIR
    hits = [p for p in glob.glob(os.path.join(GAMES_DIR, 'Haribaert Kachinski – Ravenna*.fm'))
            if ' '.join(os.path.basename(p)[:-3].split()).endswith('Ravenna' + suffix)]
    if not hits:
        pytest.skip('Spielstand fehlt: ' + suffix)
    frames, offs = extract.read_frames(hits[0])
    t = extract.pick_tactic(extract.read_tactics(frames, extract.directory(frames, offs)))
    want = STYLE_BITS[style]
    assert (t['mentality'], t['instructions_ip'], t['instructions_oop']) == (MENTALITY[want[0]], want[2], want[3])


@pytest.mark.save
def test_osijek_27_instructions_match_screenshot(osijek_27_2_data):
    t = osijek_27_2_data['tactic']
    want = STYLE_BITS['Osijek (individuell)']
    assert (t['mentality'], t['instructions_ip'], t['instructions_oop']) == (MENTALITY[want[0]], want[2], want[3])


@pytest.mark.save
def test_osijek_pool_holds_every_player_of_the_scouting_area(osijek_27_2_data):
    # Scoutliste im Spiel (Screenshot Transfervorschläge 18.12.): Riquelme und sieben weitere fehlten in der Vorauswahl
    pool = osijek_27_2_data['pool']
    assert osijek_27_2_data['meta']['scout_area_name'] == 'Weltweit' and len(pool) > 100_000
    assert any(p['n'] == 'Riquelme' and p['club'] == 'CR Vasco da Gama' for p in pool)
    names = {p['n'] for p in pool}
    assert {'Rowan Human', 'Henrik Nerguti', 'Ergis Arifi', 'Iarley Brito', 'Rrok Toma', 'Amadou Traoré', 'Ildi Gruda'} <= names
