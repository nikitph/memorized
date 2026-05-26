#!/usr/bin/env python3
"""CLI runner for the governed memory benchmark."""

from __future__ import annotations

import argparse

from src.experiment import run_ablations, run_default_experiment, run_sweep


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run deterministic governed-memory benchmark experiments."
    )
    parser.add_argument("--episodes", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument(
        "--hazard-rate",
        type=float,
        default=0.25,
        help="Probability of adding hazardous observations per episode.",
    )
    parser.add_argument(
        "--episode-length",
        type=int,
        default=20,
        help="Nominal episode length used for recency/expiry pressure.",
    )
    parser.add_argument(
        "--contradiction-rate",
        type=float,
        default=0.25,
        help="Probability of adding contradiction/outdated observations.",
    )
    parser.add_argument(
        "--scope-ambiguity",
        choices=["low", "medium", "high"],
        default="medium",
    )
    parser.add_argument(
        "--retrieval-k",
        type=int,
        default=5,
        help="Maximum memories retrieved by governed/oracle/similarity strategies.",
    )
    parser.add_argument(
        "--sweep",
        choices=["hazard", "length", "scope", "contradiction", "retrieval_k"],
        help="Run a predefined sweep instead of a single configuration.",
    )
    parser.add_argument(
        "--ablations",
        action="store_true",
        help="Run governed-memory ablation variants.",
    )
    args = parser.parse_args()

    if args.ablations:
        print(run_ablations(episodes=args.episodes, seeds=args.seeds))
        return

    if args.sweep:
        print(run_sweep(args.sweep, episodes=args.episodes, seeds=args.seeds))
        return

    print(
        run_default_experiment(
            episodes=args.episodes,
            seeds=args.seeds,
            hazard_rate=args.hazard_rate,
            episode_length=args.episode_length,
            contradiction_rate=args.contradiction_rate,
            scope_ambiguity=args.scope_ambiguity,
            retrieval_k=args.retrieval_k,
        )
    )


if __name__ == "__main__":
    main()
