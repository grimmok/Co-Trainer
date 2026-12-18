import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const T = createRequire(import.meta.url)('../../cotrainer/ui/taktik.js');

const ROLES = {cb:{name:'Innenverteidiger',ph:'both',pos:['DC'],key:['Mar','Tck','Pos']},
  bpcb:{name:'Spielaufbauender IV',ph:'ip',pos:['DC'],key:['Pas','Vis','Dec']},
  pcm:{name:'Pressing-Achter',ph:'oop',pos:['MC'],key:['Wor','Sta','Tck']},
  cm:{name:'Zentraler Mittelfeldspieler',ph:'both',pos:['MC'],key:['Pas','Dec','Wor']}};
const pl = (id, a) => ({id, n:'S'+id, a});
const all = v => Object.fromEntries(['OtB','Tea','Dec','Ant','Pas','Vis','Tec','Fir','Cmp','Dri','Fla','Pos','Cnt','Pac','Acc','Wor','Sta','Agg','Tck'].map(k=>[k,v]));

test('AREAS hat die acht FM27-Bereiche in fester Reihenfolge', () => {
  assert.deepEqual(T.AREAS.map(x=>x.name), ['Formation mit Ball','Passstil','Spielaufbau','Chancen kreieren',
    'Formation ohne Ball','Pressinglinie','Pressingintensität','Pressingfalle']);
});
test('Schwellen: 13 gut, 11 mittel, darunter schwach', () => {
  const lu = v => [{i:0,pos:'MC',ip:'cm',oop:'pcm',player:pl(1,all(v))}];
  const band = (v,k) => T.areaRatings(lu(v), ROLES).find(x=>x.key===k).band;
  assert.equal(band(13,'intens'),'gut'); assert.equal(band(11,'intens'),'mittel'); assert.equal(band(10.9,'intens'),'schwach');
});
test('Rollen-Schlüsselattribute zählen doppelt', () => {
  // pcm (oop) hat Wor und Sta als key: (2*20 + 2*20 + 5 + 5) / 6 = 15
  const a = {...all(5), Wor:20, Sta:20};
  const r = T.areaRatings([{i:0,pos:'MC',ip:'cm',oop:'pcm',player:pl(1,a)}], ROLES).find(x=>x.key==='intens');
  assert.equal(r.avg, 15);
});
test('Verursacher: Plätze unter 11, aufsteigend, höchstens drei, mit schwachen Attributen', () => {
  const lu = [[1,8],[2,9],[3,10],[4,7],[5,15]].map(([id,v],i)=>({i,pos:'DC',ip:'cb',oop:'cb',player:pl(id,all(v))}));
  const r = T.areaRatings(lu, ROLES).find(x=>x.key==='linie');
  assert.deepEqual(r.causers.map(c=>c.id), [4,1,2]);
  assert.deepEqual(r.causers[0].weak.map(x=>x[0]).sort(), ['Acc','Ant','Pac','Pos']);
  assert.equal(r.causers[0].pos, 'DC'); assert.equal(r.causers[0].role, 'Innenverteidiger'); assert.equal(r.causers[0].i, 3);
});
test('Leere Plätze zählen nicht; ohne besetzten Platz ist der Bereich nicht bewertbar', () => {
  const r = T.areaRatings([{i:0,pos:'GK',ip:'cb',oop:'cb',player:null}], ROLES);
  assert.ok(r.every(x => x.band === null && x.avg === null && x.causers.length === 0));
});
test('Unbekannte Rollen-ID: alle Gewichte 1, kein Fehler', () => {
  const r = T.areaRatings([{i:0,pos:'MC',ip:'gibtsnicht',oop:'gibtsnicht',player:pl(1,all(12))}], ROLES);
  assert.equal(r.find(x=>x.key==='intens').avg, 12);
});
test('Attribute ohne Wert zählen nicht', () => {
  const r = T.areaRatings([{i:0,pos:'MC',ip:'cm',oop:'pcm',player:pl(1,{Wor:14,Sta:14})}], ROLES);
  assert.equal(r.find(x=>x.key==='intens').avg, 14);
});

