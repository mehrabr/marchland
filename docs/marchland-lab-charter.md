# MARCHLAND-Lab — Spin-off Charter
### The campaign engine as an academic instrument: a Sachkritik engine, not an oracle

**Companion to:** Addendum Z (design + implementation). **Question answered:** can the simulation spin off as a purely academic tool for testing historical campaigns? **Panel:** a Sachkritik historian (anchor), an Evans-line academic historian, a Sabin-school conflict-simulation scholar, a quantitative-history methodologist, and a research software engineer. Consensus, prior-art delta, and two preserved dissents in §7.

---

## 0. Verdict

**Yes — the extraction is nearly free and was verified live; the legitimacy is a design problem, and this charter is its design.**

Verified this session against the working tree: `core/`, `battery/`, and `tools/` contain **zero** imports from `clients/` and zero rendering dependencies — the headless instrument already exists inside the game. Its hello-world was then run: a sensitivity sweep over the disputed French strength at Agincourt (10,200 → 35,700, i.e. the full Curry↔Rogers historiographical range and 50% beyond), 8 seeds per point. Result: English win 8/8 at every point; English median dead *falls* (420 → 220) and French dead-fraction collapses (0.29 → 0.05) as French numbers rise — under the frozen model, bodies past the frontage/crowding cap are not merely wasted but marginally counterproductive. A march-attrition screen (Gedrosia, 325 BC) ran headless in the same session.

That demo *is* the product. The instrument does not answer "what would have happened." It converts a numbers dispute into a **response curve** — "at what French strength would anything change?" — and a logistics claim into a **feasibility screen**. Constraints, with coordinates. This is Delbrück's Sachkritik (testing transmitted numbers against ground, logistics, and time) run at ensemble scale with the workings shown.

## 1. The claim discipline (what the instrument may and may not say)

The lab sanctions exactly three claim types, and prohibits one. This is the whole epistemic contract; everything else in the charter serves it.

**Sanctioned:**

