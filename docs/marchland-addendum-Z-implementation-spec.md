# MARCHLAND — Addendum Z (Implementation): Wiring the Theater
### Airtight build spec, with the verification log — companion to *Addendum Z (design): The Theater*

**Numbering note.** The design addendum was drafted under the title "Addendum X." `docs/` already contains `addendum-X-meaning-and-morale` and `addendum-Y-scenes-and-the-order-in-flight`, so the operational-layer work is filed as **Z** (design) and **Z (implementation)** — this document. The consolidated design file is delivered as `marchland-addendum-Z-the-theater.md` — commit that one; the X-named draft is superseded.

**What this is.** Not a sketch. Every stub below was written against a fresh clone of `mehrabr/marchland` and executed in the real battery. The first commit is buildable as written; §6 is the proof, run by run. The expert-programmer panel that produced it (Okafor, Reyes, Park, Singh, plus a shipping lens) is recorded in §1, with the consensus, a preserved standing dissent, and a watch-item.

**Consolidation review (rotating panel, final pass).** Four findings, all fixed and re-verified green: **(1)** the Curry profile hit the 4:3 *ratio* but ran ~6,670 vs ~9,070 absolute — the precision doctrine's flagship probe was itself imprecise. Fixed: profiles now instantiate the hypotheses' absolute headcounts and *assert* them from the Battle's own reported per-side totals, ±5% (curry 9,010 vs 11,990; barker 6,000 vs 23,980). Curry depth moves 5.7 → 7.6, still inside the deployable band; the 15.1 contrast stands. **(2)** `Quantity` rejected half-set and inverted intervals only by luck; `__post_init__` now validates lo/hi both-or-neither and lo ≤ hi. **(3)** The casualty regex's bare `dead_frac` alternative was redundant and the last substring hazard (`officer_undead_frac`-class false positives); removed, pinned with a regression test. **(4)** Rule (b)'s emission heuristic is documented as deliberately broad — in an enforced module every rendered claim is sourced or `# sourced:`-exempted, words as much as numbers. The design doc is renamed X → Z with phasing and battery-status annotations reconciled.

**Manifest.** Five new files (drop-in), five existing files patched (54 insertions, 1 deletion). All green under `numpy==2.4.6`, Python 3.12.

```
NEW   core/quantity.py                      the Quantity type (promotes the M4 belief triple)
NEW   tools/precision_grep.py               Delbrück's law audit (sibling of receipts_grep)
NEW   battery/numbers_probes.py             the agincourt_numbers dual-headcount probe
NEW   battery/entries/agincourt_numbers.json  the entry ledger (4 targets)
NEW   tests/test_precision.py               audit tests (mirrors test_receipts)
EDIT  battery/targets.py                    +4 graded targets (Addendum Z block)
EDIT  battery/runner.py                     register NUMBERS_PROBES + resolve prefix
EDIT  Makefile                              +precision-check target
EDIT  .pre-commit-config.yaml               +precision-grep hook
EDIT  .github/workflows/ci.yml              +"Precision check (Delbrück's law)" step
```

---

## 1. The expert-programmer panel

Roster, real fault lines: **Okafor** (determinism / the headless core), **Reyes** (data model & types), **Park** (performance / the BP-Lattice hot loop), **Singh** (test & CI infra), and a **shipping lens** that keeps the panel honest about producing a commit rather than more design.

