"""Side identity: scenarios name their sides, results carry the names,
and battery targets state their scenario and address sides by name."""
import json

import pytest

from core.lattice import Battle
from core.scenarios import SCN_BATTLE
from core.scenarios.sides import (
    DEFAULT_SIDES, other_side, side_index, side_names, side_stats, winner_name,
    won, wins,
)
from core.scenarios.tutorial_skirmish import tutorial_skirmish
from battery import runner
from battery.runner import EntryRecord, load_entries, load_entry_records
from battery.targets import TARGETS

EXPECTED_SIDES = {
    'agincourt': ('English', 'French'),
    'agincourt_marched': ('English', 'French'),
    'hastings': ('English', 'Norman'),
    'hastings_drilled': ('English', 'Norman'),
    'hastings_p1': ('English', 'Norman'),
    'hastings_p2': ('English', 'Norman'),
    'isandlwana_line': ('British', 'Zulu'),
    'isandlwana_square': ('British', 'Zulu'),
    'escalade_fresh': ('Garrison', 'Assault'),
    'escalade_starved': ('Garrison', 'Assault'),
    'breach_fresh': ('Garrison', 'Assault'),
    'breach_starved': ('Garrison', 'Assault'),
    'carrhae': ('Roman', 'Parthian'),
    'sphacteria': ('Spartan', 'Athenian'),
    'cannae_216bc': ('Roman', 'Carthaginian'),
    'cannae_kill_mago': ('Roman', 'Carthaginian'),
}


def test_every_battle_scenario_names_both_sides():
    assert set(EXPECTED_SIDES) == set(SCN_BATTLE)
    for name, (side0, side1) in EXPECTED_SIDES.items():
        assert SCN_BATTLE[name]()['sides'] == {0: side0, 1: side1}, name
    assert tutorial_skirmish()['sides'] == {0: 'English', 1: 'French'}


def test_every_cohort_has_a_label():
    scenarios = [fn() for fn in SCN_BATTLE.values()] + [tutorial_skirmish()]
    for scn in scenarios:
        for c in scn['cohorts']:
            assert isinstance(c.get('label'), str) and c['label'], c


def test_wall_holder_is_the_garrison():
    """In the assault scenarios the side that holds the wall is named Garrison."""
    scn = SCN_BATTLE['escalade_fresh']()
    assert scn['sides'][scn['wall'][2]] == 'Garrison'


def test_result_carries_sides_and_winner():
    r = Battle(SCN_BATTLE['agincourt'](), 0).run()
    assert r['sides'] == {0: 'English', 1: 'French'}
    assert r['win'] in (0, 1, -1)
    assert r['winner'] == (r['sides'][r['win']] if r['win'] in (0, 1) else None)
    assert side_stats(r, 'English') is r['s'][0]
    assert side_stats(r, 'French') is r['s'][1]
    json.dumps(r, default=str)   # still serialisable


def test_result_defaults_when_scenario_has_no_sides():
    scn = SCN_BATTLE['agincourt']()
    del scn['sides']
    r = Battle(scn, 0).run()
    assert r['sides'] == DEFAULT_SIDES
    assert r['winner'] in ('side 0', 'side 1', None)


def test_side_helpers_on_plain_dicts():
    eng = dict(win=0, winner='English', sides={0: 'English', 1: 'French'},
               s={0: {'dead': 1}, 1: {'dead': 9}})
    fr = dict(eng, win=1, winner='French')
    draw = dict(eng, win=-1, winner=None)
    results = [eng, eng, fr, draw]
    assert wins(results, 'English') == 2
    assert wins(results, 'French') == 1
    assert won(eng, 'English') and not won(draw, 'English')
    assert side_index(eng, 'French') == 1
    assert other_side(eng, 'English') == 'French'
    assert side_stats(fr, 'French') == {'dead': 9}
    assert side_names({}) == DEFAULT_SIDES
    # A result without `winner` falls back to `win` + `sides`.
    assert winner_name({'win': 1, 'sides': {0: 'A', 1: 'B'}}) == 'B'
    assert winner_name({'win': -1}) is None


def test_unknown_side_name_raises():
    r = dict(win=0, winner='English', sides={0: 'English', 1: 'French'}, s={0: {}, 1: {}})
    with pytest.raises(KeyError):
        wins([r], 'Englsih')
    with pytest.raises(KeyError):
        side_stats(r, 'Norman')


# ---- targets state their scenario ----

def test_every_target_names_a_known_scenario():
    known = runner.known_scenarios()
    for key, spec in TARGETS.items():
        assert spec.get('scenario') in known, f"{key}: unknown scenario {spec.get('scenario')!r}"
        assert runner._resolve_scenario(key) == spec['scenario']


def test_assault_and_counterfactual_targets_resolve_to_their_variant():
    assert runner._resolve_scenario('assault.escalade_vs_fresh_repulsed') == 'escalade_fresh'
    assert runner._resolve_scenario('assault.breach_vs_starved_carried') == 'breach_starved'
    assert runner._resolve_scenario('harfleur_siege.duration_days') == 'harfleur'
    assert runner._resolve_scenario('cannae_216bc.kill_mago_roman_win') == 'cannae_kill_mago'


# ---- entries as named records ----

def test_entry_records_match_positional_rows():
    rows, records = load_entries(), load_entry_records()
    assert set(rows) == set(records) and records
    for key, row in rows.items():
        rec = records[key]
        assert isinstance(rec, EntryRecord)
        assert [rec.expect, rec.grade, rec.note, rec.actual, rec.passed] == row
        assert rec.source.name.endswith('.json')


def test_entry_records_reject_malformed_row(tmp_path):
    (tmp_path / 'bad.json').write_text(json.dumps({'x.y': [[0, 1], 'A']}))
    with pytest.raises(ValueError, match='x.y'):
        load_entry_records(tmp_path)
    assert load_entry_records(tmp_path / 'missing') == {}


# ---- chronicle vantage ----

def _battle_trace(event):
    return {'events': [(event, 900.0, {}, 'battle')],
            'deaths': [{'phase': 'battle', 'cause': 'melee'}]}


def test_chronicle_break_checks_route_through_narrator_side():
    from tools import chronicle
    assert (chronicle.NARRATOR_SIDE, chronicle.ENEMY_SIDE) == (0, 1)
    ours = chronicle._battle_lines(_battle_trace("side0_broke"))
    theirs = chronicle._battle_lines(_battle_trace("side1_broke"))
    assert 'our own line gave way' in ours[-1].prose
    assert ours[-1].citation == 'side0_broke@900'
    assert 'the enemy broke' in theirs[-1].prose
    assert theirs[-1].citation == 'side1_broke@900'
