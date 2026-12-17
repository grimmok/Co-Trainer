// Suche in den Transfervorschlägen, ohne DOM: Name, Verein, Liga und Nation der Spieler im Transferpool.
(function (root) {
  // Buchstaben, die Unicode nicht in Grundbuchstabe + Akzent zerlegt
  const EXTRA = {'ß': 'ss', 'æ': 'ae', 'ð': 'd', 'ø': 'o', 'đ': 'd', 'ı': 'i', 'ł': 'l', 'ə': 'e', 'œ': 'oe', 'þ': 'th'};
  const norm = s => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[ßæðøđıłəœþ]/g, c => EXTRA[c]);
  const words = q => norm(q).split(/\s+/).filter(Boolean);

  /* Treffer: jedes Wort steckt in Name, Verein, Liga oder Nation. Rang 0 = alle Wörter im Namen, 1 = sonst.
     visibleOnly: nur Spieler, die man im Spiel ohne Scouting sieht (Informationsstufe „Aus“).
     allowOut: auch Spieler außerhalb des Scoutinggebiets. */
  function searchPool(pool, q, {visibleOnly = false, allowOut = false} = {}) {
    const ws = words(q);
    if (!ws.length) return [];
    const hits = [];
    for (const p of pool) {
      if (visibleOnly && !p.vis) continue;
      if (p.out && !allowOut) continue;
      const name = norm(p.n);
      const all = [name, norm(p.club || 'vereinslos'), norm(p.lg), norm(p.nat), norm(p.nat_name)].join(' ');
      if (!ws.every(w => all.includes(w))) continue;
      hits.push({p, rank: ws.every(w => name.includes(w)) ? 0 : 1, name});
    }
    hits.sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name, 'de'));
    return hits.map(h => h.p);
  }

  const api = {norm, searchPool};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.SUCHE = api;
})(this);