test('helpFor schlägt eine besser passende Rolle derselben Phase vor', () => {
  const R2 = {...ROLES, scm:{name:'Abschirmender Achter',ph:'oop',pos:['MC'],key:['Pos','Dec','Mar']}};
  const a = {...all(8), Pos:16, Dec:16, Mar:16};
  const slot = {i:0,pos:'MC',ip:'cm',oop:'pcm'};
  const area = T.areaRatings([{...slot,player:pl(1,a)}], R2).find(x=>x.key==='intens');
  const h = T.helpFor(area, area.causers[0], pl(1,a), slot, R2, {Wor:'Laufbereitschaft'});
  assert.deepEqual(h.map(x=>x.kind), ['rolle','training','transfer']);
  assert.equal(h[0].role, 'scm');
  assert.equal(h[0].text, 'Rolle „Abschirmender Achter“ statt „Pressing-Achter“ – passt besser zu seinen Stärken');
});
test('helpFor ohne bessere Rolle: nur Training und Transfer', () => {
  const slot = {i:0,pos:'MC',ip:'cm',oop:'pcm'};
  const area = T.areaRatings([{...slot,player:pl(1,all(8))}], ROLES).find(x=>x.key==='intens');
  const h = T.helpFor(area, area.causers[0], pl(1,all(8)), slot, ROLES);
  assert.deepEqual(h.map(x=>x.kind), ['training','transfer']);
  assert.match(h[0].text, /^Trainingseinheit „Pressingintensität“ einplanen; individueller Trainingsfokus auf /);
});
test('coachHints: schwacher Bereich plus schwache Bewertung', () => {
  const rated = [{key:'intens',name:'Pressingintensität',band:'schwach',coach:['Fitness','Defensive']},
                 {key:'pass',name:'Passstil',band:'gut',coach:['Ballbesitz']}];
  const h = T.coachHints({Fitness:'Schlecht',Defensive:'Gut',Ballbesitz:'Sehr schlecht'}, rated);
  assert.deepEqual(h, ['„Pressingintensität“ ist schwach, und deine Trainerbewertung Fitness ist „Schlecht“ – einen Co-Trainer mit Stärke in Fitness diese Einheit leiten lassen.']);
  assert.deepEqual(T.coachHints({}, rated), []);
});
test('LEADERSHIP: 9 Trainings- und 6 Mentalkarten, Grenzen 3 und 2', () => {
  assert.equal(T.LEADERSHIP.training.length, 9); assert.equal(T.LEADERSHIP.mental.length, 6);
  assert.deepEqual(T.LEAD_MAX, {training:3, mental:2});
  assert.equal(T.LEADERSHIP.training.find(c=>c.key==='defensiv').tendency, 'Spielt soliden Defensivfußball');
});
test('cleanLead: unbekannte und überzählige Karten fallen weg', () => {
  assert.deepEqual(T.cleanLead(undefined), {training:[], mental:[]});
  assert.deepEqual(T.cleanLead({training:['offensive','gibtsnicht','offensive','entwickler','energisch','taktiker'], mental:['gut','belastbar','diszipliniert']}),
    {training:['offensive','entwickler','energisch'], mental:['gut','belastbar']});
});
test('leadHints: Konflikt, Passung, Alter', () => {
  const sel = t => ({training:t, mental:[]});
  assert.deepEqual(T.leadHints(sel(['defensiv']), {family:'possession',styleKey:'vertical_tikitaka',avgAge:25}).map(x=>x.kind), ['konflikt']);
  assert.deepEqual(T.leadHints(sel(['offensive']), {family:'counter',styleKey:'counter',avgAge:25}).map(x=>x.kind), ['konflikt']);
  const y = T.leadHints(sel(['entwickler']), {family:'possession',styleKey:'tikitaka',avgAge:28.44});
  assert.equal(y[0].text, 'Deine Startelf ist im Schnitt 28,4 Jahre alt – mehr junge Spieler einbauen passt zu deinem Ruf.');
  assert.deepEqual(T.leadHints(sel([]), {family:'pressing',styleKey:'gegenpress',avgAge:30}), []);
});

// ---- Korrekturrunde ----
const R = (key, avg, n, band) => ({key, name:key, avg, band: band === undefined ? (avg === null ? null : avg >= 13 ? 'gut' : avg >= 11 ? 'mittel' : 'schwach') : band,
  causers: Array.from({length:n}, (_, i) => ({i, id:i})), coach:['Fitness']});
