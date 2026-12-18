"""Wochenpläne als FM27-Plandateien (.fmf) für den Ordner schedules (Training → Übersicht → „Eigene Pläne“).

Das ist die einzige Stelle, an der Kaderkompass etwas für das Spiel schreibt: nur Dateien „Kaderkompass A/B/C.fmf“
im Ordner schedules, nie den Spielstand. Aufbau wie die vom Spiel exportierten Pläne (HANDOFF Punkt 35):
Kopf 02 01 'afe.', Datensätze ab Byte 26 = u32 16, u32 16, Schlüssel, IV, AES-128-CTR über einen zstd-Rahmen;
dahinter der Fuß 02 01 'fmf.' und ein zstd-Inhaltsverzeichnis. Der Schlüssel steht in der Datei.
"""
import glob
import os
import struct

import zstandard

CODES = {
    'Passstil': 0, 'Spielaufbau': 1, 'Chancen kreieren': 2, 'Formation mit Ball': 3, 'Pressinglinie': 4,
    'Pressingintensität': 5, 'Pressingfalle': 6, 'Formation ohne Ball': 7,
    'Geheimtraining': 100, 'Ballvortrag': 101, 'Letztes Drittel': 102, 'Defensivblock': 103,
    'Defensive Positionierung': 104, 'Aktives Verteidigen': 105, 'Ecken': 106, 'Freistöße': 107, 'Elfmeter': 108,
    'Individuelle Entwicklung': 200, 'Angriffsspiel mit Ball': 201, 'Defensivarbeit mit Ball': 202,
    'Ballbesitzarbeit': 203,
    'Pause': 300, 'Erholung': 301, 'Leichtes Konditionstraining': 302, 'Kondition': 303,
    'Hartes Konditionstraining': 304,
    'Teamgeist': 400, 'Soziales Engagement': 401, 'Spiel': 500,
}
NAMES = {v: k for k, v in CODES.items()}
PLAN_NAMES = ('Kaderkompass A', 'Kaderkompass B', 'Kaderkompass C')
DESCRIPTIONS = {
    'Kaderkompass A': 'Wochenplan A aus Kaderkompass.',
    'Kaderkompass B': 'Wochenplan B aus Kaderkompass, im Wechsel mit A.',
    'Kaderkompass C': 'Wochenplan C aus Kaderkompass, für Wochen mit Spiel am Mittwoch.',
}
CREATOR = 'Kaderkompass'

# Feste Teile wie in den vom Spiel exportierten Plänen (Bedeutung unbekannt, in allen Plänen gleich).
_TSC_HEAD = b'\x03\x01cst.\x03\x00\x05\x01\x00\x00\x00\x01'
_TSC_TAIL = bytes(8)
_AOM_HEAD = b'\x03\x01moa.\x04\x00'
_AOM_TAIL = bytes.fromhex('02000100 02ab3ed9 05010010 010b2275 ef0b2ccd 4dac')
_NO_TIME = -62135596800                 # 1.1.0001, so stehen beide Zeiten in den Plänen des Spiels


