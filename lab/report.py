"""MARCHLAND-Lab reporting: the Delbrück footer (charter §4).

No number leaves the lab naked. Every emitted figure or table carries: model
name + commit, runtime versions (with an off-pin warning when the runtime
differs from the Law 4 numpy pin), the seed set, an input-provenance line, and
the date. Graduated from Notebook 1's inline helper, per the charter punchlist.
"""
import datetime
import subprocess
import sys

import numpy as np

PINNED_NUMPY = "2.4.6"  # Law 4: golden hashes comparable only under this pin


def model_provenance() -> dict:
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"],
                               capture_output=True, text=True).stdout.strip()
        n_mod = len(dirty.splitlines()) if dirty else 0
    except Exception:
        commit, n_mod = "unknown", 0
    return dict(model="marchland-core",
                commit=commit + (f"+{n_mod}mod" if n_mod else ""),
                python=sys.version.split()[0], numpy=np.__version__,
                date=datetime.date.today().isoformat())


def delbruck_footer(inputs_desc: str, seeds: int) -> str:
    p = model_provenance()
    pin = "" if p["numpy"] == PINNED_NUMPY else \
        "  [OFF-PIN runtime: not hash-comparable to the repo baseline]"
    return (f"{p['model']} @ {p['commit']} | python {p['python']} numpy {p['numpy']}{pin} | "
            f"seeds 0..{seeds - 1} | inputs: {inputs_desc} | {p['date']}")