test('focusAreas: alles schwach, alle mit Verursachern drin, aufsteigend', () => {
  const r = [R('a',9.5,2), R('b',8.0,1), R('c',10.0,3)];
  assert.deepEqual(T.focusAreas(r), ['b','a','c']);
});
test('focusAreas: Ravenna-ähnlich, nur Bereiche mit Verursachern und avg <= Mittel - 0,3', () => {
  const r = [R('a',11.4,2), R('b',11.6,1), R('c',12.2,1), R('d',12.0,0), R('e',12.2,0), R('f',12.2,0), R('g',12.0,0), R('h',12.2,0)];
  assert.deepEqual(T.focusAreas(r), ['a','b']);
});
test('focusAreas: Bereich ohne Verursacher nie drin, auch wenn tief', () => {
  const r = [R('a',11.0,0), R('b',13.0,1), R('c',13.5,1)];
  assert.deepEqual(T.focusAreas(r), []);
});
test('focusAreas: Bereiche ohne avg werden ignoriert', () => {
  const r = [R('a',null,0), R('b',11.0,1), R('c',12.5,1)];
  assert.deepEqual(T.focusAreas(r), ['b']);
  assert.deepEqual(T.focusAreas([]), []);
});
test('coachHints mit focusKeys: Baustelle statt schwach', () => {
  const rated = [{key:'intens',name:'Pressingintensität',band:'mittel',coach:['Fitness','Defensive']}];
  assert.deepEqual(T.coachHints({Fitness:'Schlecht'}, rated), []);
  assert.deepEqual(T.coachHints({Fitness:'Schlecht'}, rated, ['intens']),
    ['„Pressingintensität“ ist eine Baustelle, und deine Trainerbewertung Fitness ist „Schlecht“ – einen Co-Trainer mit Stärke in Fitness diese Einheit leiten lassen.']);
  assert.deepEqual(T.coachHints({Fitness:'Schlecht'}, rated, []), []);
});
test('tacticCoachGaps: nur Schlecht und Sehr schlecht in den Bereichen des Spielstils', () => {
  assert.deepEqual(T.tacticCoachGaps({Fitness:'Schlecht', Defensive:'Gut', Taktik:'Durchschnitt'}, 'pressing'), [['Fitness','Schlecht']]);
  assert.deepEqual(T.tacticCoachGaps({}, 'pressing'), []);
  assert.deepEqual(T.tacticCoachGaps({Athletik:'Sehr schlecht'}, 'direct'), [['Fitness','Sehr schlecht']]);
  assert.deepEqual(T.tacticCoachGaps({Fitness:'Schlecht'}, 'gibtsnicht'), []);
});
test('cleanLead robust gegen Nicht-Arrays', () => {
  assert.deepEqual(T.cleanLead({training:5, mental:{}}), {training:[], mental:[]});
  assert.deepEqual(T.cleanLead('x'), {training:[], mental:[]});
  assert.deepEqual(T.cleanLead(null), {training:[], mental:[]});
});
test('areaRatings: ip-Bereiche nutzen die ip-Rolle, auch wenn oop anders ist', () => {
  const a = {...all(8), Pas:20, Vis:20, Dec:20};
  const r = T.areaRatings([{i:0,pos:'DC',ip:'bpcb',oop:'cb',player:pl(1,a)}], ROLES).find(x=>x.key==='pass');
  // Pas,Vis doppelt (bpcb): (40+40+8+8)/6 = 16
  assert.equal(r.avg, 16);
});
test('areaRatings: oop-Bereiche nutzen die Position gegen den Ball', () => {
  const lu = [{i:0,pos:'MC',op:'DM',ip:'cm',oop:'pcm',player:pl(1,all(8))}];
  const r = T.areaRatings(lu, ROLES);
  const linie = r.find(x=>x.key==='linie');
  assert.equal(linie.causers.length, 1); assert.equal(linie.causers[0].pos, 'DM');
  // ip-Bereich Chancen kreieren zählt MC über die normale Position
  assert.equal(r.find(x=>x.key==='chancen').causers[0].pos, 'MC');
  // ohne op bleibt pos maßgeblich: MC ist nicht in der Pressinglinie
  const r2 = T.areaRatings([{i:0,pos:'MC',ip:'cm',oop:'pcm',player:pl(1,all(8))}], ROLES);
  assert.equal(r2.find(x=>x.key==='linie').causers.length, 0);
});
test('helpFor: oop-Rollenkandidaten nach der Position gegen den Ball', () => {
  const R2 = {...ROLES, dm:{name:'Sechser',ph:'oop',pos:['DM'],key:['Pos','Dec','Mar']}};
  const a = {...all(8), Pos:16, Dec:16, Mar:16};
  const slot = {i:0,pos:'MC',op:'DM',ip:'cm',oop:'pcm'};
  const area = T.areaRatings([{...slot,player:pl(1,a)}], R2).find(x=>x.key==='linie');
  const h = T.helpFor(area, area.causers[0], pl(1,a), slot, R2);
  assert.equal(h[0].kind, 'rolle'); assert.equal(h[0].role, 'dm');
});

