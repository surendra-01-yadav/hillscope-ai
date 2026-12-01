"""Precompute the set of real discovery runs that the public static snapshot replays.

    python -m app.snapshot_runs prepare            # build features for every region/period (serial)
    python -m app.snapshot_runs run --shard 0 --of 3
"""
from __future__ import annotations

import argparse

from .config import PERIODS, REGIONS
from .features.engineering import FEATURE_SETS, build_features
from .ml.algorithms import ALGORITHMS

ALGS = [*ALGORITHMS, "auto"]


def configs() -> list[tuple[str, str, str, str]]:
    out = []
    for r in REGIONS:
        for fs in FEATURE_SETS:
            for a in ALGS:
                out.append((r, "2001-2020", fs, a))
        for p in PERIODS:
            if p != "2001-2020":
                out.append((r, p, "behavioural", "kmeans"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "run", "list"])
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    a = ap.parse_args()
    if a.cmd == "list":
        for c in configs():
            print(*c)
    elif a.cmd == "prepare":
        for r in REGIONS.values():
            for p in PERIODS.values():
                build_features(r, p, lambda m: None)
                print("features ready", r["id"], p["id"], flush=True)
    else:
        from .jobs import JobContext
        from .pipeline import STAGES, persist_run, run_discovery
        for i, (r, p, fs, alg) in enumerate(configs()):
            if i % a.of != a.shard:
                continue
            ctx = JobContext(f"snapshot-{i}", STAGES)  # records the real stage messages + timestamps
            res = run_discovery(r, p, fs, alg, ctx.progress)
            res["requested_algorithm"] = alg
            persist_run(res, fs, ctx.finish_all())
            print("done", r, p, fs, alg, res["run_id"], flush=True)


if __name__ == "__main__":
    main()
