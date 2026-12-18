"""Statische Prüfungen an cotrainer/ui/index.html (ohne Browser)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / 'cotrainer' / 'ui' / 'index.html').read_text(encoding='utf-8')


def test_style_and_instruction_groups_exist_in_pg():
    # Osijek (Flügelspiel) brach ab: STYLES nutzte die Gruppe 'ST', PG kannte sie nicht (15.11.)
    pg = re.search(r'const PG=\{(.*?)\};', HTML).group(1)
    groups = set(re.findall(r'(\w+):\[', pg))
    used = set(re.findall(r"\['([A-Z]+)','[A-Za-z ]+',[.0-9]+\]", HTML))
    assert used, 'keine Stil-Modifikatoren gefunden'
    assert used <= groups, f'fehlende Positionsgruppen in PG: {sorted(used - groups)}'


def test_about_modal_has_no_external_links():
    # ein Link würde das Programmfenster wegnavigieren (keine Online-Funktionen)
    body = HTML[HTML.index('function openAbout'):]
    body = body[:body.index('\nfunction ')]
    assert 'href="http' not in body and "href='http" not in body and 'fmsave' in body


def test_dev_api_is_separate_and_not_shipped():
    dev = (ROOT / 'cotrainer' / 'ui' / 'dev.js').read_text(encoding='utf-8')
    assert 'async function devApi' in dev and 'about:' in dev
    assert 'function devApi' not in HTML
    assert 'ui/dev.js' not in (ROOT / 'build.ps1').read_text(encoding='utf-8')


def test_numbers_use_german_decimal_comma():
    # toFixed() schreibt immer einen Punkt („Ø 10.4“); Zahlen für die Anzeige laufen über dec()
    assert 'const dec=' in HTML
    assert not re.findall(r'.{0,40}\.toFixed\(', HTML)


def test_about_modal_reports_errors():
    # schlägt API.about() fehl, darf der Klick nicht ohne Rückmeldung bleiben
    body = HTML[HTML.index('function openAbout'):]
    body = body[:body.index('\nfunction ')]
    assert 'try{' in body and 'catch' in body


def test_pitch_labels_are_short_with_full_names_as_tooltip():
    pitch = HTML[HTML.index('function pitch('):HTML.index('function roleLabel(')]
    assert 'title="' in pitch and 'roleShort(' in pitch


# Rollenlisten aus FM27, abgeschrieben von den Screenshots des Nutzers (17.12., Ordner „fm tool/Rollen“)
FM27_ROLES = {
    ('ip', 'GK'): 'Torwart|Ballspielender Torwart|Kompromissloser Torwart',
    ('ip', 'DC'): 'Innenverteidiger|Aufrückender Innenverteidiger|Spielaufbauender Innenverteidiger|Kompromissloser Innenverteidiger',
    ('ip', 'DL DR'): 'Außenverteidiger|Flügelverteidiger|Inverser Flügelverteidiger|Inverser Außenverteidiger|Spielmachender Flügelverteidiger',
    ('ip', 'WBL WBR'): 'Flügelverteidiger|Vorgeschobener Flügelverteidiger|Inverser Flügelverteidiger|Spielmachender Flügelverteidiger',
    ('ip', 'DM'): 'Defensiver Mittelfeldspieler|Tiefer Spielmacher|Abkippender Sechser',
    ('ip', 'MC'): 'Zentraler Mittelfeldspieler|Offensiver Mittelfeldspieler|Vorgeschobener Spielmacher|Weiter Achter|Halbraumspieler|Spielmacher',
    ('ip', 'ML MR'): 'Äußerer Mittelfeldspieler|Flügelspieler|Äußerer Spielmacher|Halbraumflügel',
    ('ip', 'AMC'): 'Offensiver Mittelfeldspieler|Vorgeschobener Spielmacher|Freigeist|Zweiter Stürmer|Halbraumspieler',
    ('ip', 'AML AMR'): 'Flügelspieler|Inverser Außenstürmer|Äußerer Spielmacher|Außenstürmer|Halbraumflügel',
    ('ip', 'ST'): 'Hängende Spitze|Mittelstürmer|Zielspieler|Knipser|Halbraumstürmer|Falsche Neun',
    ('oop', 'GK'): 'Torwart|Libero-Torwart|Linientorwart',
    ('oop', 'DC'): 'Innenverteidiger|Stoppender Innenverteidiger|Absichernder Innenverteidiger',
    ('oop', 'DL DR'): 'Außenverteidiger|Pressender Außenverteidiger|Abwartender Außenverteidiger',
    ('oop', 'WBL WBR'): 'Flügelverteidiger|Pressender Flügelverteidiger|Abwartender Flügelverteidiger',
    ('oop', 'DM'): 'Defensiver Mittelfeldspieler|Halbverteidiger|Pressender Sechser|Abschirmender Sechser|Flügelsichernder Sechser',
    ('oop', 'MC'): 'Zentraler Mittelfeldspieler|Pressender Achter|Abschirmender Achter',
    ('oop', 'ML MR'): 'Äußerer Mittelfeldspieler|Mitarbeitender Außenspieler|Äußerer Umschaltspieler',
    ('oop', 'AMC'): 'Offensiver Mittelfeldspieler|Mitarbeitender Zehner|Zentraler Umschaltzehner',
    ('oop', 'AML AMR'): 'Flügelspieler|Mitarbeitender Flügelspieler|Inverser Umschaltflügel|Umschaltflügel',
    ('oop', 'ST'): 'Mittelstürmer|Mitarbeitender Mittelstürmer|Zentraler Umschaltstürmer|Ausweichender Umschaltstürmer',
}
ROLE_LINE = re.compile(r"^R\('(\w+)','([^']+)','(ip|oop|both)','([A-Z ]*)','([A-Za-z ]+)','([A-Za-z ]+)'(?:,'([A-Z ]+)')?\);", re.M)


def ui_roles():
    """id -> (Name, {Phase: Positionen}, Attribute); das letzte Argument sind die Positionen gegen den Ball."""
    out = {}
    for rid, name, ph, pos, key, pref, opos in ROLE_LINE.findall(HTML):
        where = {p: (opos if p == 'oop' and opos else pos).split() for p in ('ip', 'oop') if ph in (p, 'both')}
        assert rid not in out, rid
        out[rid] = (name, where, (key + ' ' + pref).split())
    return out


def test_roles_per_position_match_fm27():
    roles = ui_roles()
    for (ph, positions), names in FM27_ROLES.items():
        for pos in positions.split():
            have = [n for n, where, _ in roles.values() if pos in where.get(ph, [])]
            assert sorted(have) == sorted(names.split('|')), (ph, pos)


def test_every_used_role_exists():
    from cotrainer import extract
    roles = ui_roles()
    used = {r for t in extract.ROLE_DEFAULT.values() for r in t} | {v[0] for v in extract.ROLE_FP.values()}
    block = HTML.split('const FORMATIONS={')[1].split('\n};')[0]
    used |= {r for m in re.findall(r"\['[A-Z]+',\d+,\d+,'(\w+)','(\w+)'", block) for r in m}
    assert used <= set(roles), used - set(roles)
    names = {rid: v[0] for rid, v in roles.items()}
    assert {v[2] for v in extract.ROLE_FP.values() if names[v[0]] != v[2]} == set()


def test_default_roles_fit_their_position():
    from cotrainer import extract
    roles = ui_roles()
    for pos, (ip, oop) in extract.ROLE_DEFAULT.items():
        if pos == 'SW':
            continue   # Libero gibt es nicht
        assert pos in roles[ip][1]['ip'], (pos, ip)
        assert pos in roles[oop][1]['oop'], (pos, oop)


def test_builtin_formations_use_roles_of_their_position():
    roles = ui_roles()
    block = HTML.split('const FORMATIONS={')[1].split('\n};')[0]
    for pos, ip, oop in re.findall(r"\['([A-Z]+)',\d+,\d+,'(\w+)','(\w+)'", block):
        if ip != 'wcb':   # nur außen in der Dreierkette, Liste aus dem Spiel fehlt noch
            assert pos in roles[ip][1]['ip'], (pos, ip)
        assert pos in roles[oop][1]['oop'], (pos, oop)


def test_instruction_weights_use_names_from_the_save():
    """Jeder Schlüssel in INSTR muss so heißen wie eine Anweisung, die extract.py liefert."""
    from cotrainer import extract
    known = {f'{key}:{value}' for key, _, _, value in extract.INSTRUCTION_BITS + extract.INSTRUCTION_BITS_OOP}
    block = HTML.split('const INSTR={')[1].split('\n};')[0]
    keys = re.findall(r"^ '([^']+)':\{m:", block, re.M)
    assert len(keys) >= 12 and set(keys) <= known, set(keys) - known


def test_program_is_called_kaderkompass():
    """„Co-Trainer“ darf nur noch den Assistenztrainer im Spiel meinen, nicht das Programm."""
    assert '<title>Kaderkompass</title>' in HTML and 'Über Kaderkompass' in HTML
    for text in [HTML, (ROOT / 'cotrainer' / 'ui' / 'taktik.js').read_text(encoding='utf-8')]:
        for m in re.finditer(r'.{0,20}Co-Trainer.{0,25}', text):
            assert re.search(r'(einen|einem) Co-Trainer|– Co-Trainer mit', m.group(0)), m.group(0)
    for f in ['build.ps1', 'tools/third_party.py', 'cotrainer/app.py', 'cotrainer/extract.py']:
        assert 'Co-Trainer' not in (ROOT / f).read_text(encoding='utf-8'), f
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')     # nennt den alten Namen nur als Hinweis
    assert readme.startswith('# Kaderkompass') and readme.count('Co-Trainer') == 3


def test_transfer_search_is_loaded_and_shipped():
    """Die Suche der Transfervorschläge liegt in suche.js; jedes eingebundene Skript muss in die .exe."""
    scripts = re.findall(r'<script src="([^"]+)"', HTML)
    assert 'suche.js' in scripts
    build = (ROOT / 'build.ps1').read_text(encoding='utf-8')
    for s in scripts:
        if s != 'dev.js':
            assert f"'cotrainer/ui/{s};cotrainer/ui'" in build, s
    assert 'id="fq"' in HTML and 'SUCHE.searchPool' in HTML


def test_training_guide_warns_against_delegating_to_the_assistant():
    assert 'nicht an den Assistenztrainer abgeben' in HTML


def test_saved_plans_show_eight_weeks_from_the_current_one():
    assert 'const PLAN_WEEKS=8;' in HTML
    assert 'TAKTIK.planWindow(w,DATA.meta.date,PLAN_WEEKS)' in HTML


def test_training_texts_match_fm27():
    # Kurztexte und Kategorie nach den Screenshots des Trainingsbildschirms (18.12.2026)
    assert "'Ballvortrag':'Entscheidungen mit Ball'" in HTML
    assert "'Letztes Drittel':'Laufwege vor dem Ball'" in HTML
    assert "so:['Aktivitäten'" in HTML and "'Sonstiges'" not in HTML
    assert 'const INT=' not in HTML                     # war unbenutzt
    assert 'nur fürs nächste Spiel' in HTML              # Spielvorbereitung steigert die Vertrautheit nicht


def test_training_plan_uses_only_tactical_sessions_for_familiarity():
    assert 'TAKTIK.tacticSessions(' in HTML and 'TAKTIK.FE_GROUPS' in HTML
    assert "'Letztes Drittel':I[3]" not in HTML         # Chancen kreieren wird nicht mehr ersetzt


def test_training_guide_uses_fm27_buttons():
    for s in ['Schwerpunkt planen', 'Neuen Plan erstellen', 'Trainingsplan speichern', 'Eigene Pläne']:
        assert s in HTML, s
    assert 'Den Plan kopieren' not in HTML


def test_tip_for_strong_opponents_swaps_match_preparation_only():
    # Fr E2 ist eine Taktikeinheit; getauscht wird nur Spielvorbereitung gegen Spielvorbereitung (Fr E3, Ecken)
    assert 'Fr E3 („Ecken“) auf „Defensivblock“' in HTML and 'Fr E2 auf' not in HTML


def test_match_day_has_the_match_in_the_second_session():
    # In den Plänen des Spiels steht das Spiel am Samstag in E2 (Pause · Spiel · Pause), siehe HANDOFF Punkt 35
    assert "['Sa',['Pause','Spiel','Pause']]" in HTML


def test_training_offers_plan_c_for_weeks_with_a_midweek_match():
    assert 'TAKTIK.midweekWeek(ipA,oopA)' in HTML and 'Wochenplan C' in HTML
    assert 'Do = Spiel' not in HTML                     # alter Tipp ging von Donnerstagsspielen aus; das Spiel legt sie auf Mittwoch


def test_training_plans_can_be_sent_to_the_game():
    assert 'API.export_plans(' in HTML and 'Pläne ins Spiel übernehmen' in HTML
    dev = (ROOT / 'cotrainer' / 'ui' / 'dev.js').read_text(encoding='utf-8')
    assert 'export_plans:' in dev


def test_guide_says_the_game_moves_a_plan_to_the_match_day():
    # im Spiel bestätigt (HANDOFF Punkt 36): eine Woche mit nur einem Spiel am Freitag beginnt mit dem Dienstag des Plans
    assert 'verschiebt das Spiel den Plan selbst' in HTML


def test_interface_unpacks_the_pool_before_use():
    assert 'data.pool=SUCHE.unpackPool(data.pool)' in HTML
    assert 'als mögliche Transferziele ausgewählt' not in HTML          # die Suche umfasst jetzt das ganze Scoutinggebiet


def test_suggestions_hide_much_stronger_players_unless_switched_on():
    # ohne Vorauswahl kamen sonst ältere Spieler großer Vereine nach oben (Osijek: Clasie, Veltman, de Jong)
    assert 'auch deutlich stärkere Spieler' in HTML
    assert "if(!S.f.strong&&p.rel==='deutlich stärker')continue;" in HTML
    assert 'maxRel' not in HTML                         # alter, nie benutzter Filter


def test_attribute_names_follow_fm27():
    # Rollen-Screenshots (Schlüsselattribute, 17.12.): FM27 nennt diese Attribute anders. „Einsatzfreude“ ist
    # Work Rate (Wor): bei fünf Osijek-Spielern gleicher Wert, Grundfitness (Nat) wich bei dreien ab.
    an = dict(re.findall(r"(\w+):'([^']+)'", re.search(r'const AN=\{(.*?)\};', HTML, re.S).group(1)))
    assert {k: an[k] for k in ('Hea', 'Mar', 'Jum', 'Cmd', 'Han', 'Wor')} == {
        'Hea': 'Kopfballtechnik', 'Mar': 'Deckung', 'Jum': 'Sprunghöhe', 'Cmd': 'Strafraumkontrolle',
        'Han': 'Halten', 'Wor': 'Einsatzfreude'}
    for old in ('Laufbereitschaft', 'Manndeckung', 'Sprungkraft', 'Strafraumbeherrschung', 'Fangsicherheit'):
        assert old not in HTML, old


def _fn(name):
    body = HTML[HTML.index('function ' + name + '('):]
    return body[:body.index('\nfunction ')]


def test_result_shows_one_tab_at_a_time():
    # Wunsch des Nutzers (18.12.): echte Reiter statt einer langen Seite; die Häkchen „Anzeigen“ entfallen
    render = _fn('render')
    assert 'class="tabs"' in render and 'showSection(' in render
    assert 'S.visible' not in HTML and 'toggleSec' not in HTML and '<h3>Anzeigen</h3>' not in HTML
    assert "SECTIONS.find(x=>x[0]===S.tab)" in render     # nur der offene Reiter wird gebaut
    assert 'S.tab=k' in _fn('showSection')


def test_start_step_picks_the_first_tab():
    # Schritt 3 bleibt (Entscheidung des Nutzers), wählt aber den Reiter, mit dem das Ergebnis öffnet
    picks = re.search(r'const PICKS=\[(.*?)\];', HTML, re.S).group(1)
    assert "'alles'" not in picks
    assert 'Mit welchem Bereich möchtest du starten?' in HTML
    start = _fn('start')
    assert "pick==='zuletzt'" in start and 'S.tab=' in start


def test_player_profile_follows_fm27():
    # Spielerprofile im Spiel (Pictures\fm tool\Spielerattribute, 18.12.): Namen, Gruppen und Reihenfolge
    an = dict(re.findall(r"(\w+):'([^']+)'", re.search(r'const AN=\{(.*?)\};', HTML, re.S).group(1)))
    assert {k: an[k] for k in ('Det', 'Ldr', 'LTh', 'Ecc', 'Pun', 'TRO')} == {
        'Det': 'Zielstrebigkeit', 'Ldr': 'Führungsqualitäten', 'LTh': 'Weite Einwürfe', 'Ecc': 'Exzentrizität',
        'Pun': 'Fausten (Tendenz)', 'TRO': 'Herauslaufen (Tendenz)'}
    names = lambda keys: [an[k] for k in keys.replace("'", '').split(',')]
    groups = re.search(r'const GROUPS=(.*?);\n', HTML).group(1)
    assert names(re.search(r"\['Technisch',\[(.*?)\]", groups).group(1)) == [
        'Abschluss', 'Ballannahme', 'Deckung', 'Dribbling', 'Flanken', 'Kopfballtechnik', 'Passen', 'Tackling', 'Technik',
        'Weitschüsse']
    assert names(re.search(r"\['Standards',\[(.*?)\]", groups).group(1)) == ['Ecken', 'Elfmeter', 'Freistöße', 'Weite Einwürfe']
    assert names(re.search(r"\['Mental',\[(.*?)\]", groups).group(1))[:3] == ['Aggressivität', 'Antizipation', 'Einsatzfreude']
    assert names(re.search(r"\['Athletik',\[(.*?)\]", groups).group(1)) == [
        'Antritt', 'Ausdauer', 'Balance', 'Beweglichkeit', 'Grundfitness', 'Kraft', 'Schnelligkeit', 'Sprunghöhe']
    gk = re.search(r"const GK_GROUP=\['Torhüter',\[(.*?)\]", HTML).group(1)
    assert names(gk)[:3] == ['Abschlag', 'Abwurf', 'Ballannahme'] and names(gk)[-1] == 'Strafraumkontrolle'
    assert "const GK_TECH=['Technik',['Pen','Fre','Tec']]" in HTML
