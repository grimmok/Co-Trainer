"""Eingeübte Taktik (im Spiel „Taktische Effektivität“) aus dem Spielstand.

Jeder Spieler führt je Bereich eine Liste „Einstellung -> Vertrautheit“ (0–10000). Welche Einstellungen gerade gelten,
steht im Satz der Mannschaft in tactics_man, ebenso die elf Startspieler und ihre Rollencodes. Das Mittel der Startelf
ergibt die acht Anzeigen des Spiels (Osijek, 17.12.2026: Reihenfolge und Farbstufen aller acht Anzeigen passen).

Der Satz folgt der zuletzt gespielten Taktik. Das sind reine Trainingsstände, keine versteckten Attribute.
"""
import re
import struct

# Reihenfolge der sechs Listen im Spielerdatensatz (und der sechs Einstellungen im Mannschaftssatz).
# Belegt mit Osijek3/4 (18.12.): Pressinglinie und Pressingauslösung geändert -> Einstellungen 1 und 2 neu,
# Passspiel geändert -> Einstellung 4 neu; Osijek5: nur Geduld geändert -> Einstellung 6 neu (Chancen kreieren);
# Osijek6: nur Pressingfalle geändert -> Einstellung 3 neu. Spielaufbau bleibt für 5.
# Farben und Segmente der Anzeige im Spiel folgen nicht dem Mittel; sie taugen nicht zum Zuordnen.
LISTS = ('linie', 'intens', 'falle', 'pass', 'aufbau', 'chancen')
KEYS = ('fmb', 'pass', 'aufbau', 'chancen', 'fob', 'linie', 'intens', 'falle')      # Reihenfolge der Oberfläche
UNSURE = ()                         # Gruppen, deren Listen vertauscht sein könnten (seit Osijek6 keine)
FULL = 10000
MIN_PLAYERS = 8                     # so viele der elf Startspieler müssen lesbar sein

_TEAM = (rb'\x00.{4}\x03..((?:\x05..){11})\x03..((?:\x05..){11})'    # Rollencodes mit / gegen den Ball
         rb'(.{104}).{26}.{4}.{12}.{5}(.{6})')                       # 26 Spielerverweise, …, sechs Einstellungen


def team_state(t):
    """Startelf (Spielerindizes), Rollencodes und geltende Einstellungen der ersten Mannschaft oder None."""
    if len(t) < 23:
        return None
    m = re.search(re.escape(bytes(t[19:23])) + _TEAM, t, re.S)
    if not m:
        return None
    ip, oop = ([struct.unpack_from('<H', g, 1 + 3 * i)[0] for i in range(11)] for g in m.group(1, 2))
    refs = struct.unpack_from('<11I', m.group(3))
    if 0 in refs or 0xffffffff in refs:
        return None
    return dict(lineup=[r - 1 for r in refs], codes=list(zip(ip, oop)), options=tuple(m.group(4)))


def _lists(rec, at):
    """Sechs Listen ab at: Anzahl u32, dann Anzahl × (Einstellung u8, Wert u32)."""
    out = []
    for _ in LISTS:
        if at + 4 > len(rec):
            return None
        n = struct.unpack_from('<I', rec, at)[0]
        if not 1 <= n <= 20 or at + 4 + 5 * n > len(rec):
            return None
        items = [struct.unpack_from('<BI', rec, at + 4 + 5 * i) for i in range(n)]
        if any(o > 20 or not 1 <= v <= FULL for o, v in items):
            return None
        out.append(dict(items))
        at += 4 + 5 * n
    return out


def _formations(rec, end):
    """Liste direkt vor den sechs Listen: Anzahl u32, dann je 19 Byte 05, Rollencode u16, 12 Byte, Wert u32."""
    for n in range(0, 41):
        at = end - 19 * n - 4
        if at < 0:
            break
        if struct.unpack_from('<I', rec, at)[0] == n and all(rec[at + 4 + 19 * i] == 5 for i in range(n)):
            return [(struct.unpack_from('<H', rec, at + 5 + 19 * i)[0], struct.unpack_from('<I', rec, at + 19 + 19 * i)[0])
                    for i in range(n)]
    return None


def player_values(rec, codes, options):
    """Vertrautheit eines Spielers mit den geltenden Einstellungen: Bereich -> 0–10000; None, wenn nicht lesbar."""
    for at in range(4, len(rec) - 30):
        if rec[at + 1] or rec[at + 2] or rec[at + 3] or not 1 <= rec[at] <= 20:
            continue
        lists = _lists(rec, at)
        forms = _formations(rec, at) if lists else None
        if forms is None:
            continue
        out = {key: lst.get(opt, 0) for key, lst, opt in zip(LISTS, lists, options)}
        for key, code in zip(('fmb', 'fob'), codes):
            out[key] = max((v for c, v in forms if c == code and v <= FULL), default=0)
        return out
    return None


def segments(percent):
    """Gefüllte Segmente der Anzeige im Spiel (von 10). Näherung: eine Gerade durch die acht Werte von Osijek
    (12–38 %); darüber ist sie nur hochgerechnet. Gegenstück in der Oberfläche: famSegments in taktik.js."""
    return max(0, min(10, int(2.785 + 0.0722 * percent)))


def team_mean(values):
    """Mittel der Startelf je Bereich in Prozent (eine Nachkommastelle) oder None."""
    values = [v for v in values if v]
    if len(values) < MIN_PLAYERS:
        return None
    out = {k: round(sum(v[k] for v in values) * 100 / FULL / len(values), 1) for k in KEYS}
    for group in UNSURE:                                      # lieber nichts als vertauscht
        if len({segments(out[k]) for k in group}) > 1:
            out.update(dict.fromkeys(group))
    return out
