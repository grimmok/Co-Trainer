import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const Q = createRequire(import.meta.url)('../../cotrainer/ui/suche.js');

const P = [
  {id: 1, n: 'Luka Jelenić', club: 'NK Osijek', lg: 'First League', nat: 'CRO', nat_name: 'Kroatien', vis: true},
  {id: 2, n: 'Đorđe Petrović', club: 'FK Partizan', lg: 'Superliga', nat: 'SRB', nat_name: 'Serbien', vis: true},
  {id: 3, n: 'Marko Osijek', club: 'HNK Rijeka', lg: 'First League', nat: 'CRO', nat_name: 'Kroatien', vis: true},
  {id: 4, n: 'Jens Müller', club: null, lg: null, nat: 'GER', nat_name: 'Deutschland', vis: false},
  {id: 5, n: 'Søren Łukasz', club: 'Brøndby IF', lg: 'Superliga', nat: 'DEN', nat_name: 'Dänemark', vis: true, out: true},
];
const ids = (q, o = {}) => Q.searchPool(P, q, {visibleOnly: false, allowOut: true, ...o}).map(p => p.id);

test('leere Suche findet nichts', () => {
  assert.deepEqual(ids(''), []);
  assert.deepEqual(ids('   '), []);
});
test('Groß- und Kleinschreibung und Akzente spielen keine Rolle', () => {
  assert.deepEqual(ids('jelenic'), [1]);
  assert.deepEqual(ids('JELENIĆ'), [1]);
  assert.deepEqual(ids('muller'), [4]);
});
test('Buchstaben ohne Zerlegung (Đ, ø, ł) werden wie ihr Grundbuchstabe gesucht', () => {
  assert.deepEqual(ids('djordje'), []);           // keine erfundene Umschrift
  assert.deepEqual(ids('dorde'), [2]);
  assert.deepEqual(ids('soren lukasz'), [5]);
  assert.deepEqual(ids('brondby'), [5]);
});
test('sucht in Name, Verein, Liga und Nation', () => {
  assert.deepEqual(ids('partizan'), [2]);
  assert.deepEqual(ids('superliga').sort(), [2, 5]);
  assert.deepEqual(ids('serbien'), [2]);
  assert.deepEqual(ids('SRB'), [2]);
});
test('mehrere Wörter müssen alle passen, auch über Felder hinweg', () => {
  assert.deepEqual(ids('kroatien rijeka'), [3]);
  assert.deepEqual(ids('kroatien partizan'), []);
});
test('vereinslose Spieler findet man mit „vereinslos“', () => {
  assert.deepEqual(ids('vereinslos'), [4]);
});
test('Treffer im Namen stehen vor Treffern bei Verein oder Liga', () => {
  assert.deepEqual(ids('osijek'), [3, 1]);
});
test('Spoilerschutz: bei „Aus“ nur sichtbare Spieler, außerhalb des Scoutinggebiets nur wenn eingeschaltet', () => {
  assert.deepEqual(ids('muller', {visibleOnly: true}), []);
  assert.deepEqual(ids('soren', {allowOut: false}), []);
  assert.deepEqual(ids('soren', {allowOut: true}), [5]);
});
test('unpackPool: gepackten Pool auspacken, ein schon ausgepackter bleibt, wie er ist', () => {
  const pk = {fmt: 1, keys: ['id', 'club', 'pos', 'a', 'out'], akeys: ['Pas', 'Tck'], opt: ['out'], table: ['club'],
    codes: ['pos', 'a'], strs: ['NK Osijek'], rows: [[7, 0, 'AT', 'LC', null], [8, null, [0, 21], {Pas: 25}, true]]};
  assert.deepEqual(Q.unpackPool(pk), [
    {id: 7, club: 'NK Osijek', pos: [1, 20], a: {Pas: 12, Tck: 3}},
    {id: 8, club: null, pos: [0, 21], a: {Pas: 25}, out: true}]);
  const plain = [{id: 1}];
  assert.equal(Q.unpackPool(plain), plain);
});
test('ein Spieler, der genau so heißt wie gesucht, steht ganz oben', () => {
  const R = [{id: 1, n: 'Adrián Riquelme', vis: true}, {id: 2, n: 'Antonio Riquelme', vis: true},
    {id: 3, n: 'Riquelme', club: 'CR Vasco da Gama', vis: true}, {id: 4, n: 'Juan Román', club: 'Riquelme FC', vis: true}];
  assert.deepEqual(Q.searchPool(R, 'riquelme').map(p => p.id), [3, 1, 2, 4]);
  assert.deepEqual(Q.searchPool(R, 'RIQUELME ').map(p => p.id), [3, 1, 2, 4]);
});
