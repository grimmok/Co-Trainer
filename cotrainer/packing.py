"""Kompakte Übergabe des Transferpools an die Oberfläche.

Mit allen Spielern des Scoutinggebiets (weltweit rund 140 000) wäre die Liste aus Wörterbüchern über 130 MB groß;
die Übergabe ins Programmfenster dauert dann über zehn Sekunden. Gepackt: Feldnamen einmal, wiederkehrende Texte
(Verein, Liga, Potenzialtext …) als Nummer in einer Tabelle, Positionen und Attribute (Werte 0–20) als kurze
Zeichenkette (Wert + 64 als Zeichen). Die Oberfläche packt mit SUCHE.unpackPool (suche.js) wieder aus.
Gepackt wird erst nach guard.assert_public, am Inhalt ändert sich nichts.
"""
TABLE = ('club', 'lg', 'pot', 'lvl', 'rel', 'nat', 'nat_name', 'end')
CODES = ('pos', 'a')


def _code(values):
    """Werte 0–20 als Zeichenkette, sonst None (dann bleibt der Wert, wie er ist)."""
    if all(type(v) is int and 0 <= v <= 20 for v in values):
        return ''.join(chr(64 + v) for v in values)
    return None


def pack_pool(pool):
    keys, akeys = [], []
    for p in pool:
        keys += [k for k in p if k not in keys]
        akeys += [k for k in (p.get('a') if isinstance(p.get('a'), dict) else {}) if k not in akeys]
    opt = [k for k in keys if any(k not in p for p in pool)]
    table = [k for k in keys if k in TABLE and all(isinstance(p.get(k), (str, type(None))) for p in pool)]
    codes = [k for k in keys if k in CODES
             and all(isinstance(p.get(k), dict if k == 'a' else list) or p.get(k) is None for p in pool)]
    strs, index, rows = [], {}, []
    for p in pool:
        row = []
        for k in keys:
            v = p.get(k)
            if v is not None and k in table:
                if v not in index:
                    index[v] = len(strs)
                    strs.append(v)
                v = index[v]
            elif v is not None and k in codes:
                if k == 'a':
                    c = _code([v[a] for a in akeys]) if set(v) == set(akeys) else None
                else:
                    c = _code(v)
                v = v if c is None else c
            row.append(v)
        rows.append(row)
    return dict(fmt=1, keys=keys, akeys=akeys, opt=opt, table=table, codes=codes, strs=strs, rows=rows)
