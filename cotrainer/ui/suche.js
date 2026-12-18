// Suche in den Transfervorschlägen, ohne DOM: Name, Verein, Liga und Nation der Spieler im Transferpool.
(function (root) {
  // Buchstaben, die Unicode nicht in Grundbuchstabe + Akzent zerlegt
  const EXTRA = {'ß': 'ss', 'æ': 'ae', 'ð': 'd', 'ø': 'o', 'đ': 'd', 'ı': 'i', 'ł': 'l', 'ə': 'e', 'œ': 'oe', 'þ': 'th'};
  const norm = s => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[ßæðøđıłəœþ]/g, c => EXTRA[c]);
  const words = q => norm(q).split(/\s+/).filter(Boolean);

  /* Treffer: jedes Wort steckt in Name, Verein, Liga oder Nation. Rang 0 = Name genau wie gesucht,
     1 = alle Wörter im Namen, 2 = sonst.
     visibleOnly: nur Spieler, die man im Spiel ohne Scouting sieht (Informationsstufe „Aus“).
     allowOut: auch Spieler außerhalb des Scoutinggebiets. */
  function searchPool(pool, q, {visibleOnly = false, allowOut = false} = {}) {
    const ws = words(q), whole = ws.join(' ');
    if (!ws.length) return [];
    const hits = [];
    for (const p of pool) {
      if (visibleOnly && !p.vis) continue;
      if (p.out && !allowOut) continue;
      const name = norm(p.n);
      const all = [name, norm(p.club || 'vereinslos'), norm(p.lg), norm(p.nat), norm(p.nat_name)].join(' ');
      if (!ws.every(w => all.includes(w))) continue;
      hits.push({p, rank: name === whole ? 0 : ws.every(w => name.includes(w)) ? 1 : 2, name});
    }
    hits.sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name, 'de'));
    return hits.map(h => h.p);
  }

  /* Gepackten Transferpool (cotrainer/packing.py) auspacken; ein schon ausgepackter (Liste) bleibt, wie er ist.
     table: Nummer in strs; codes: Zeichenkette, je Zeichen ein Wert (Zeichencode − 64), bei „a“ in der Reihenfolge
     akeys; andere Werte bleiben, wie sie sind. Felder aus opt fehlen, wenn sie leer sind. */
  function unpackPool(pk) {
    if (Array.isArray(pk) || !pk) return pk;
    const T = new Set(pk.table), C = new Set(pk.codes), O = new Set(pk.opt), strs = pk.strs, akeys = pk.akeys;
    const dec = s => Array.from(s, c => c.charCodeAt(0) - 64);
    return pk.rows.map(r => {
      const p = {};
      pk.keys.forEach((k, i) => {
        let v = r[i];
        if (v == null) { if (O.has(k)) return; v = null; }
        else if (T.has(k)) v = strs[v];
        else if (C.has(k) && typeof v === 'string') {
          const d = dec(v);
          v = k === 'a' ? Object.fromEntries(akeys.map((a, j) => [a, d[j]])) : d;
        }
        p[k] = v;
      });
      return p;
    });
  }

  const api = {norm, searchPool, unpackPool};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SUCHE = api;
})(this);