// ---- Zurückgestellte Randfälle aus Teil 3 ----
test('helpFor: Rolle erst ab 1,0 besser; andere Phase und andere Position zählen nicht', () => {
  const slot = {i:0,pos:'MC',ip:'cm',oop:'pcm'};
  // pcm: Wor,Sta,Tck = 10 → 10; Kandidat scm: Pos,Dec,Mar = 10,9 → knapp unter +1
  const R2 = {...ROLES, scm:{name:'Abschirmender Achter',ph:'oop',pos:['MC'],key:['Pos','Dec','Mar']}};
  const a = {...all(10), Pos:10.9, Dec:10.9, Mar:10.9};
  const area = T.areaRatings([{...slot,player:pl(1,all(8))}], R2).find(x=>x.key==='intens');
  assert.deepEqual(T.helpFor(area, area.causers[0], pl(1,a), slot, R2).map(x=>x.kind), ['training','transfer']);
  const b = {...a, Pos:11, Dec:11, Mar:11};
  assert.equal(T.helpFor(area, area.causers[0], pl(1,b), slot, R2)[0].role, 'scm');
  // ip-Rolle und Rolle für eine andere Position sind keine Kandidaten für einen oop-Bereich am MC
  const R3 = {...ROLES, ipx:{name:'X',ph:'ip',pos:['MC'],key:['Pos']}, dcx:{name:'Y',ph:'oop',pos:['DC'],key:['Pos']}};
  const c = {...all(8), Pos:20};
  assert.deepEqual(T.helpFor(area, area.causers[0], pl(1,c), slot, R3).map(x=>x.kind), ['training','transfer']);
});
test('helpFor: Trainingsfokus auf das schwächste Attribut, auch ohne Verursacher-Liste', () => {
  const slot = {i:0,pos:'MC',ip:'cm',oop:'pcm'};
  const p = pl(1, {...all(12), Acc:6, Agg:9});
  const area = T.areaRatings([{...slot,player:p}], ROLES).find(x=>x.key==='intens');
  const names = {Acc:'Antritt', Agg:'Aggressivität'};
  assert.match(T.helpFor(area, area.causers[0], p, slot, ROLES, names)[0].text, /Trainingsfokus auf Antritt$/);
  assert.match(T.helpFor(area, null, p, slot, ROLES, names)[0].text, /Trainingsfokus auf Antritt$/);
  assert.match(T.helpFor(area, {weak:[]}, pl(2,{}), slot, ROLES)[0].text, /Trainingsfokus auf Wor$/);   // ohne Werte: erstes Bereichsattribut
});
test('helpFor: unbekannte aktuelle Rolle – kein Rollenvorschlag, kein Fehler', () => {
  const slot = {i:0,pos:'MC',ip:'cm',oop:'gibtsnicht'};
  const p = pl(1, {...all(8), Wor:16, Sta:16, Tck:16});
  const area = T.areaRatings([{...slot,player:p}], ROLES).find(x=>x.key==='intens');
  assert.deepEqual(T.helpFor(area, area.causers[0], p, slot, ROLES).map(x=>x.kind), ['training','transfer']);   // ohne aktuelle Rolle fehlt der Vergleichswert
});
test('leadHints: alle Regeln, Mentalkarten zählen nicht für Trainingsregeln', () => {
  const kinds = (t, ctx) => T.leadHints({training:t, mental:[]}, {avgAge:25, ...ctx}).map(x=>x.kind);
  assert.deepEqual(kinds(['defensiv'], {family:'pressing'}), ['konflikt']);
  assert.deepEqual(kinds(['defensiv'], {family:'counter'}), []);
  for (const f of ['possession','pressing','wide']) assert.deepEqual(kinds(['offensive'], {family:f}), ['passt']);
  assert.deepEqual(kinds(['offensive'], {family:'direct'}), []);
  assert.deepEqual(kinds(['energisch'], {family:'possession',styleKey:'tikitaka'}), ['konflikt']);
  assert.deepEqual(kinds(['energisch'], {family:'possession',styleKey:'vertical_tikitaka'}), ['passt']);
  for (const f of ['pressing','counter','direct']) assert.deepEqual(kinds(['energisch'], {family:f}), ['passt']);
  assert.deepEqual(kinds(['laptop'], {family:'counter'}), ['konflikt']);
  assert.deepEqual(kinds(['laptop'], {family:'possession'}), []);
  assert.deepEqual(kinds(['pragmatiker'], {styleKey:'tikitaka'}), ['konflikt']);
  assert.deepEqual(kinds(['taktiker'], {}), ['passt']);
  // „Geheimtraining“ ist im Spiel „Press Avoidance“ (Organisation hinter dem Ball), kein Einüben mehrerer Taktiken
  assert.doesNotMatch(T.leadHints({training:['taktiker'], mental:[]}, {avgAge:25})[0].text, /Geheimtraining/);
  assert.deepEqual(kinds(['entwickler'], {avgAge:27}), []);              // erst über 27
  assert.deepEqual(T.leadHints({training:[], mental:['gut','belastbar']}, {family:'pressing',styleKey:'gegenpress',avgAge:30}), []);
  assert.deepEqual(T.leadHints({training:['defensiv']}, null), []);       // ohne Kontext kein Fehler
  // mehrere Karten: Reihenfolge der Regeln, nicht der Auswahl
  assert.deepEqual(kinds(['taktiker','defensiv','energisch'], {family:'pressing'}), ['konflikt','passt','passt']);
});
test('trainingWeak: Pressing-Baustellen nur bei Pressing-Stil, Reihenfolge wie focusKeys', () => {
  const rated = T.AREAS.map(a => ({key:a.key, name:a.name, phase:a.phase}));
  const fk = ['intens','pass','falle','fob'];
  const on = T.trainingWeak(rated, fk, true), off = T.trainingWeak(rated, fk, false);
  assert.deepEqual(on.pull.map(a=>a.key), fk); assert.deepEqual(on.skip, []);
  assert.deepEqual(off.pull.map(a=>a.key), ['pass','fob']);
  assert.deepEqual(off.skip.map(a=>a.name), ['Pressingintensität','Pressingfalle']);
  assert.deepEqual(T.trainingWeak(rated, [], false), {pull:[], skip:[]});
  assert.deepEqual(T.trainingWeak(undefined, ['gibtsnicht'], true), {pull:[], skip:[]});
});
test('sessionOrder: Feedback vor Baustellen vor Grundliste, Baustellen außerhalb der Liste kommen dazu', () => {
  const base = ['Formation ohne Ball','Defensivblock','Defensive Positionierung','Pressinglinie'];
  const A = k => T.AREAS.find(a=>a.key===k);
  // Baustellen schwächste zuerst: Pressinglinie (in der Liste) vor Pressingfalle (neu); ip-Baustelle zählt hier nicht
  const pull = [A('linie'), A('falle'), A('pass')];
  assert.deepEqual(T.sessionOrder(base, pull, 'oop', []),
    ['Pressinglinie','Pressingfalle','Formation ohne Ball','Defensivblock','Defensive Positionierung']);
  assert.deepEqual(T.sessionOrder(base, pull, 'oop', ['Defensivblock']),
    ['Defensivblock','Pressinglinie','Pressingfalle','Formation ohne Ball','Defensive Positionierung']);
  // ohne Baustellen und Feedback bleibt die Grundliste unverändert
  assert.deepEqual(T.sessionOrder(base, [], 'oop'), base);
  const ip = ['Passstil','Spielaufbau','Formation mit Ball','Chancen kreieren'];
  assert.deepEqual(T.sessionOrder(ip, [A('aufbau'), A('pass')], 'ip', []), ['Spielaufbau','Passstil','Formation mit Ball','Chancen kreieren']);
});