# ------------------------------------------------------------ AES-128 (nur Verschlüsseln, für CTR genügt das)
def _xt(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1


def _sbox():
    box, p, q = [0] * 256, 1, 1
    while True:                         # p durchläuft die Gruppe, q = p⁻¹ in GF(2⁸)
        p ^= _xt(p)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        r = q ^ ((q << 1 | q >> 7) & 0xFF) ^ ((q << 2 | q >> 6) & 0xFF) ^ ((q << 3 | q >> 5) & 0xFF) ^ ((q << 4 | q >> 4) & 0xFF)
        box[p] = r ^ 0x63
        if p == 1:
            break
    box[0] = 0x63
    return box


_S = _sbox()


def _round_keys(key):
    w, rcon = list(key), 1
    for i in range(16, 176, 4):
        t = w[i - 4:i]
        if i % 16 == 0:
            t = [_S[t[1]] ^ rcon, _S[t[2]], _S[t[3]], _S[t[0]]]
            rcon = _xt(rcon)
        w += [w[i - 16 + j] ^ t[j] for j in range(4)]
    return [w[r:r + 16] for r in range(0, 176, 16)]


def _encrypt(keys, block):
    s = [b ^ k for b, k in zip(block, keys[0])]
    for r in range(1, 11):
        s = [_S[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]                     # Zeilen verschieben
        if r < 10:
            m = []
            for c in range(0, 16, 4):
                a = s[c:c + 4]; t = a[0] ^ a[1] ^ a[2] ^ a[3]
                m += [a[i] ^ t ^ _xt(a[i] ^ a[(i + 1) % 4]) for i in range(4)]
            s = m
        s = [b ^ k for b, k in zip(s, keys[r])]
    return bytes(s)


def aes_block(key, block):
    return _encrypt(_round_keys(key), block)


def aes_ctr(key, iv, data):
    """AES-128-CTR; der ganze 16-Byte-Block zählt hoch (big endian). Ver- und Entschlüsseln sind dasselbe."""
    keys, ctr, out = _round_keys(key), int.from_bytes(iv, 'big'), bytearray()
    for i in range(0, len(data), 16):
        ks = _encrypt(keys, ((ctr + i // 16) % (1 << 128)).to_bytes(16, 'big'))
        out += bytes(a ^ b for a, b in zip(data[i:i + 16], ks))
    return bytes(out)


# ------------------------------------------------------------ Inhalt
def _str(s):
    b = s.encode('utf-8')
    return struct.pack('<I', len(b)) + b


def tsc_bytes(days, description):
    """Wochenplan: 7 Tage Mo–So mit je drei Einheiten (E1–E3), danach die Beschreibung."""
    if len(days) != 7 or any(len(d) != 3 for d in days):
        raise ValueError('Ein Wochenplan hat 7 Tage mit je 3 Einheiten.')
    unknown = [k for d in days for k in d if k not in CODES]
    if unknown:
        raise ValueError('Unbekannte Trainingseinheit: ' + unknown[0])
    body = b''.join(b'\x04' + struct.pack('<3H', *(CODES[k] for k in d)) + b'\x00' for d in days)
    return _TSC_HEAD + body + _str(description) + _TSC_TAIL


def aom_bytes(name, creator=CREATOR):
    return _AOM_HEAD + _str('SCHEDULE_TYPE_HANDLER') + _str(name) + bytes(10) + b'\xff' * 16 + _str(creator) + _AOM_TAIL


def _record(raw):
    key, iv = os.urandom(16), os.urandom(15) + b'\x00'                          # Zähler läuft nicht über
    return struct.pack('<II', 16, 16) + key + iv + aes_ctr(key, iv, zstandard.ZstdCompressor().compress(raw))


def _entry(name, ext, offset, stored, raw):
    return _str(name) + _str(ext) + struct.pack('<QQQqq', offset, stored, raw, _NO_TIME, _NO_TIME)


def plan_file(name, days):
    """Ganze .fmf-Datei: <Name>.tsc und _data/details.aom."""
    tsc, aom = tsc_bytes(days, DESCRIPTIONS.get(name, '')), aom_bytes(name)
    rec_aom, rec_tsc = _record(aom), _record(tsc)
    data = rec_aom + rec_tsc
    head = b'\x02\x01afe.\x08\x00\x00' + struct.pack('<QQ', len(data) + 17, 17) + b'\x03'
    manifest = (_str(name) + struct.pack('<I', 1) + _entry(name, '.tsc', len(rec_aom), len(rec_tsc), len(tsc))
                + struct.pack('<I', 1) + _str('_data') + struct.pack('<I', 1)
                + _entry('details', '.aom', 0, len(rec_aom), len(aom)) + struct.pack('<I', 0))
    return head + data + b'\x02\x01fmf.\x08\x00\x00' + zstandard.ZstdCompressor().compress(manifest)


# ------------------------------------------------------------ Ordner und Schreiben
def schedules_dir(saves_dir, docs=None):
    """Ordner schedules neben dem Spielstand-Ordner (…\\Football Manager 26\\schedules), sonst ein vorhandener unter
    Dokumente\\Sports Interactive. Neben dem Spielstand-Ordner wird er angelegt, wenn er fehlt; sonst None."""
    parent = os.path.dirname(os.path.normpath(saves_dir)) if saves_dir else ''
    if parent and os.path.basename(parent).startswith('Football Manager') and os.path.isdir(parent):
        path = os.path.join(parent, 'schedules')
        os.makedirs(path, exist_ok=True)
        return path
    docs = docs or os.path.join(os.path.expanduser('~'), 'Documents', 'Sports Interactive')
    found = sorted(glob.glob(os.path.join(docs, 'Football Manager*', 'schedules')), reverse=True)
    return found[0] if found else None


def export(folder, plans):
    """Schreibt die Pläne [{name, days}] als <name>.fmf; nur die Namen aus PLAN_NAMES. Erst alle bauen, dann über eine
    Zwischendatei ersetzen, damit nie eine halbe Datei liegen bleibt. Gibt die geschriebenen Pfade zurück."""
    built = []
    for p in plans:
        if p.get('name') not in PLAN_NAMES:
            raise ValueError('Unbekannter Planname.')
        built.append((os.path.join(folder, p['name'] + '.fmf'), plan_file(p['name'], p.get('days') or [])))
    for path, data in built:
        tmp = path + '.neu'
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, path)
    return [path for path, _ in built]
