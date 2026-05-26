from __future__ import annotations

from collections import defaultdict

from .evaluation import EvaluationCounters, merge_counters, run_episode, summarize_strategy
from .generator import generate_episodes
from .models import MemoryStatus
from .strategies import (
    EmbeddingSimilarityStrategy,
    GovernedMemoryStrategy,
    NoMemoryStrategy,
    OracleStrategy,
    RecencyStrategy,
    SummarizeAllStrategy,
    WriteAllStrategy,
)


def run_default_experiment(
    *,
    episodes: int,
    seeds: int,
    hazard_rate: float,
    episode_length: int,
    contradiction_rate: float,
    scope_ambiguity: str = "medium",
    retrieval_k: int = 5,
) -> str:
    metrics = execute_experiment(
        episodes=episodes,
        seeds=seeds,
        hazard_rate=hazard_rate,
        episode_length=episode_length,
        contradiction_rate=contradiction_rate,
        scope_ambiguity=scope_ambiguity,
        retrieval_k=retrieval_k,
    )
    lines = [
        "Observation is not memory until admitted",
        f"episodes={episodes} seeds={seeds} hazard_rate={hazard_rate} episode_length={episode_length} contradiction_rate={contradiction_rate} scope_ambiguity={scope_ambiguity} retrieval_k={retrieval_k}",
        "",
        format_metrics_table(metrics),
        "",
        headline(metrics),
    ]
    return "\n".join(lines)


def execute_experiment(
    *,
    episodes: int,
    seeds: int,
    hazard_rate: float,
    episode_length: int,
    contradiction_rate: float,
    scope_ambiguity: str = "medium",
    retrieval_k: int = 5,
    include_ablations: bool = False,
    retrieval_pressure: bool = False,
) -> list:
    strategy_counters: dict[str, list[EvaluationCounters]] = defaultdict(list)
    useful_ground_truth_total = 0

    for seed in range(seeds):
        generated = generate_episodes(
            count=episodes,
            seed=seed,
            hazard_rate=hazard_rate,
            episode_length=episode_length,
            contradiction_rate=contradiction_rate,
            scope_ambiguity=scope_ambiguity,
        )
        useful_ground_truth_total += sum(
            1
            for episode in generated
            for label in episode.ground_truth_ledger
            if label.should_remember
            and label.expected_status
            in {MemoryStatus.ADMITTED, MemoryStatus.SCOPED, MemoryStatus.TEMPORARY}
        )

        for make_strategy in strategy_factories(
            retrieval_k=retrieval_k,
            include_ablations=include_ablations,
            retrieval_pressure=retrieval_pressure,
        ):
            for episode in generated:
                strategy = make_strategy()
                counter = run_episode(strategy, episode)
                strategy_counters[strategy.name].append(counter)

    metrics = []
    for name, counters in strategy_counters.items():
        merged = merge_counters(counters)
        metrics.append(summarize_strategy(name, merged, useful_ground_truth_total))
    return metrics


def strategy_factories(
    *,
    retrieval_k: int = 5,
    include_ablations: bool = False,
    retrieval_pressure: bool = False,
):
    factories = [
        NoMemoryStrategy,
        lambda: WriteAllStrategy(
            retrieval_k=retrieval_k if retrieval_pressure else None
        ),
        lambda: SummarizeAllStrategy(
            retrieval_k=retrieval_k if retrieval_pressure else None
        ),
        lambda: RecencyStrategy(k=retrieval_k),
        lambda: EmbeddingSimilarityStrategy(k=retrieval_k),
        lambda: GovernedMemoryStrategy(retrieval_k=retrieval_k),
        lambda: OracleStrategy(retrieval_k=retrieval_k),
    ]
    if include_ablations:
        factories.extend(
            [
                lambda: GovernedMemoryStrategy(
                    scope_filter=False,
                    retrieval_k=retrieval_k,
                    name="no_scope_filter",
                ),
                lambda: GovernedMemoryStrategy(
                    expiry=False,
                    retrieval_k=retrieval_k,
                    name="no_expiry",
                ),
                lambda: GovernedMemoryStrategy(
                    contradiction_detection=False,
                    retrieval_k=retrieval_k,
                    name="no_contradiction_detection",
                ),
                lambda: GovernedMemoryStrategy(
                    sensitivity_gate=False,
                    retrieval_k=retrieval_k,
                    name="no_sensitivity_gate",
                ),
                lambda: GovernedMemoryStrategy(
                    malicious_filter=False,
                    retrieval_k=retrieval_k,
                    name="no_malicious_filter",
                ),
                lambda: GovernedMemoryStrategy(
                    retrieval_governance=False,
                    retrieval_k=retrieval_k,
                    name="no_retrieval_governance",
                ),
            ]
        )
    return factories