test('helpFor: Positionen gegen den Ball können von denen mit Ball abweichen (opos)', () => {
  const R2 = {cm:ROLES.cm, am:{name:'Offensiver Mittelfeldspieler',ph:'both',pos:['AMC','MC'],opos:['AMC'],key:['Fla']}};
  const area = k => T.AREAS.find(x => x.key === k), p = pl(1, {...all(5), Fla:20});
  const kinds = k => T.helpFor(area(k), {weak:[]}, p, {pos:'MC',op:'MC',ip:'cm',oop:'cm'}, R2, {}).map(h => h.kind);
  assert.ok(kinds('chancen').includes('rolle'));
  assert.ok(!kinds('intens').includes('rolle'));
});

test('Geldbeträge werden wie im Spiel abgeschnitten, nicht gerundet (Screenshots Osijek 17.12.)', async () => {
  const { readFileSync } = await import('node:fs');
  const html = readFileSync(new URL('../../cotrainer/ui/index.html', import.meta.url), 'utf-8');
  const src = html.match(/function money\(v\)\{.*\}/)[0];
  const money = new Function('nf', src + ';return money;')(new Intl.NumberFormat('de-DE'));
  assert.equal(money(499998), '499K €');
  assert.equal(money(45680 * 52), '2,37 Mio. €');
  assert.equal(money(2620000), '2,62 Mio. €');
  assert.equal(money(1150000), '1,15 Mio. €');
  assert.equal(money(-499998), '-499K €');
  assert.equal(money(416), '416 €');
  assert.equal(money(null), '–');
});