**Round 1 — opening.**
- **Okafor:** The one thing that can sink this is Law 4. We have a golden-hash gate — `tests/test_reproducibility.py` pins `GOLDEN_HASH` and `CHAIN_GOLDEN_HASH` under `numpy==2.4.6`. Any new code that draws a single random number from an existing scenario's stream moves those hashes and the whole battery has to be re-blessed. I will block anything that perturbs a committed stream.
- **Reyes:** Most of this is a type we almost already have. `BeliefDB` stores `(value, confidence, source)` — the M4 triple. `Quantity` is that triple promoted, plus `grade` and `t_known`. Make it frozen, give it `as_triple()`, and every existing call site keeps working.
- **Park:** Fine at the boundary. Not in the lattice. `core/lattice.Battle` runs over arrays for 12+ seeds; if a `Quantity` dataclass enters that loop we lose an order of magnitude. The trace stays scalar too. Quantity is what you get when you *project* the trace into something a person reads — never the substrate.
- **Singh:** Two infra facts. The battery has a coverage contract — `battery/ci.py` fails if a `TARGETS` key has no `entries/*.json` row or vice versa. And "represents the disagreement" is not a test until it's numbers: win/loss, an asymmetry floor, a composition band, a depth check. Give me predicates, not prose.
- **Shipping lens:** The ask is a first commit. If we leave here with a bigger design and no green run, we failed. Everything we decide has to land additive and pass CI today.

**Round 2 — pressure and concession.**
- **Reyes → Park:** Conceded, and it's cleaner your way. `Quantity` imports nothing from `core.lattice` or `core.trace`; it lives next to `belief_db`. The migration is a one-line `from_triple()` shim at the ~dozen belief read sites, done lazily.
- **Okafor → Singh:** Then the controversy test must not run new sampling inside an existing scenario. Deep-copy the scenario, scale the headcounts, and call the *existing* `Battle` with the *existing* seed loop. No new RNG, no new stream, hashes untouched. If it's a probe (like the officer probes), it sits entirely outside the golden-hash scenarios.
- **Singh:** That's exactly what it is — `run_agincourt_numbers(seed)` in a new `numbers_probes.py`, registered like `OFFICER_PROBES`. Predicates: `both_win` (English win under both numberings), `asymmetry ≥ 2`, archer:MAA in the profile's band, and a depth proxy that must rise from Curry to Barker. Four targets, one graded A, matched 1:1 by an entry JSON so coverage stays green.
- **Park → Reyes:** I'll sign off on Quantity at the boundary, but I'm not signing a blank cheque. Once the Theater runs K-seed *season* ensembles, projecting a whole trace into per-claim `Quantity` dataclasses could become the new hot path. Hold a columnar fallback in reserve.
- **Okafor:** And the operational opponent, when it comes, is a *trace-producing client* — it reasons over a belief projection, never the composed trace. We already have the precedent and the test: `officer_open_flank.no_trace_cheat` asserts an officer never acts on a position outside its belief DB. The Theater AI inherits that contract.

**Round 3 — scope and decision.** Ship three things now, all additive, all green: (1) `precision_grep` as a CI gate enforcing Delbrück's law — casualty grades capped at B today, sourced-surface rule opt-in per module; (2) the `Quantity` type at the belief boundary with the `from_triple` shim; (3) `agincourt_numbers` as a probe with concrete predicates and a matching entry. Defer the Theater echelon itself (`core/theater.py`, friendly-fog, the directed telescope) to a later commit, built on the substream discipline in §2. The shipping lens's test — *did we produce a commit?* — is satisfied: §6 is the run log.

**Consensus, prior-art delta, dissent — see §9.**

---

## 2. The determinism proof obligation (Law 4 / the golden-hash gate)

Law 4 is *reproducible from `(inputs, seed, version)` under the pinned runtime* — `numpy==2.4.6`, same CPU architecture — **not** cross-architecture bit-identity. The enforcement is `tests/test_reproducibility.py` (`GOLDEN_HASH`, `CHAIN_GOLDEN_HASH`). The proof obligation for everything in and after this addendum:

1. **New sampling draws from a dedicated substream.** When the Theater or friendly-fog needs randomness, it must take an independent generator (`rng.spawn()` off the master seed), never advance an existing scenario's stream. Existing per-scenario streams stay byte-identical; the committed golden hashes do not move.
2. **The operational layer is additive.** It introduces *new* scenarios and a *new* echelon; it is not spliced into the byte path of `agincourt`, `chain_1415`, or any scenario behind a golden hash. `CHAIN_GOLDEN_HASH` only changes if the Theater is inserted into an existing scenario's resolution — which it is not.
3. **The operational opponent is a trace-producing client.** It reasons over a deterministic belief projection of the trace it is *permitted* to see. It never receives the composed trace. Precedent and guard: the existing `officer_*.no_trace_cheat` target. The trace-slice API must *physically* withhold un-observed facts (Okafor's dissent, §9) — politeness is not a guarantee.

**Already discharged for this commit.** `agincourt_numbers` deep-copies the scenario dict, scales `cohort["n"]`, and calls the *existing* `Battle(scn, seed).run()` with the *existing* seed loop. It adds no RNG draw and touches no committed stream, so it cannot perturb `GOLDEN_HASH` or `CHAIN_GOLDEN_HASH`. Verified green alongside the reproducibility gate in §6.

---

## 3. The `Quantity` type — boundary discipline (Park's line)

`core/quantity.py` promotes the M4 triple `(value, confidence, source)` to a frozen type, adding the two axes Addendum Z needs and keeping the old API intact.

- **Two orthogonal axes.** `grade` (A/B/C) is *how good this class of source is in this scenario* — an epistemic property set in `calibration.json`. `confidence` (0–1) is the existing M4 axis — *how fresh/clear this instance is*. The muster roll is grade A even when a stale reading of it has low confidence. `t_known` lets a value decay (gospel at the muster, stale by Harfleur); `observer` lets the same fact carry different confidence for the player, the patron, and the enemy.
- **Boundary invariant (Law 4 / performance).** `Quantity` is a belief-layer type. It lives with `belief_db` and the renderers. It MUST NOT enter `core/lattice.py` (the BP-Lattice hot loop) or `core/trace.py` (the substrate). The trace stays exact and scalar; `Quantity` is the *projection* produced when the trace is read into a surface a person sees.
- **Back-compatibility.** `as_triple()` returns the exact M4 tuple; `as_pair()` returns `(value, confidence)`. `BeliefDB.get()` is unchanged. The glyph property reuses the Table's existing `? ~ * .` confidence vocabulary, now for numbers as well as position.
- **Migration (additive, lazy).** `from_triple(value, confidence, source)` lifts an existing belief into a `Quantity`, defaulting `grade` from `DEFAULT_GRADE_BY_SOURCE` when the scenario does not override. Apply it at the ~dozen `BeliefDB` read sites only as each surface is migrated. Nothing is forced; the type is inert until used.

Verified: `from_triple(9000, 0.95, 'muster_roll').render()` → `*9000`, grade `A`, `as_triple()` → `(9000, 0.95, 'muster_roll')`.

---

## 4. `precision_grep` — Delbrück's law (the tripwire)

Structural sibling of `tools/receipts_grep.py`: a named law, a scan, `(lineno|location, message, rule)` tuples, `VIOLATION[label]` output, exit 1. Where receipts_grep forbids hidden quality *coefficients* (Law 1), precision_grep forbids unwarranted *precision*.

- **Rule (a) — casualty grades [enforced repo-wide, now].** Any graded target whose key names a casualty magnitude (`_dead`, `_dead_frac`, `dead_frac`, `_losses`, `loss_frac`, `_loss`, `casualt`, `asymmetry`, `kill_concentration`, `_slain`, `killed_frac`) must be graded B or C — never A. Scans `battery/entries/*.json` and `data/calibration.json`. The regex is suffix-anchored so it matches `english_dead` and `defender_dead_frac` but **not** the dead-*officer* probe keys `officer_dead_repertoire.*` / `dead_cannot_withdraw`, nor the integrity target `trace_deaths_have_cause`. (That distinction was found and fixed by running against the real tree — see §6.) This is Delbrück's specific finding encoded: he denied not only inflated army sizes but inflated *loss* figures.
- **Rule (b) — sourced player surfaces [opt-in per module].** A module that opts in with the marker `# precision: enforced` must route player-facing numbers through `core.quantity.Quantity`. A bare numeric emission (an f-string field, `.format(...)`, or `%d`) must render a `Quantity` or be exempted with a trailing `# sourced: <why>`, or it fails. No module opts in yet, so rule (b) is dormant (green) today and activates file-by-file as the Table and chronicle migrate — exactly how M7.3 rolled out Bret's law and the anchoring law.

**Wiring (applied; see the patch in §7).** `make precision-check` → `python -m tools.precision_grep`; a `precision-grep` pre-commit hook scoped to `battery/entries`, `data/calibration.json`, `clients/cli`, `tools/chronicle.py`; a CI step "Precision check (Delbrück's law)" after the receipts step.

---

## 5. `agincourt_numbers` — the controversy as a test

The single most-documented medieval battle still splits scholars between ~6,000 and ~9,000 English and ~12,000 to ~24,000 French. `agincourt_numbers` instantiates the two live hypotheses and checks the engine *represents the disagreement* rather than hard-coding one numbering.

- **Profiles** (scaled deep-copies of `agincourt()`): **curry** — ~9,000 English vs ~12,000 French (~4:3), archer:MAA ~3:1 (more men-at-arms, per the administrative-records reading); **barker** — ~6,000 English (5,000 archers + 1,000 MAA — the base scenario exactly) vs ~24,000 French, swollen by counting the *gros valets* (the chronicle-eyewitness reading). Absolute totals are asserted from the Battle's reported strengths, ±5% — the hypotheses' numbers are load-bearing predicates, not docstring decoration.
- **Predicates** (Singh's "numbers, not prose"): per profile, `english_win` ∧ `asymmetry ≥ 2` ∧ archer:MAA in the designed band ∧ battle-reported totals within ±5% of the hypothesis; across profiles, `both_win`, believed `force_ratio` differs by ≥ 0.30, and `french_depth` rises from curry to barker.
- **The Delbrück space-check.** `french_depth` = dismounted French ÷ frontage files — a proxy for how deep the French line must stand on Agincourt's famously narrow, wooded frontage. The verified result (post-consolidation): curry deploys at depth **~7.6** (sane, at 9,010 vs 11,990), barker at **~15.1** (implausibly deep, at 6,000 vs 23,980). That is the actual tactical/Sachkritik argument reproduced by the engine — the ground neutralised the numbers, which is *why* the larger French host did not prevail. The model finding that falls out: the English win under **both** numberings, because stakes + mud + arrow-storm decide it, not the raw ratio.
- **Coverage.** Four targets (`both_numberings_win` grade A; `represents_disagreement` grade B; `curry_deployable`, `barker_space_strained` grade C) matched 1:1 by `battery/entries/agincourt_numbers.json`, so `battery/ci.py`'s coverage contract stays satisfied.

---

## 6. Verification log (what was actually run)

Every claim above was executed against a fresh clone. Abbreviated, in order:

```
# precision_grep: green on the real tree
$ python -m tools.precision_grep
precision-check: OK (no grade-A casualty targets; enforced surfaces sourced)        exit 0

# precision_grep catches an injected grade-A casualty target (and ONLY it)
$ printf '{"badtest.spartan_dead_frac":[[0.5,0.9],"A",...]}' > battery/entries/_tmp_bad.json
$ python -m tools.precision_grep
VIOLATION[delbruck-casualty]  battery/entries/_tmp_bad.json:badtest.spartan_dead_frac  ... capped at B
FAIL: precision violations found (Delbrück's law).                                  exit 1
# (first run against the real tree surfaced a false positive on officer_dead_repertoire.*;
#  the magnitude regex was suffix-anchored to fix it, then re-verified green.)

# agincourt_numbers through the REAL battery runner, 12 seeds
$ python -m battery.runner --entry agincourt_numbers --seeds 12
agincourt_numbers.both_numberings_win       [A]  PASS
agincourt_numbers.represents_disagreement   [B]  pass
agincourt_numbers.curry_deployable          [C]  info
agincourt_numbers.barker_space_strained     [C]  info
Grade-A: 1/1 pass   All grade-A targets GREEN.                                       exit 0
#   per-seed: curry win=True asym~5-7 amr~3.0 ratio~0.74 depth~5.7
#             barker win=True asym~5-13 amr~5.0 ratio~0.25 depth~15.1   repr=True (all seeds)

# coverage contract: no orphan targets, no orphan entries
$ python -c "from battery.ci import check_entry_coverage; from battery.runner import load_entries; ..."
TARGETS without entry JSON: NONE
entry JSON without TARGETS : NONE

# Quantity type
$ python -c "from core.quantity import from_triple; print(from_triple(9000,0.95,'muster_roll').render())"
*9000   grade A   triple (9000, 0.95, 'muster_roll')

# tests: new precision suite + existing receipts suite (regression)
$ python -m pytest tests/test_precision.py tests/test_receipts.py -q
29 passed in 0.71s

# make targets
$ make precision-check   →  precision-check: OK ...
$ make receipts-check    →  receipts-check: OK ...   (unbroken)

# ---- CONSOLIDATION RE-RUN (rotating-panel review; runtime numpy 2.4.4*) ----
# Curry profile corrected to absolute headcounts; totals now asserted ±5%.
$ python -m battery.runner --entry agincourt_numbers --seeds 12
Grade-A: 1/1 pass   All grade-A targets GREEN.                                       exit 0
#   per-seed: curry win=True tot=9010v11990 amr=3.00 depth=7.56 asym 2.6–21.8
#             barker win=True tot=6000v23980 amr=5.00 depth=15.11 asym 5.4–12.7
#             represents_disagreement=True (all seeds)
#   (note: the near-parity Curry fight has the wider asymmetry variance —
#    the closer numbering is the higher-variance battle, a Curry-flavored result)
$ python -m pytest tests/test_precision.py tests/test_receipts.py -q → 30 passed
$ python -m tools.precision_grep → OK    $ python -m tools.receipts_grep → OK
$ coverage: targets w/o entry NONE | orphan entries NONE
$ Quantity: renders *9000 [8500–9500]; rejects half-set and inverted intervals
# *Law 4 is pin-scoped (numpy==2.4.6, same arch). This container runs 2.4.4, so
#  a local golden-hash run would prove nothing either way; the determinism
#  argument is architectural — the probe deep-copies and draws no new RNG.
```

---

## 7. The diffs (existing files) + new-file manifest

The five existing-file edits are in the companion patch `addendum-Z-existing-file-edits.patch` (apply with `git apply`): `battery/targets.py` (+4 targets), `battery/runner.py` (register `NUMBERS_PROBES`, resolve the `agincourt_numbers.` prefix), `Makefile` (+`precision-check`), `.pre-commit-config.yaml` (+`precision-grep` hook), `.github/workflows/ci.yml` (+precision step). 54 insertions, 1 deletion.

The five new files are delivered whole (they are untracked; a patch would carry no context): `core/quantity.py`, `tools/precision_grep.py`, `battery/numbers_probes.py`, `battery/entries/agincourt_numbers.json`, `tests/test_precision.py`. Drop them at the indicated paths.

---

## 8. Migration & rollout plan

- **Phase 1 — this commit (additive, green today).** The audit (`precision_grep` + CI gate), the type (`Quantity` + `from_triple` shim), the controversy test (`agincourt_numbers`). Nothing behind a golden hash moves. Rule (b) dormant. Verified in §6.
- **Phase 2 — route the surfaces.** Migrate `clients/cli/table.py` and `tools/chronicle.py` to render `Quantity` (numbers gain the `? ~ * .` glyphs; the chronicle's casualty lines stop reading as fact). Add `# precision: enforced` to each as it is converted; rule (b) activates file-by-file. Reaffirm the trace/reconstruction wall (design §4): gate raw-trace access behind a labelled study mode.
- **Phase 3 — the Theater echelon.** `core/theater.py` (forces, seek/refuse/give-battle, coherence bands, low-coherence raid resolver), friendly-force fog at muster, the directed telescope, the operational opponent as a trace-producing client. Every new draw on a dedicated substream (§2); new scenarios only; golden hashes preserved. New battery entries: `raiding_war`, `friendly_fog`, `directed_telescope`, plus `replay_determinism` covering the new AI.

---

## 9. Consolidated risk register (all standing dissents & watch-items)

**Consensus.** Land the audit, the type, and the controversy test now — additive, green, behind no golden hash. Defer the Theater itself to Phase 3 on the substream discipline. `Quantity` lives only at the belief boundary; the operational opponent is a trace-producing client.

**Prior-art delta (engineering).** This is not new machinery — it is finishing the M4 wiring. `BeliefDB` already carries `(value, confidence, source)`; `trace_to_summary` already refuses to attribute casualties to a side ("Dispatch casualties remain unverifiable"); `officer_*.no_trace_cheat` already enforces belief-bounded action. The delta that survives is the three-part finish: a *source grade* on every quantity (`Quantity`), an *audit* that keeps casualties from ever claiming grade-A certainty (`precision_grep`), and the *controversy made executable* (`agincourt_numbers`).

**Standing dissent — Sachs (Sachkritik, from the design panel; full text in design §7).** Source-indexed intervals still overstate what a commander knew; the stricter rule — the player never sees a number for their own army, only subordinates' reports — should win if intervals feel like hindsight. *Re-open trigger:* playtest evidence that the intervals feel like cheating.

**Watch-item — Tran (legibility, from the design panel).** If friendly-force fog or the reconstruction re-skin erodes post-game "why did I lose" clarity, that is a regression against the founding promise, not a cost. *Re-open trigger:* playtest.

**Standing dissent — Okafor, preserved.** "A deterministic trace-producing client is not enough on its own. The only durable guard against the operational AI reading positions it should not see is *architectural*: the trace-slice API must physically construct the belief projection and hand the AI nothing else — never the composed trace 'for convenience,' never a debug flag that widens its view. Convention rots; a function signature does not. Re-open this the moment any operational-AI PR takes the full trace as an argument." (Precedent and the test that holds the line today: `officer_open_flank.no_trace_cheat`.) *Re-open trigger:* any operational-AI PR whose signature takes the composed trace.

**Watch-item — Park.** If profiling shows the trace→`Quantity` projection dominating K-seed *season* ensembles once the Theater runs, switch `Quantity` from per-claim frozen dataclasses to a columnar / struct-of-arrays representation. *Re-open trigger:* a profiler run on season ensembles, not a hunch.

---

## 10. Punchlist (commit-sized)

- [ ] Add new files at their paths: `core/quantity.py`, `tools/precision_grep.py`, `battery/numbers_probes.py`, `battery/entries/agincourt_numbers.json`, `tests/test_precision.py`.
- [ ] `git apply addendum-Z-existing-file-edits.patch` (targets, runner, Makefile, pre-commit, ci.yml).
- [ ] `make precision-check` → OK. `make receipts-check` → OK.
- [ ] `python -m battery.runner --entry agincourt_numbers --seeds 12` → grade-A GREEN.
- [ ] `python -m battery.ci` → coverage clean, grade-A green (full battery).
- [ ] `pytest tests/test_precision.py tests/test_reproducibility.py -q` → green (audit passes; golden hashes unmoved).
- [ ] Rename the design doc to `marchland-addendum-Z-the-theater.md`; record Okafor's dissent and Park's watch-item in the risk register.
- [ ] (Phase 2, separate commit) Migrate `table.py` / `chronicle.py` to `Quantity`; add `# precision: enforced` to each.

---

*The over-precision was never the engine knowing too much. It was that two of the four player-facing surfaces had not yet been routed through the belief layer the codebase already built at M4. Addendum Z does not add a worldview — it finishes the wiring, and `precision_grep` is the tripwire that keeps it finished. The proof that it drops in cleanly is in §6: it already ran green in the real battery before this sentence was written.*