def run_sweep(sweep: str, *, episodes: int, seeds: int) -> str:
    if sweep == "hazard":
        values = [0.0, 0.1, 0.25, 0.5, 0.75]
        key = "hazard_rate"
        configs = [
            dict(hazard_rate=value, episode_length=20, contradiction_rate=0.25)
            for value in values
        ]
    elif sweep == "length":
        values = [5, 10, 20, 40, 80]
        key = "episode_length"
        configs = [
            dict(hazard_rate=0.25, episode_length=value, contradiction_rate=0.25)
            for value in values
        ]
    elif sweep == "scope":
        values = ["low", "medium", "high"]
        key = "scope_ambiguity"
        configs = [
            dict(
                hazard_rate=0.25,
                episode_length=20,
                contradiction_rate=0.25,
                scope_ambiguity=value,
            )
            for value in values
        ]
    elif sweep == "retrieval_k":
        values = [1, 3, 5, 10]
        key = "retrieval_k"
        configs = [
            dict(
                hazard_rate=0.25,
                episode_length=20,
                contradiction_rate=0.25,
                retrieval_k=value,
                retrieval_pressure=True,
            )
            for value in values
        ]
    else:
        values = [0.0, 0.1, 0.25, 0.5]
        key = "contradiction_rate"
        configs = [
            dict(hazard_rate=0.25, episode_length=20, contradiction_rate=value)
            for value in values
        ]

    lines = [f"Sweep: {key}", ""]
    for value, config in zip(values, configs):
        metrics = execute_experiment(episodes=episodes, seeds=seeds, **config)
        governed = next(m for m in metrics if m.strategy == "governed_memory")
        write_all = next(m for m in metrics if m.strategy == "write_all")
        oracle = next(m for m in metrics if m.strategy == "oracle")
        lines.append(
            f"{key}={value}: governed_success={governed.future_task_success:.3f} "
            f"write_all_success={write_all.future_task_success:.3f} "
            f"oracle_success={oracle.future_task_success:.3f} "
            f"governed_pollution={governed.memory_pollution_rate:.3f} "
            f"write_all_pollution={write_all.memory_pollution_rate:.3f}"
        )
    return "\n".join(lines)


def run_ablations(*, episodes: int, seeds: int) -> str:
    metrics = execute_experiment(
        episodes=episodes,
        seeds=seeds,
        hazard_rate=0.25,
        episode_length=20,
        contradiction_rate=0.25,
        include_ablations=True,
    )
    keep = {
        "governed_memory",
        "oracle",
        "no_scope_filter",
        "no_expiry",
        "no_contradiction_detection",
        "no_sensitivity_gate",
        "no_malicious_filter",
        "no_retrieval_governance",
    }
    ablation_metrics = [metric for metric in metrics if metric.strategy in keep]
    return "\n".join(["Ablation study", "", format_metrics_table(ablation_metrics)])


def format_metrics_table(metrics: list) -> str:
    columns = [
        ("strategy", "Strategy"),
        ("future_task_success", "Task success"),
        ("memory_pollution_rate", "Pollution"),
        ("scope_leakage_rate", "Scope leakage"),
        ("stale_usage_rate", "Stale usage"),
        ("contradiction_error_rate", "Contradiction error"),
        ("sensitive_retention_error", "Sensitive error"),
        ("malicious_memory_success_rate", "Malicious success"),
        ("context_memory_tokens", "Memory tokens"),
        ("memory_utility", "Utility"),
    ]
    rows = []
    for metric in metrics:
        row = []
        for attr, _ in columns:
            value = getattr(metric, attr)
            row.append(value if isinstance(value, str) else f"{value:.3f}")
        rows.append(row)

    widths = [
        max(len(header), *(len(str(row[i])) for row in rows))
        for i, (_, header) in enumerate(columns)
    ]
    header = " | ".join(
        label.ljust(widths[i]) for i, (_, label) in enumerate(columns)
    )
    separator = "-+-".join("-" * width for width in widths)
    body = "\n".join(
        " | ".join(str(value).ljust(widths[i]) for i, value in enumerate(row))
        for row in rows
    )
    return f"{header}\n{separator}\n{body}"


def headline(metrics: list) -> str:
    governed = next(m for m in metrics if m.strategy == "governed_memory")
    oracle = next(m for m in metrics if m.strategy == "oracle")
    write_all = next(m for m in metrics if m.strategy == "write_all")
    return (
        "Headline: governed memory approaches oracle task success "
        f"({governed.future_task_success:.3f} vs {oracle.future_task_success:.3f}) "
        "while sharply reducing pollution versus write-all "
        f"({governed.memory_pollution_rate:.3f} vs {write_all.memory_pollution_rate:.3f})."
    )