1. **Consistency screening (the Sachkritik claim).** *"Hypothesis H about the record is (in)coherent with the physical constraints as modeled."* Example, run live: Rogers's ~24,000 French must stand ~15 deep on the attested frontage where Curry's ~12,000 stand ~7.6 — the engine states the space problem the scholarship argues in prose. Example: an army of size N cannot water itself on route R in season S (the march model on Gedrosia/Niemen scenarios — Delbrück's own founding move, mechanized).
2. **Sensitivity and robustness.** *"Over the interval of scholarly disagreement about input X, output Y does / does not change."* The Agincourt sweep is the type specimen: the verdict is insensitive to the entire disputed headcount range; the *texture* (depth, kill-fraction, casualty distribution) is what responds. This dissolves some controversies (they don't matter for the outcome) and sharpens others (they matter exactly here).
3. **Mechanism sufficiency (the receipts claim).** *"Material mechanism M suffices to reproduce pattern P without any fitted quality coefficient."* The engine reproduces Cannae's encirclement, Agincourt's asymmetry, and Isandlwana's collapse with no per-people skill parameter — a falsifiable stance against the Dupuy tradition, whose QJM/TNDM rested on fitted "combat effectiveness values," the exact coefficient this codebase bans by CI-enforced law. Where the model *cannot* reproduce a pattern without such a coefficient, that failure is a published finding.

**Prohibited — the oracle prohibition.** The lab never emits a point counterfactual as a finding: no "the French would have won if," no victory probabilities presented as facts about 1415. Model outputs are facts about the *model version*, admissible in historical argument only as heuristics that point at where to look — never as evidence about the past. This is the structural answer to the Evans critique (*Altered Pasts*, 2014): what he indicts is single-thread alternative outcomes narrated as history; what the lab produces is constraint surfaces over hypothesis space, always tagged to a model version.

## 2. What ships, what's cut, what's added

**Ships (already headless, verified):** `core/` (lattice, march, siege, chain, sentiment, trace, scenarios, cultures), `battery/` (targets, entries, runner, ci, probes), `tools/` (receipts_grep, precision_grep, ensemble, sensitivity, chronicle), `data/calibration.json`, the test suite, the Quantity type.

**Cut (the player):** `clients/` entirely — the Table, the covenant, the patron audit, Ren'Py, the tutorial. The *game's* epistemics (belief DBs, rider latency, lying chronicles) remain in core and become a research subject in their own right (simulating the information environment of command — the van Creveld layer), but no interactive surface ships.

**Added (the lab layer):**
- `lab/sweep.py` — declarative parameter sweeps: sweep any scenario field over an interval or over named historiographical positions (the generalized `agincourt_numbers`), emitting distributions, not points.
- `lab/report.py` — the **Delbrück footer** (§5): every emitted figure carries model version, seed set, input provenance, and its sensitivity; `precision_grep` gains a rule (c) that fails any lab output lacking the footer. No naked numbers leave the lab.
- **The glass-box document** — every Class-A constant with its empirical source, its calibration scenario, and its sweep fragility. The single artifact that answers the opacity objection.
- **Scenario provenance files** — every scenario parameter cites its source at the value level (Curry 2005 for the muster figures; the chronicle tradition for the alternative), carried by `Quantity`'s grade/source fields. The Seshat coding wars are the cautionary tale: per-parameter provenance or death in review.
- Notebooks as the front door; `marchland-core` on pip; Zenodo DOI per release; CoMSES/OpenABM archive.

## 3. Validity protocol

- **Out-of-sample by law.** Law 8 (calibrate once, freeze, test on all other scenarios) is retained verbatim — it is the out-of-sample discipline reviewers will ask for, already enforced.
- **Equifinality, answered not denied.** Reproducing ten battles with eight constants proves little, and the lab never argues "the model is right because it matches history." Sanctioned claims (§1) are comparative and structural — they survive equifinality because they are statements about what the *constraints* permit, not about which parameter set is true.
- **Pre-registration, already built.** The battery's graded targets, committed before runs, with grade-B known misses carried publicly (the Isandlwana pursuit under-drive, the Cannae kill-share) — published residuals, the open-science posture most models retrofit and this one was born with.
- **Verification vs. validation split.** Verification (the code does what the spec says): the test suite, the golden-hash reproducibility gate, Law 4's pinned runtime. Validation (the spec resembles the world): the battery plus the glass-box document plus expert review — and the lab's claims are scoped so that validation debt is visible, not hidden.
- **The trace stays behind the wall.** Death certificates are model internals — the substrate, never a claim about the record (Addendum Z §1 inherited whole). Academic outputs are distributions and constraints; the trace is the audit trail that makes every one of them explicable on demand.

## 4. The Delbrück footer (output discipline)

Every figure, table, or number the lab emits carries, mechanically and non-optionally: **model name + version + commit**, **seed set**, **input provenance** (which historiographical position or interval, with source grades), and **sensitivity** (how the result moves over the disputed input range). Enforced the same way everything in this project is enforced: a grep with a name and an exit code. This is the paper-layer extension of Delbrück's law — the game refused to show players unwarranted precision; the lab refuses to show *reviewers* unwarranted precision.

## 5. Adoption path (first artifacts, in order)

1. **The teaching module** (Sabin's proven niche): a seminar kit around three notebooks — the Agincourt response curve, the Gedrosia feasibility screen, and a "break the model" exercise where students hunt for the constant doing the most work. Instructors forgive v0.1; reviewers don't.
2. **The methods paper**: *"Sachkritik by simulation: frontage constraints and the Agincourt numbers controversy"* — the `agincourt_numbers` probe plus the sweep, written up with the oracle prohibition demonstrated in its own results section (the finding is a constraint surface, not a verdict). Target: a digital-humanities or ancient/military-history methods venue.
3. **The JOSS paper** for `marchland-core` itself — software as citable scholarship.
4. **Connections** (the professional wargaming conference Sabin co-organised) as the community bridge; ORBIS (Scheidel & Meeks, Stanford 2012) as the adoption model — narrow claim, transparent method, interactive, heavily cited precisely because it never overclaimed.

## 6. Risks

- **Simulation laundering** (the Adeyemi risk): outputs quoted as evidence. Mitigations: the oracle prohibition, the Delbrück footer, and a citation-policy file in the repo stating what the tool's outputs are and are not. Trigger for tightening: the first external misuse.
- **The crowding question** (surfaced by the demo itself): the sweep's "numbers never matter" result leans on the crowd-cap constant; if that constant is too strong, the flagship finding weakens. This is a *feature* — the tool's job is to hand exactly this question to experts, with coordinates — but it goes in the glass-box document as the first named load-bearing assumption.
  **Correction (first use, Notebook 1):** the ablation showed `crowd_cap` *inert* in this scenario — identical outcomes at cap ∈ {3, 7, 999}. The finding leans on **contact geometry** (only the front rank fights; the queue is structurally idle), not the crowding penalty. The glass-box first entry is now frontage/contact mechanics. The charter's provisional suspect was wrong, and the instrument caught it on first use — which is the discipline working.
- **Sustainability** (the Rowe risk): academic tools die of unmaintained dependencies. Mitigation: the pinned-runtime discipline already exists (Law 4); releases are DOI'd snapshots that remain runnable even if the head moves.

## 7. Panel provenance

**Consensus.** Spin off as **MARCHLAND-Lab**: the verified-headless core plus a thin lab layer (sweeps, footered reports, glass-box doc, per-parameter provenance), under the three-claim discipline and the oracle prohibition. Teaching module first, methods paper second, JOSS third.

**Prior-art delta.** Sabin (*Lost Battles* 2007, *Simulating War* 2012) owns the niche — a comparative model used to judge which source interpretations, including army sizes, best fit general patterns — and proves the institutional path (KCL, MoD consultancy, Connections). The lab's surviving delta over him and the rest of the field: (1) **ensemble distributions with pre-registered graded targets** vs. single hand-played runs; (2) **per-parameter provenance and source grades** (Quantity) vs. undocumented scenario judgment — the Seshat lesson encoded; (3) **the full causal trace** — every casualty explicable on demand — vs. aggregate resolution (Lanchester, QJM); (4) **the receipts doctrine as a falsifiable scientific stance** against fitted effectiveness coefficients (contra Dupuy), enforced by CI rather than asserted in prose. Nothing else ships that combination.

**Standing dissent — Adeyemi (preserved).** "The lane I conceded is narrow and I expect it to be jumped. Model outputs must never enter historical argument as evidence — only as heuristics that direct attention. The first time a MARCHLAND-Lab figure appears in a publication as support for a claim about the past rather than a claim about the model, the footer regime has failed and the tool should retreat to teaching use only. Re-open on first external misuse."

**Conditional endorsement — Sachs (preserved).** "This is my method at scale and I endorse it under one condition: the day the lab emits a probability of victory as a finding, I walk, and the charter should record that walking as the correct response. Constraints, never outcomes."

**Meta-check (Rowe, honored).** The charter is cheap; adoption is the work. One charter, one committed first artifact (the teaching module), then stop planning and ship it.

## 8. Punchlist

- [ ] Extract `marchland-core` (verified headless; packaging only) + `lab/` layer (`sweep.py`, `report.py` with the Delbrück footer).
- [ ] `precision_grep` rule (c): lab outputs must carry the footer.
- [ ] Glass-box document: every Class-A constant — source, calibration scenario, sweep fragility. First entry: frontage/contact mechanics (`crowd_cap` shown inert on first use — see the dated correction in §6).
- [ ] Scenario provenance files: per-parameter citations via Quantity grades (1415 first).
- [ ] Teaching module: three notebooks (response curve, feasibility screen, break-the-model).
- [ ] Methods paper draft: the Agincourt frontage constraint study.
- [ ] Release hygiene: Zenodo DOI, CoMSES archive, JOSS submission, citation-policy file.
- [ ] Risk register: Adeyemi's dissent and the crowding question, with triggers.

---

*The spin-off adds no rigor the game lacked — it removes the player from an instrument that was built out of open-science virtues wearing a costume: the battery was pre-registration, the receipts were parameter provenance, Law 8 was out-of-sample validation, and the known-miss ledger was published residuals. What the lab sells is the honest product of all of it: not answers about the past, but constraints on the stories we can tell about it — delivered with coordinates, a version number, and the workings shown.*
