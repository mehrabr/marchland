"""MARCHLAND CLI: 1415 vertical slice runner.

Usage:
    python -m clients.cli 1415 [--seeds N] [--out-dir DIR]

Runs the full Harfleur siege → Agincourt march → Agincourt battle chain,
prints an outcome table, saves traces to JSON, and prints a chronicle.
"""
import argparse
import json
import sys
from pathlib import Path

from core.chain import run_chain_1415
from core.scenarios.sides import other_side, side_stats, wins
from tools.chronicle import generate_chronicle


# The 1415 chain is told from the English side; the name is looked up in each
# battle result's `sides`, never assumed to be index 0.
PLAYER_SIDE = "English"


def _win_label(battle: dict) -> str:
    """Name of the side that won this battle result, or 'draw'."""
    return battle["winner"] or "draw"


def run_1415(seeds: int = 12, out_dir: Path = None):
    results = []
    print(f"\nRunning 1415 chain ({seeds} seeds)...")
    for seed in range(seeds):
        r = run_chain_1415(seed)
        results.append(r)
        print(f"  seed {seed:2d}: siege={r['siege']['outcome']:12s} "
              f"day={r['siege']['day']:2d}  "
              f"march={'OK' if r['march']['arrived'] else 'FAIL'}  "
              f"battle={_win_label(r['battle'])}")

    _print_outcome_table(results, seeds)

    # save traces
    if out_dir:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        trace_path = out_dir / "chain_1415_traces.json"
        serialisable = []
        for r in results:
            tr = dict(r['trace'])
            # locations are tuples; convert for JSON
            for d in tr.get('deaths', []):
                if d.get('location'):
                    d['location'] = list(d['location'])
            serialisable.append(tr)
        trace_path.write_text(json.dumps(serialisable, indent=2))
        print(f"\nTraces saved to {trace_path}")

    # chronicle from seed-0 trace
    print("\n--- Chronicle (seed 0) ---")
    print(generate_chronicle(results[0]['trace']))
    print()


def _print_outcome_table(results, seeds):
    battles = [r['battle'] for r in results]
    foe_side = other_side(battles[0], PLAYER_SIDE)
    eng_wins = wins(battles, PLAYER_SIDE)
    arrived = sum(r['march']['arrived'] for r in results)
    negotiated = sum(r['siege']['outcome'] == 'NEGOTIATED' for r in results)

    print(f"\n{'='*60}")
    print(f"  1415 Campaign Chain — {seeds} seeds")
    print(f"{'='*60}")
    print(f"  Harfleur siege:    NEGOTIATED {negotiated}/{seeds}")
    print(f"  Agincourt march:   arrived    {arrived}/{seeds}")
    print(f"  Agincourt battle:  {PLAYER_SIDE:<10} {eng_wins}/{seeds}")
    print(f"{'='*60}")

    # median stats
    import numpy as np
    med_unfit = float(np.median([r['siege']['unfit_frac'] for r in results]))
    med_fat = float(np.median([r['march']['fatigue'] for r in results]))
    med_eng_dead = float(np.median([side_stats(b, PLAYER_SIDE)['dead'] for b in battles]))
    med_fr_dead = float(np.median([side_stats(b, foe_side)['dead'] for b in battles]))

    print(f"  Siege unfit frac:  {med_unfit:.2f} (median)")
    print(f"  March fatigue:     {med_fat:.2f} (median)")
    print(f"  {PLAYER_SIDE + ' dead:':<18} {med_eng_dead:.0f} (median)")
    print(f"  {foe_side + ' dead:':<18} {med_fr_dead:.0f} (median)")
    print()


def _play(run, **kw):
    """Run an interactive game; leave quietly if the input ends or is interrupted."""
    try:
        run(**kw)
    except (EOFError, KeyboardInterrupt):
        print("\n  (Input ended — you leave the field. Nothing was saved.)")


def main():
    ap = argparse.ArgumentParser(description="MARCHLAND CLI")
    ap.add_argument("command", nargs="?", default="1415",
                    help="'tutorial' to start; '1415' for the chain demo; 'season' for a full season")
    ap.add_argument("--seeds", type=int, default=12,
                    help="Seed count for the 1415 chain demo")
    ap.add_argument("--out-dir", default=None,
                    help="Directory to save trace JSON files (1415 command)")
    ap.add_argument("--culture", default="harfleur_1415",
                    help="Culture module name for the season command")
    ap.add_argument("--seed", type=int, default=0,
                    help="RNG seed for the season or tutorial command")
    args = ap.parse_args()

    if args.command == "1415":
        if args.seeds < 1:
            ap.error("--seeds must be at least 1")
        run_1415(seeds=args.seeds, out_dir=args.out_dir)
    elif args.command == "season":
        from clients.cli.season import run_season, playable_cultures
        cultures = playable_cultures()
        if args.culture not in cultures:
            ap.error(f"the season cannot be played with culture '{args.culture}'. "
                     f"Playable: {', '.join(cultures)}. "
                     "(The escort culture is played with the 'tutorial' command.)")
        _play(run_season, culture_name=args.culture, seed=args.seed)
    elif args.command == "tutorial":
        from clients.cli.tutorial import run_tutorial
        _play(run_tutorial, seed=args.seed)
    else:
        print(f"Unknown command '{args.command}'. Use 'tutorial', '1415', or 'season'.",
              file=sys.stderr)
        sys.exit(1)
