# CLAUDE.md — MARCHLAND Build Guide

## What this is

A historical battle and campaign simulation played in the terminal. The player commands an army through one campaign season: muster, siege, march, battle, patron audit, winter court. The thesis is that history is hard to predict and easy to explain. Every outcome replays from (inputs, seed, version), every death has a cause in the trace, and chronicles are sources with sympathies.

`BIBLE.md` is the specification. `README.md` describes the systems. This file is the build guide.

## Current state (December 2026)

- Milestones M0–M6 and the M7 mechanics (convergent-horn pursuit, meaning layer, sentiment drift, scene-based turns) are built and tested.
- The CLI is the only client. The tutorial, the 1415 chain demo and the Harfleur season all play to the winter court.
- `core/officer.py` is a design spike. Its behaviors are battery-verified in isolation, and nothing in the simulation calls it yet.
- The design addenda, the pre-port reference code (`code/`), the JSON baselines (`results/`), the lab notebooks and the Ren'Py client were removed in the December 2026 cleanup. They are in git history at commit `cc8fa5c`.
- No stranger has played the game yet. That playtest is the next milestone (see "Next").

## The 10 Laws (non-negotiable)

1. **No essences.** No per-people quality coefficient anywhere. Class A constants are identical for every human. The receipts grep enforces this.
2. **Receipts.** Every number that differs between forces answers the question "what in-world action changes it?" (Classes: A=bodies · B=technology · C=campaign state · D=institutions · E=trained capacities)
3. **Chance proposes; structure disposes.** Events sample from mechanistic hazards; propagation is structural.
4. **Hard to predict, easy to explain.** Every casualty has a causal trace. Every battle replays from (inputs, seed) within the pinned runtime (`numpy==2.4.6`, same CPU architecture). Cross-architecture bit-identity is not guaranteed.
5. **Casualties live in the pursuit.** Pre-break deaths of about 10% or less is a battery target.
6. **You command; you do not pilot.** Orders travel at rider speed; units appraise them.
7. **No eye without a body.** Camera knowledge equals seat knowledge.
8. **Calibrate once, freeze, then test.** Constants tuned on one scenario are frozen across all.
9. **Battle is by consent or by trap.** Most combat is 30–300 men; pitched battle is rare.
10. **History is inside the model.** Chronicles are sources; belief DBs diverge from truth; the trace is the only omniscient object.

Violating any of these is a spec break.

## Repository layout

```
BIBLE.md         the specification
core/            headless sim library; imports nothing from clients/
  lattice.py       BP-Lattice battle resolver
  siege.py         siege clock
  march.py         march model
  army.py          the army as one force; the only agent-to-men conversions
  chain.py         one army through siege → march → battle
  trace.py         event log and death certificates
  stations.py      command stations and order latency
  commission.py    commission generator
  belief_db.py     patron and player belief databases
  missions.py      mission taxonomy and objective predicates
  meaning.py       institution-of-meaning layer
  sentiment.py     sentiment drift field
  officer.py       officer model (spike; no callers in the sim)
  quantity.py      graded quantities
  constants.py     frozen constants with class labels
  scenarios/       battle scenario data; each battle names its `sides` and labels its cohorts
                   (sides.py reads results by side name)
  cultures/        culture data (doctrine, station prices, career frame)
battery/         validation runner and CI gate
  entries/         one JSON file per battery entry
  targets.py       graded targets [range, grade A/B/C, note]
  runner.py, ci.py
data/calibration.json   targets the precision grep checks
clients/cli/     the game: main.py, season.py, tutorial.py, table.py,
                 inspect.py, help.py, covenant.py
tools/           receipts_grep.py, precision_grep.py, ensemble.py,
                 chronicle.py, sensitivity.py
tests/           pytest suite
```

## Commands

```bash
python -m clients.cli tutorial                        # 20-minute escort mission
python -m clients.cli 1415 --seeds 12                 # chain demo with chronicle
python -m clients.cli season --culture harfleur_1415  # full season

make test             # pytest suite, about 5 minutes
make battery          # graded battery, about 4 minutes; exits 1 on any grade-A miss
make receipts-check   # no quality coefficients in scenario or culture data
make precision-check  # no grade-A casualty targets; sourced surfaces
make sensitivity      # class-A perturbation report; never a gate
```

