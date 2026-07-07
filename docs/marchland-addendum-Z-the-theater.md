# MARCHLAND — Addendum Z: The Theater
### The operational layer, friendly-force fog, and source-indexed truth — answering *The Bazaar of War*

**Extends:** the README thesis ("History is hard to predict and easy to explain") and Addenda G/K/Q on the command chain and the campaign body. **Provoked by:** a reading of Ben Duval's *The Bazaar of War* (the "Chain of Combat" and "Levels of Warfare" series, and "The Utility of Military History"), which locates the seat of command one echelon above where our simulation is currently richest. **Convened by:** a panel of three military historians (a Sachkritik source-critic, an administrative-records medievalist, an operational theorist) and three engineers (core/determinism, uncertainty/data-model, gameplay/legibility). The panel's consensus, prior-art delta, and a preserved standing dissent are recorded in §7. **Numbering:** drafted as "Addendum X" before checking the ledger; `docs/` already carries X (meaning-and-morale) and Y (scenes), so this files as **Z**. Companion: *Addendum Z (Implementation): Wiring the Theater*.

---

## 0. The two complaints, and why they are one complaint

Two findings arrived together and turned out to be the same finding.

**The level complaint (Duval / van Creveld).** Our engine is granular and validated at two echelons — the soldier/cohort/battle-line (the BP-Lattice, percolation, appraisal cues) and the campaign-logistics layer (the Day Layer, the siege dual-clock). The echelon *between* them — the operational art of maneuvering forces across a theater against a thinking enemy to manufacture a favorable engagement — is specified thinly. The chain protocol (siege → march → battle) is a *mapping*, not yet an *opponent*. This is exactly where Duval's body of work sits, and where van Creveld (*Command in War*, 1985) locates the entire history of command: a continuous race between the information a commander needs and what his system can actually deliver. Decline-or-give-battle, in Duval's reading, is the central act of command — and it is currently not a first-class verb in our game.

**The precision complaint (Delbrück).** We ship a death certificate for every casualty — a minute, a killer cohort, a cause, a location — and a starting order of battle given to the player as known fact. Hans Delbrück's *Sachkritik* denied not merely the inflated army sizes of ancient and medieval sources but their inflated *casualty* figures, validating every number against demographic, logistical, and topographic plausibility. By that standard our death certificate out-claims the entire pre-modern record: no source supports a single soldier's cause of death at minute resolution, and — as the Agincourt numbers controversy shows — professional historians cannot agree within 50% on the size of the best-documented medieval army in Europe (Curry ≈ 9,000 English / 12,000 French from the administrative records; Barker, Sumption, and Rogers nearer 6,000 English and outnumbered, with Rogers reaching 24,000 French once servants are counted as combatants). The disagreement is not noise. It is driven by *which sources to trust* and *who counts as a soldier* — precisely the kind of structured uncertainty a game about military epistemics should be modelling rather than papering over.

**The unification.** These are one problem with one fix. The operational level is the natural home of *fog about your own force*. A commander maneuvering across a theater does not know his own effective strength after a fortnight's march and dysentery at Harfleur, and certainly does not know his losses to the man. Build the operational layer correctly and headcounts and casualty knowledge stop being given facts and become *estimates reconciled from subordinate reports* — which is both the missing echelon and the cure for the over-precision. We do not make the simulation vaguer. We stop confusing the engine's private ground truth with a claim about the historical record.

---

## 1. The load-bearing thesis

> The trace is allowed to be exact because the trace is not a historical document. It is the substrate — the engine's private ground truth, the thing no one in the world can see. Every surface the player touches (the Table, the receipts, the chronicle, the post-battle reconstruction) is a *lossy, sourced, time-stamped view* of that substrate, and may legitimately disagree with it. Over-precision in the substrate is correct and required for determinism; over-precision *presented to the player as truth* is the bug. Addendum X removes the second without touching the first.

This is the inverse of Delbrück's method, and that symmetry is the design's deepest justification. Delbrück distrusted the chronicle's numbers and reconstructed the mechanism behind them. MARCHLAND *owns* the mechanism (the trace) and generates a chronicle that lies the way real chronicles lie. The death certificate is not a claim that medieval clerks recorded causes of death; it is the ground truth that lets us *withhold* it convincingly.