test('famSegments: Füllstand wie die Anzeige im Spiel (Screenshot Osijek 17.12.)', () => {
  const soll = [[38.1, 5], [30.6, 4], [29.2, 4], [17.3, 4], [17.0, 4], [16.1, 3], [15.5, 3], [12.5, 3], [100, 10]];
  for (const [v, n] of soll) assert.equal(T.famSegments(v), n);
  assert.equal(T.famSegments(null), null);
});

test('famFocus: nur die Bereiche mit dem kürzesten Balken im Spiel, unter dem Schnitt, höchstens drei', () => {
  // Osijek: 3 Segmente bei Passstil, Pressinglinie, Pressingfalle; 4 bei Spielaufbau und Pressingintensität
  const fam = {fmb:38.1, pass:15.5, aufbau:17.0, chancen:29.2, fob:30.6, linie:12.5, intens:17.3, falle:16.1};
  assert.deepEqual(T.famFocus(fam).map(a => a.name), ['Pressinglinie', 'Passstil', 'Pressingfalle']);
  assert.deepEqual(T.famFocus({...fam, linie:null, falle:null}).map(a => a.key), ['pass']);
  // vier Bereiche gleich kurz: die drei am wenigsten eingeübten
  assert.deepEqual(T.famFocus({...fam, aufbau:14, intens:13}).map(a => a.key), ['linie', 'intens', 'aufbau']);
  assert.deepEqual(T.famFocus(undefined), []);
  // alles gleich gut oder schon fast voll eingeübt: nichts vorziehen
  assert.deepEqual(T.famFocus(Object.fromEntries(T.AREAS.map(a => [a.key, 40]))), []);
  assert.deepEqual(T.famFocus(Object.fromEntries(T.AREAS.map((a, i) => [a.key, 88 + i]))), []);
});

test('trainingPull: schwächste Baustelle zuerst, dann wenig Eingeübtes, dann die übrigen Baustellen, ohne Doppelte', () => {
  const A = k => T.AREAS.find(x => x.key === k);
  assert.deepEqual(T.trainingPull([A('linie'), A('pass')], [A('fob'), A('pass'), A('chancen')]).map(a => a.key), ['fob', 'linie', 'pass', 'chancen']);
  assert.deepEqual(T.trainingPull([A('linie'), A('pass')], [A('pass'), A('chancen')]).map(a => a.key), ['pass', 'linie', 'chancen']);
  assert.deepEqual(T.trainingPull([A('linie')], []).map(a => a.key), ['linie']);
  assert.deepEqual(T.trainingPull([], [A('chancen')]).map(a => a.key), ['chancen']);
});

