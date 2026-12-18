"""Kompakte Übergabe des Transferpools an die Oberfläche (Python packt, suche.js packt aus)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from cotrainer import packing

ROOT = Path(__file__).resolve().parent.parent
AK = {'Pas': 12, 'Tck': 20, 'Fin': 1}


def player(i, **kw):
    p = dict(id=i, n=f'Spieler {i}', age=20 + i, pos=[1, 20, 15], a=dict(AK), club='NK Osijek', lg='First League',
             wage=1000 * i, end='2027-06-30', pot='Kann sich zu einem guten Zweitliga-Spieler entwickeln',
             lvl='solide', val=5000, will=40, rel='stärker', nat='CRO', nat_name='Kroatien',
             weaker_league=False, near_league=True, vis=True)
    p.update(kw)
    return p


POOL = [
    player(1),
    player(2, club='', lg=None, wage=None, end=None, vis=False),                 # vereinslos, Werte fehlen
    player(3, out=True, club='HNK Rijeka'),                                        # außerhalb des Scoutinggebiets
    player(4, a={'Pas': 25, 'Tck': 3, 'Fin': 4}, pos=[0, 21, 3]),                  # außerhalb 0–20: bleibt wie es ist
    player(5, a={'Pas': 7}),                                                       # unvollständig: bleibt wie es ist
]


def test_pack_uses_tables_and_short_codes():
    pk = packing.pack_pool([player(1), player(2)])
    assert pk['strs'].count('NK Osijek') == 1 and 'club' in pk['table']
    row = pk['rows'][0]
    assert any(isinstance(v, str) and len(v) == 3 for v in row)                   # Attribute als Zeichenkette
    big = [player(i) for i in range(200)]
    assert len(json.dumps(packing.pack_pool(big))) < len(json.dumps(big)) / 2


def test_pack_of_an_empty_pool():
    assert packing.pack_pool([])['rows'] == []


@pytest.mark.skipif(shutil.which('node') is None, reason='Node.js fehlt')
def test_unpack_in_the_interface_restores_the_pool_exactly():
    script = ("const S=require('./cotrainer/ui/suche.js');let s='';process.stdin.on('data',d=>s+=d);"
              "process.stdin.on('end',()=>process.stdout.write(JSON.stringify(S.unpackPool(JSON.parse(s)))));")
    r = subprocess.run(['node', '-e', script], cwd=ROOT, input=json.dumps(packing.pack_pool(POOL), ensure_ascii=False),
                       capture_output=True, text=True, encoding='utf-8')
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == POOL