---

## 2. The Theater — the new echelon

A new layer sits above Operations in the season loop:

```
Muster  →  THEATER  →  [Operations: March / Siege / Battle]  →  Patron Audit  →  Winter Court
```

The Theater is not a new map renderer; it is a decision surface and an opponent. Operations (the existing models) are what happen *when the Theater resolves into contact*.

### 2.1 What the player does

At the Theater echelon the player commands **forces, not units**: bodies with a location estimate, a strength estimate, a supply state, and a coherence band (drawn from the chain-of-combat spectrum, §2.4). The verbs are operational, not tactical:

- **Concentrate / disperse** — trade the security of dispersion (forage, screen, speed) against the mass needed for a decision. This is the mass-vs-economy-of-force tension Duval names as universal.
- **Seek / refuse / give battle** — the first-class decision. *Whether* to engage is resolved here, *before* any BP-Lattice runs. Refusal of contact is a legal, often correct move (and the mechanic that finally lets light/loose-order armies answer a phalanx without a battle — closing the Sphacteria gap from Addendum C).
- **Invest / relieve / raid / screen** — operational postures that select which Operations model fires and under what initial conditions.
- **Dispatch the directed telescope** (§2.3).

Tempo is the spine. The dispatch rhythm from the original seed (the report is coming; you have already given the only order that matters) becomes the operational clock: orders age, situations moot, and the famous stream of countermanding orders (Napoleon's staff) is a *budgeted action*, not free.

### 2.2 The operational opponent

The enemy at the Theater echelon reasons over **its own belief DB**, exactly as the patron already does. It does not see the trace; it sees a sourced, latent, partial view, and it acts on that view — including acting on *wrong* views. This is the directed-telescope-vs-fog dynamic made into AI.

**Invariant (non-negotiable, Okafor's line):** the operational opponent is a **trace-producing client**, never a sim primitive. It is a deterministic function of `(seed, the trace it is permitted to observe, its doctrine file)`. It introduces *no* new nondeterminism; `core/` still imports nothing from `clients/`; bit-identical replay from a seed is preserved. The opponent's "uncertainty" is data, not a dice roll. (See §5.1 for the determinism proof obligation.)

The opponent's quality is, as Law 1 demands, all receipts: a better operational general is one with a denser scout screen, more trusted subordinates (lower report noise), shorter courier latency, and a doctrine file that decentralizes well. There is no operational-skill coefficient.

### 2.3 The directed telescope

Van Creveld's name for the period solution to the commander's information problem: a small number of specially selected, trusted officers dispatched to scrutinize one point of the system in detail — which also keeps subordinates honest through fear of scrutiny. We adopt it verbatim as an operational verb.

- The player spends a **telescope token** (a trusted aide; a scarce, named resource with a face, per the campaign-community schema) to convert an *estimate* about one force or place into **near-ground-truth** — a tight, freshly-sourced reading.
- It costs time (the aide must ride there and back), carries leader-risk (the aide can be lost, captured, or — historically pointed — can lie or flatter), and degrades with distance.
- It is the player's lever against fog, deliberately rationed so that the fog is *tense* rather than merely punishing (Tran's legibility constraint).

The telescope is the diegetic answer to "why can't I just see my own army": you can, at one point, at a price, by sending someone you trust.

### 2.4 Low-coherence mode: the raiding war with no decisive battle

Duval's "Chain of Combat" classifies wars not by scale but by the *coherence of operations*, with endemic seasonal raiding (the Byzantium–Arab frontier, war as economic predation settled by tribute, where incursions rarely achieve a strategic objective) at one end and full-scale coherent war at the other; insurgents win by only attempting operations higher up the chain once they have reached parity. Our engine models the *breaking* of coherence superbly (percolation) but assumes coherence *exists* to break — there is always a formed body with a giant component to lose. The entire lower half of the spectrum is the *typical* texture of medieval war, and our marquee slice (1415, Harfleur → Agincourt) is the rarest, most decision-forcing exception in the period.

The Theater carries a **coherence band** per force and per war, and the resolver gains a **low-coherence mode**:

- Forces below a coherence threshold cannot be brought to a percolation battle at all; contact resolves as raid/skirmish/ambush — asymmetric, non-consensual shapes (the raid test from Addendum C, now a first-class resolver path rather than a validation afterthought).
- A *season* can be won or lost with **no Agincourt in it**: outcomes accrue as captured operational objects (a border fortress), economic damage (a burned harvest, a chevauchée's receipts), and the treaty-and-tribute settlement that ended most such wars — not as a body count on a decisive field.
- The mission taxonomy already gestures at this (`chevauchée`, `suppress`, `raid`); the build is making the *resolver* able to run a war that never seeks a decision.

This simultaneously answers Duval's chain-of-combat critique and converts our standing `raid test` from an open ledger item into a shipped capability.

---

## 3. Source-indexed truth — the precision policy

### 3.1 Provenance and confidence on every quantity (the data model)

Today every quantity in the game is a **scalar**. After Addendum X every player-facing quantity is a **`Quantity`**: a value, a provenance, and a confidence.

```
Quantity:
  value        : the engine's working number (scalar; lives in / derives from the trace)
  provenance:
    source     : muster_roll | pay_record | scout | subordinate_report | rumor | herald | chronicle | inference
    grade      : A | B | C            # how good is this kind of source, this scenario (calibration.json)
    observer   : who holds this belief (player | patron | enemy | cohort)
    t_known    : the tick at which this belief was last refreshed
  confidence   : a half-width / interval (or a small distribution) implied by grade × staleness × distance
```

The belief DBs already carry exactly this shape for *position* (the Table's `? ~ * .` glyphs are a four-bucket confidence on location). Addendum X **generalizes the existing mechanism** from position to number, strength, supply, and cause. This is the cheap-schema/deep-consequence change Reyes flagged: the primitive exists; we are widening its domain.

The Table's uncertainty glyphs extend to numbers natively: a force's strength renders as `~3,000` (scouted, wide) vs `*8,200` (mustered, tight) vs `.9,000` (gospel at muster, now a fortnight stale and quietly wrong).

### 3.2 The source grade — calibrated per scenario

`grade` is **not global**. It is a per-scenario property in `calibration.json`, because the same source-type is worth different amounts in different eras. This is the panel's resolution of the Curry-vs-Barker fault line:

- **1415 (the vertical slice):** muster rolls and indentures grade **A** *at the muster* — Curry's point stands, the documents exist. They decay with `t_known` (stale by Harfleur) and were never an order of battle the commander consulted in the field — Sachs's point also stands, encoded as decay, not denial.
- **A Dark-Age raid:** no administrative source exists; the best available is `chronicle` or `herald`, grade **C**, wide intervals. Delbrück's regime.
- **Casualty counts** never grade above **B**, ever, in any scenario — and only **B** where a mass grave or pay-record-of-the-dead exists (the osteoarchaeological and accounting exceptions); otherwise **C**. This is the direct encoding of Delbrück's specific finding that *losses*, not just army sizes, were inflated.

The intervals are **load-bearing assumptions**, published in a Sachkritik calibration table (§6), and swept by the existing sensitivity harness in CI. If a scenario's outcome is fragile to the exact width of an interval, that is a finding, not a tuning knob.

### 3.3 What stays frozen vs what gets intervals

Law 1 is undisturbed. The **Class A constants** in `core/constants.py` (the human baseline, the appraisal-cue weights, the fatigue curves) remain frozen and identical for every human — they are the physics of the substrate, not beliefs about it, and they never carry a source grade. What gains a `Quantity` wrapper is everything that is *known about a situation*: force sizes, strengths, supply states, positions, and outcomes. The rule of thumb: **the substrate is exact; knowledge of the substrate is sourced.**

### 3.4 Provenance is who-knew-it-and-when, not just how-good-the-source-is

Mallory's concession, now a schema requirement: `provenance.observer` and `provenance.t_known` are mandatory. The muster roll is grade-A *to the player at the muster* and a stale grade-A-decayed-to-C *to the player at Agincourt*, while remaining unknown to the enemy throughout. The same underlying fact carries different confidence for different holders at different times. This is what makes the over-precision fix faithful rather than cosmetic: we are not fuzzing numbers, we are modelling *whose knowledge, when*.

---

## 4. The over-precision critique, resolved point by point

### 4.1 Death certificates: substrate, not a claim

The death certificate **stays exact** in the trace. It is reaffirmed as the engine's private ground truth and **hardened**: nothing in the player-facing layer may read a raw death certificate as fact. The chronicle continues to cite the trace but lies the way sources lie (the Bayeux-arrow mechanic from Addendum I); the patron's belief DB continues to approximate it. The certificate's job is to make the *withholding* honest — you cannot convincingly hide what the engine does not actually know.

### 4.2 Reconstruction, not trace (player-facing replay)

The counterfactual replay ("starve the serjeants five days and the fatigue curves cross") is re-skinned from *what happened* to **a reconstruction** — explicitly framed as the analyst's best rebuild from the available sourced evidence, not a god's-eye recording. Raw-trace access (the exact substrate) is moved behind a **study mode**, labelled in-fiction as stepping outside the covenant — a debugging/teaching view that announces itself as omniscient and therefore ahistorical. Tran's written guarantee: the *reconstruction* must remain legible enough that the post-game screen is still the best history lesson in games; the uncertainty is layered into it, not smeared over it.

### 4.3 Headcounts: friendly-force fog at muster, reconciliation at court

The player's **own** order of battle becomes a `Quantity`, not a given. At muster you receive your cohort receipts at grade A (the indenture is signed), but strength decays through the march (straggle, desertion, dysentery — the Day Layer already computes the true attrition into the trace; the player just stops seeing it cleanly). After a battle you do **not** automatically know your losses; you know your subordinates' **reports** of their losses, which carry their own noise and motive (a captain who lost the left understates it). The true figures live in the trace and are **reconciled at Winter Court**, where the ransoms, the muster-out, and the chronicle force a settling of accounts — and where the gap between what you believed and what the trace records becomes its own drama (you marched to Agincourt believing you had more men than you did). This is friendly-force fog as a *first-class* feature, per Sachs: the center of the thing, not a flourish.

### 4.4 The McNamara warning

Van Creveld's Vietnam chapter is the cautionary tale we must internalize: statistical over-control turned command into *doing what could be measured rather than what mattered* — the body count as the apotheosis of precise, auditable, worthless information. Our death certificate is structurally a body count. The design guardrail: **the certificate must never become a score.** Credit and blame at Winter Court are evaluated from the patron's belief DB (what your riders told them), not from the trace's true casualty ledger — injustice both ways, by design. A player who optimizes for the readable kill-count is to be punished by the same fog everyone else suffers, exactly as McNamara's metrics betrayed their owners.

---

## 5. Engineering — invariants and module map

### 5.1 The determinism proof obligation

The single invariant that makes the operational layer safe to build:

> Replaying `(seed, player input log)` reproduces the trace **bit-for-bit**, with the Theater layer and the operational opponent present.

Proof obligation, discharged in `tests/`:
- The operational opponent's every decision is a pure function of `(seed, observable-trace-slice, doctrine-file)`. No wall-clock, no RNG outside the seeded stream, no client state read by `core/`.
- Directed-telescope lookups resolve against the trace deterministically (same query, same tick → same reading).
- Belief-DB construction (player, patron, enemy) is a deterministic projection of the trace through a sourced, latent filter.
- CI runs a `replay_determinism` test that executes a full season twice from one seed and diffs the traces; any divergence fails the build.

This is the existing `core/`-imports-nothing-from-`clients/` rule, extended to cover the new AI. The opponent lives in `clients/` (or a headless AI client), consumes the same trace-player interface every other client uses, and is therefore structurally incapable of breaking replay.

### 5.2 New and changed modules

```
/core
  theater.py        NEW — operational echelon: forces, postures, the seek/refuse/give-battle
                          decision, coherence bands, raid/skirmish low-coherence resolver path.
                          Selects which Operations model fires and sets its initial conditions.
  belief_db.py      EXTEND — Quantity type; provenance (source/grade/observer/t_known);
                          confidence/interval derivation; friendly-force fog (own-orbat as belief).
  trace.py          EXTEND — source-grade tagging on emitted facts; the reconstruction view
                          (sourced rebuild) distinct from the raw trace (study-mode only).
  chain.py          EXTEND — chain now also carries the coherence band into the resolver;
                          low-coherence contacts route to raid/skirmish, not the BP-Lattice.
  constants.py      UNCHANGED — Class A constants stay frozen, ungraded.

/clients
  ai/operational.py NEW — the operational opponent as a trace-producing client (deterministic).
  cli/table.py      EXTEND — uncertainty glyphs on numbers (~ * . on strengths and counts);
                          the directed-telescope verb; the reconciliation screen at Winter Court.

/tools
  precision_grep.py NEW — the Sachkritik audit (sibling to receipts_grep.py): CI fails if any
                          player-facing quantity is emitted as a bare scalar without a source grade,
                          or if any casualty count is graded above B. Phased: the casualty cap is
                          live repo-wide from the first commit; the sourced-surface rule activates
                          per module (see the implementation companion, §4).
```

### 5.3 The `Quantity` schema

Single new type, threaded everywhere a number reaches the player. See §3.1. The migration is mechanical: wrap, tag with provenance at the point of belief-formation, derive the interval from `grade × staleness × distance`. The trace keeps the scalar; the belief DB keeps the `Quantity`.

---

## 6. Validation — battery additions

Every claim above ships as a graded battery entry. New entries:

- **`raiding_war` (chain-of-combat low end).** A season on a contested frontier with two low-coherence forces. Acceptance: the season produces a meaningful, scoreable outcome (objects captured, harvest burned, tribute settled) with **no decisive battle**, and neither side can force a percolation engagement. Grade A — this is the capability that closes Duval's chain-of-combat gap.
- **`friendly_fog` (own-strength divergence).** Acceptance: the player's believed strength at the decisive moment diverges from the trace by a **bounded, source-appropriate** amount (tighter for 1415, wider for the raid), and the divergence is fully explained by straggle/desertion/report-noise in the trace. Grade A on *bounded and explained*; grade B on the exact width (swept by the sensitivity harness).
- **`directed_telescope`.** Acceptance: spending the aide converts a wide estimate to a tight, freshly-sourced reading at one point, at the modeled time/risk cost, deterministically. Grade A.
- **`precision_audit` (CI gate).** Not a scenario — a static check. Fails the build on any ungraded player-facing scalar or any casualty count graded above B. Sibling to the existing `make receipts-check`.
- **`agincourt_numbers` (the historiography, encoded).** Acceptance: instantiating the 1415 slice at the Curry intervals and at the Barker/Rogers intervals produces *different but each internally coherent* battles (rank depth, frontage, archer ratio all shift consistently with the chosen headcount), demonstrating that the engine represents the real scholarly disagreement rather than hard-coding one side. Shipped grades A/B/C/C; documented as a teaching scenario. Verified finding: both numberings yield an English win, and the French line depth responds ~7.6 → ~15.1 (the narrow frontage neutralising numbers — Delbrück's space test, run live).

**The Sachkritik calibration table** (new, published alongside `results/`): for each scenario, the source grades assigned, the resulting intervals, and the load-bearing assumption behind each — the over-precision analogue of the load-bearing-assumption table the sensitivity harness already publishes. If the table is honest, a reviewer can see exactly where our confidence is the historian's and where it is the commander's.

---

## 7. Panel provenance

**Consensus.** Build the Theater (an operational echelon: maneuver forces, decline/give battle, an opponent reasoning over its own belief DB). Generalize the belief-DB primitive from position to all quantities via `Quantity` (provenance + confidence), calibrated per scenario. Harden the trace/chronicle wall: death certificate is substrate, never a claim; player-facing replays are reconstructions; raw-trace is labelled study-mode. Friendly-force fog at muster, reconciled at Winter Court. Adopt van Creveld's directed telescope as the operational lever against fog. Add a low-coherence resolver mode so a raiding war with no decisive battle is a real scenario. Add the `precision_grep` CI gate.

**Prior-art delta (the panel earning its keep).** The operational layer itself is *not* novel — Command Ops/Airborne Assault, TOAW, and the Prussian Kriegsspiel (umpire holds ground truth; players see only reports) all precede it, and van Creveld names the directed telescope we were about to reinvent. Enemy fog is genre-standard. The surviving, buildable delta is the *triple*: (1) a **source grade on every quantity**, turning the Curry/Delbrück numbers problem into a data field; (2) **friendly-force fog** — uncertainty about your *own* strength and losses — at the operational echelon, where nearly every wargame instead hands the player a perfect own-orbat; (3) both riding a **deterministic trace substrate** that keeps exact scalars for replay while never presenting them to the player as truth. That combination is what nothing else ships.

**Standing dissent — Sachs (Sachkritik), preserved verbatim for re-opening:**
> "Source-indexed intervals still overstate what a commander knew. The 1415 records are the *historian's* evidence, aggregated after the fact from accounting documents — pay rolls and muster rolls — not the order of battle the commander held in the field on the day. The game should never show the player a number for their own army at all: only subordinates' reports, which may be wrong, with the true figure living solely in the trace and surfacing only at Winter Court reconciliation. Tighter intervals for well-documented battles confuse the historian's hindsight with the commander's situation. If playtesting shows the source-indexed intervals feel like cheating — like the player knowing too much — adopt the stricter rule and let the muster roll inform only the *patron's* books, never the player's live picture."

**Watch-item — Tran (legibility):** if friendly-force fog and the reconstruction re-skin erode the post-game "why did I lose" clarity, that is a regression against the project's founding promise (*every death has a cause you can read*), not an acceptable cost. The reconstruction must remain the best history lesson in games with the uncertainty layered *into* it, never smeared over it.

---

## 8. Punchlist

- `core/theater.py`: forces (location/strength/supply/coherence as `Quantity`s), operational postures, the **seek/refuse/give-battle** decision as a first-class verb, coherence bands.
- `core/belief_db.py`: the **`Quantity`** type; `provenance{source, grade, observer, t_known}`; interval derivation from grade × staleness × distance; **own-orbat as belief** (friendly-force fog).
- `core/trace.py`: source-grade tagging; the **reconstruction view** distinct from the raw trace; raw-trace gated to study mode.
- `core/chain.py`: route low-coherence contacts to a **raid/skirmish resolver**, not the BP-Lattice; promote the raid test from open-ledger to shipped path.
- `clients/ai/operational.py`: the operational opponent as a **deterministic trace-producing client**; doctrine-file driven; no skill coefficient.
- `clients/cli/table.py`: uncertainty glyphs on **numbers**; the **directed-telescope** verb (token, time, leader-risk); the **Winter Court reconciliation** screen.
- `tools/precision_grep.py`: the **Sachkritik CI audit** (no ungraded player-facing scalars; no casualty count above grade B).
- `data/calibration.json`: per-scenario **source grades** and intervals; 1415 muster = A-decaying, Dark-Age raid = C, casualties ≤ B.
- `results/`: the **Sachkritik calibration table** (grades, intervals, load-bearing assumption per scenario), swept by the sensitivity harness.
- Battery: `raiding_war`, `friendly_fog`, `directed_telescope`, `agincourt_numbers`, `precision_audit`, plus `replay_determinism` covering the new AI.
- Design bible: record §1 (the substrate-is-exact / knowledge-is-sourced thesis) as the canonical answer to "your death certificates are too precise," and §4.4 (the McNamara guardrail) as the named failure the covenant refuses.
- Risk register: log the standing dissent (§7) and the legibility watch-item as live, re-openable on playtest evidence.

---

*The over-precision was never a bug to sand off — it is the substrate doing its job. The fix is not a vaguer simulation but the refusal to confuse the engine's private ground truth with a claim about the record. Building the operational layer with fog over your own army is what finally moves the player out of the historian's hindsight and into the commander's uncertainty — and that, not the battle resolver, is the game* The Bazaar of War's *readers are asking for.*