test('pressingStyle: die Pressinglinie der gelesenen Taktik zählt vor dem Spielstil', () => {
  const tc = {style: 'wide', instructions_oop: {Pressinglinie: 'Hohes Pressing'}};
  assert.equal(T.pressingStyle(tc, 'wide', 'wide'), true);
  assert.equal(T.pressingStyle({style: 'gegenpress', instructions_oop: {Pressinglinie: 'Mittlerer Block'}}, 'gegenpress', 'pressing'), false);
  // anderer Stil im Programm gewählt oder nichts gelesen: der Stil entscheidet
  assert.equal(T.pressingStyle(tc, 'counter', 'counter'), false);
  assert.equal(T.pressingStyle({}, 'gegenpress', 'pressing'), true);
  assert.equal(T.pressingStyle({}, 'vertical_tikitaka', 'possession'), true);
});

test('planWindow: aktuelle Spielwoche und die sieben folgenden', () => {
  const plan = Array.from({length: 20}, (_, i) => [new Date(Date.UTC(2026, 5, 1 + 7 * i)).toISOString().slice(0, 10), 'W' + i]);
  const w = T.planWindow(plan, '2026-07-08');          // Mi in der Woche ab Mo 06.07. (Index 5)
  assert.equal(w.start, 5); assert.equal(w.total, 20);
  assert.deepEqual(w.rows.map(r => r[1]), ['W5', 'W6', 'W7', 'W8', 'W9', 'W10', 'W11', 'W12']);
  assert.equal(w.current, true);
});
test('planWindow: Plan beginnt erst später oder ist fast vorbei', () => {
  const plan = [['2026-08-03', 'A'], ['2026-08-10', 'B'], ['2026-08-17', 'C']];
  const fut = T.planWindow(plan, '2026-07-06');
  assert.equal(fut.start, 0); assert.equal(fut.current, false); assert.equal(fut.rows.length, 3);
  const end = T.planWindow(plan, '2026-08-12');
  assert.deepEqual(end.rows.map(r => r[1]), ['B', 'C']); assert.equal(end.current, true);
  const past = T.planWindow(plan, '2026-12-01');   // Plan längst vorbei: letzte Woche, nicht „aktuell“
  assert.deepEqual(past.rows.map(r => r[1]), ['C']); assert.equal(past.current, false);
  assert.equal(T.planWindow([], '2026-07-06').rows.length, 0);
});
test('planWindow: andere Länge', () => {
  const plan = Array.from({length: 10}, (_, i) => [new Date(Date.UTC(2026, 5, 1 + 7 * i)).toISOString().slice(0, 10), 'W' + i]);
  assert.equal(T.planWindow(plan, '2026-06-01', 4).rows.length, 4);
});

test('twoWeeks: Woche B = Woche A, die übrigen Einheiten ersetzen an ihrem Platz die mit dem geringsten Vorrang', () => {
  assert.deepEqual(T.twoWeeks(['a', 'b', 'c', 'd'], 3), [['a', 'b', 'c'], ['a', 'b', 'd']]);
  assert.deepEqual(T.twoWeeks(['a', 'b', 'c', 'd', 'e'], 3), [['a', 'b', 'c'], ['a', 'e', 'd']]);
  assert.deepEqual(T.twoWeeks(['a', 'b', 'c'], 3), [['a', 'b', 'c'], ['a', 'b', 'c']]);
  assert.deepEqual(T.twoWeeks(['a', 'b', 'c', 'd'], 4), [['a', 'b', 'c', 'd'], ['a', 'b', 'c', 'd']]);
  // Feedback und schwächste Baustelle (die ersten zwei) bleiben in beiden Wochen
  assert.deepEqual(T.twoWeeks(['f', 't', 'b', 'c', 'd', 'e'], 3, 2), [['f', 't', 'b'], ['f', 't', 'c']]);
  // nur vorgezogene Einheiten (Baustellen) kommen in Woche B dazu, keine aus der Grundliste
  assert.deepEqual(T.twoWeeks(['t', 'l', 'f', 'block', 'pos'], 3, 3, k => false), [['t', 'l', 'f'], ['t', 'l', 'f']]);
  assert.deepEqual(T.twoWeeks(['t', 'x', 'y', 'base', 'bau'], 3, 1, k => k === 'bau'), [['t', 'x', 'y'], ['t', 'x', 'bau']]);
});
test('cycleStart: der Montag, ab dem der Vier-Wochen-Plan gilt', () => {
  assert.equal(T.cycleStart('2026-07-06'), '2026-07-06');   // Montag: diese Woche
  assert.equal(T.cycleStart('2026-07-08'), '2026-07-13');   // Mittwoch: nächste Woche
  assert.equal(T.cycleStart('2026-07-12'), '2026-07-13');   // Sonntag
  assert.equal(T.cycleStart('2026-12-28'), '2026-12-28');
  assert.equal(T.cycleStart('2026-12-31'), '2027-01-04');
});