Run all four checks before pushing. CI runs them on Python 3.12 with `numpy==2.4.6`, plus an off-pin numpy leg that is allowed to fail.

## Rules for changing the sim

- **Class A constants are frozen.** They live in `core/constants.py` with a class label in each docstring. Changing one requires a battery run and a note in the commit message.
- **Golden hashes.** `tests/test_reproducibility.py` pins the seed-0 trace hashes. If an RNG call is reordered or numpy changes, the hash flips. Re-bless only on purpose, using the commands in that file, and say why in the commit.
- **Battery targets are ranges with grades.** Grade A failures block. Grade B and C misses are findings: record them, do not tune them away.
- **New scenarios ship with a battery entry** in `battery/entries/`.
- **No numpy or sim objects leave `core/`.** Clients consume plain dicts and the trace.
- **Documentation sync.** A change to a Law, a frozen constant, the reproducibility envelope or a named mechanism requires a matching `README.md` or `BIBLE.md` edit in the same commit.
- **One army.** The culture file deals the army; `core/army.py` and `core/chain.py` carry it through every phase. Do not hardcode a headcount in a client or set a marching side's cohort sizes by hand.
- **Read battle results by side name.** Use `result['winner']` and the helpers in `core/scenarios/sides.py`; do not compare `win` to 0 or 1 outside the resolver.
- **Two belief stores.** `SeasonState.patron_beliefs` holds what dispatches told the patron and feeds the audit. `commander_beliefs` holds what the player knows and feeds the Table. Never write a sighting into the patron's store.
- **Order of operations.** The siege comes before the march and the march before the battle; `season.py` refuses an order whose predecessor is unsettled, and no operation runs past the season deadline.
- **Player-facing prose never prints internal identifiers.** Map labels such as `place_taken` to prose (see `objective_prose` in `core/missions.py` and `career['standing']` in the culture files).

## Dependency stack

```
Python 3.12.*   golden hashes are blessed under 3.12
numpy==2.4.6    exact pin for reproducible Generator streams (NEP 19)
rich~=15.0      rendering only
pytest, hypothesis
```

## Open ledger

Grade-B findings the battery prints as warnings:

- Isandlwana line `defender_dead_frac`: about 40% against a target of 50–90%. The pursuit model underdrives the kill share.
- Assault `breach_vs_starved_carried`: 5 of 12. The starved garrison is not weak enough.
- Sphacteria `spartan_dead_frac`: at the low end of the range.
- Cannae `kill_mago_roman_win`: the counterfactual needs a fighting withdrawal wired into the lattice.
- Harfleur `storm_launched`: 13% against "rare". Flagged, not tuned.

Game-side gaps:

- The 1415 chain lands Curry's 11,300 and fields about 6,300 to 6,750 at Agincourt, between Barker's 6,000 and Curry's 8,700. The gap from Curry is the siege model's unfit share, about 27% against the roughly 12% his records give (1,330 invalided, 36 dead).
- Siege and march losses fall on cohorts in proportion to strength; no phase tracks losses per cohort.
- The tutorial escort is 2,000 men, which is large for an escort. It is sized to what the skirmish scenario fights.
- A season offers about four decisions (quarter policy, siege tactic, march pace, engage or withdraw).
- At any station the commander learns a finished operation's full result at once; only what he sees for himself differs by station.
- A season in which nothing is done still ends at neutral standing.
- `core/officer.py` is not wired into battles, so subordinates never refuse, misread or exploit.
- `clients/cli/season.py` is over 1,000 lines and holds orders, audit and court in one module.

## Next

1. Put the tutorial and one season in front of three to five strangers, using the three tests in `PLAYTEST.md`. Record what they say before changing mechanics.
2. Delay the army's report to the commander by his station's distance, so the Table differs by where he stands.
3. Wire the officer model into one battle and show each refusal or misreading with its cause on screen.

A graphical client and a Rust port wait until the text game holds a stranger's attention.