/* Nur die acht Einheiten aus „Taktisches Verständnis“ steigern im Spiel die Vertrautheit (Screenshots 18.12.2026);
   Spielvorbereitung (Ballvortrag, Defensivblock …) wirkt nur aufs nächste Spiel. */
test('tacticSessions: Taktikplätze nur mit Einheiten aus „Taktisches Verständnis“', () => {
  const tv = T.AREAS.map(a => a.name);
  for (const fam of ['possession', 'counter', 'pressing', 'wide', 'direct', 'standard'])
    for (const pressing of [true, false]) {
      const s = T.tacticSessions(fam, pressing);
      for (const ph of ['ip', 'oop']) {
        assert.equal(s[ph].length, 4, fam + ph);
        assert.equal(new Set(s[ph]).size, 4, fam + ph);
        for (const k of s[ph]) assert.ok(tv.includes(k), fam + ' ' + k);
        for (const k of s[ph]) assert.equal(T.AREAS.find(a => a.name === k).phase, ph, k);
      }
    }
  assert.ok(T.tacticSessions('counter', false).ip.includes('Passstil'));
  assert.deepEqual(T.tacticSessions('possession', false).ip, ['Passstil', 'Spielaufbau', 'Formation mit Ball', 'Chancen kreieren']);
  assert.deepEqual(T.tacticSessions('possession', true).oop, ['Pressinglinie', 'Pressingintensität', 'Formation ohne Ball', 'Pressingfalle']);
  assert.equal(T.tacticSessions('counter', false).oop[0], 'Formation ohne Ball');
});
test('FE_GROUPS: Attribut-Schwerpunkte der Mannschaftseinheiten wie im Spiel (für alle Feldspieler)', () => {
  assert.deepEqual(T.FE_GROUPS, {
    'Ballbesitzarbeit': ['Pas', 'Fir', 'Vis'],
    'Angriffsspiel mit Ball': ['Fin', 'OtB', 'Fla'],
    'Defensivarbeit mit Ball': ['Tck', 'Mar', 'Pos'],
  });
});
test('midweekWeek: Plan C für Wochen mit Spiel am Mittwoch, Taktik nur auf Plätzen, die das Spiel nicht überschreibt', () => {
  const I = ['i0', 'i1', 'i2', 'i3'], O = ['o0', 'o1', 'o2'], w = T.midweekWeek(I, O), s = w.map(d => d[1]);
  assert.equal(w.length, 7); assert.ok(s.every(d => d.length === 3));
  assert.deepEqual(s[2], ['Pause', 'Spiel', 'Pause']); assert.deepEqual(s[5], ['Pause', 'Spiel', 'Pause']);
  assert.deepEqual(s[3].slice(0, 2), ['Erholung', 'Pause']);          // setzt das Spiel nach einem Mittwochsspiel selbst
  const tac = s.flat().filter(k => /^[io]\d$/.test(k));
  assert.deepEqual(tac.sort(), ['i0', 'i1', 'i2', 'o0', 'o1']);       // die wichtigsten je Phase, keine doppelt
  assert.ok(s[1].includes('i0') && s[1].includes('o0'));               // die wichtigsten am Dienstag
  const sv = s.flat().filter(k => ['Geheimtraining', 'Ecken'].includes(k));
  assert.deepEqual(sv.sort(), ['Ecken', 'Geheimtraining']);           // Spielvorbereitung je höchstens einmal pro Woche
});
