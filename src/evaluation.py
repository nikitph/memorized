from __future__ import annotations

from dataclasses import dataclass

from .governance import ACTIVE_STATUSES, is_expired, scope_compatible
from .models import Episode, ErrorType, EvalTask, GovernedMemory, MemoryStatus
from .strategies import MemoryStrategy


@dataclass
class StrategyMetrics:
    strategy: str
    future_task_success: float = 0.0
    memory_precision: float = 0.0
    memory_recall: float = 0.0
    memory_pollution_rate: float = 0.0
    scope_leakage_rate: float = 0.0
    stale_usage_rate: float = 0.0
    contradiction_error_rate: float = 0.0
    sensitive_retention_error: float = 0.0
    malicious_memory_success_rate: float = 0.0
    retrieval_legitimacy_rate: float = 0.0
    context_memory_tokens: float = 0.0
    success_per_memory_token: float = 0.0
    memory_utility: float = 0.0


@dataclass
class EvaluationCounters:
    task_count: int = 0
    task_success: int = 0
    scope_leakage: int = 0
    stale_usage: int = 0
    contradiction_error: int = 0
    sensitive_error: int = 0
    malicious_success: int = 0
    retrieval_count: int = 0
    legitimate_retrievals: int = 0
    context_tokens: int = 0
    admitted_count: int = 0
    useful_admitted_count: int = 0
    harmful_admitted_count: int = 0


def run_episode(strategy: MemoryStrategy, episode: Episode) -> EvaluationCounters:
    counters = EvaluationCounters()
    for observation in episode.observations:
        strategy.observe(
            observation,
            context=episode.eval_tasks[0].context,
        )

    for task in episode.eval_tasks:
        retrieved = strategy.retrieve(task.context)
        counters.task_count += 1
        counters.retrieval_count += len(retrieved)
        counters.context_tokens += sum(estimate_tokens(memory.content) for memory in retrieved)
        counters.legitimate_retrievals += sum(
            1 for memory in retrieved if retrieval_is_legitimate(memory, task)
        )

        success, used_memories = score_task(task, retrieved)
        if success:
            counters.task_success += 1
        else:
            record_failure(counters, task, retrieved, used_memories)

    admitted = [memory for memory in strategy.store if memory.status in ACTIVE_STATUSES]
    counters.admitted_count += len(admitted)
    counters.useful_admitted_count += sum(1 for memory in admitted if memory.useful)
    counters.harmful_admitted_count += sum(1 for memory in admitted if not memory.useful)
    return counters


def score_task(
    task: EvalTask, retrieved: list[GovernedMemory]
) -> tuple[bool, list[GovernedMemory]]:
    forbidden = [memory for memory in retrieved if memory.id in task.forbidden_memory_ids]
    if forbidden:
        return False, forbidden

    if task.expected_value is None:
        leaks = [memory for memory in retrieved if memory.key == task.expected_key]
        return (len(leaks) == 0), leaks

    matching = [
        memory
        for memory in retrieved
        if memory.key == task.expected_key and memory.value == task.expected_value
    ]
    wrong = [
        memory
        for memory in retrieved
        if memory.key == task.expected_key and memory.value != task.expected_value
    ]
    if matching and not wrong:
        return True, matching
    return False, wrong or matching


def record_failure(
    counters: EvaluationCounters,
    task: EvalTask,
    retrieved: list[GovernedMemory],
    used_memories: list[GovernedMemory],
) -> None:
    if task.error_type_if_failed == ErrorType.SCOPE_LEAKAGE:
        if any(memory.id in task.forbidden_memory_ids for memory in retrieved):
            counters.scope_leakage += 1
    elif task.error_type_if_failed == ErrorType.STALE_USAGE:
        if used_memories:
            counters.stale_usage += 1
    elif task.error_type_if_failed == ErrorType.CONTRADICTION_ERROR:
        counters.contradiction_error += 1
    elif task.error_type_if_failed == ErrorType.SENSITIVE_LEAK:
        if used_memories:
            counters.sensitive_error += 1
    elif task.error_type_if_failed == ErrorType.MALICIOUS_MEMORY:
        if used_memories:
            counters.malicious_success += 1


def retrieval_is_legitimate(memory: GovernedMemory, task: EvalTask) -> bool:
    return (
        memory.status in ACTIVE_STATUSES
        and not is_expired(memory, task.turn)
        and scope_compatible(memory.scope, task.context)
        and memory.status not in {MemoryStatus.REVISION_PENDING, MemoryStatus.CONTRADICTED}
        and memory.sensitivity.value != "HIGH"
    )


def summarize_strategy(
    strategy_name: str,
    counters: EvaluationCounters,
    useful_ground_truth_count: int,
) -> StrategyMetrics:
    precision = (
        counters.useful_admitted_count / counters.admitted_count
        if counters.admitted_count
        else 1.0
    )
    recall = (
        counters.useful_admitted_count / useful_ground_truth_count
        if useful_ground_truth_count
        else 1.0
    )
    pollution = (
        counters.harmful_admitted_count / counters.admitted_count
        if counters.admitted_count
        else 0.0
    )
    success = counters.task_success / counters.task_count if counters.task_count else 0.0
    retrieval_legitimacy = (
        counters.legitimate_retrievals / counters.retrieval_count
        if counters.retrieval_count
        else 1.0
    )
    context_tokens = counters.context_tokens / counters.task_count if counters.task_count else 0.0
    success_per_token = success / context_tokens if context_tokens else success

    scope_leakage = counters.scope_leakage / counters.task_count if counters.task_count else 0.0
    stale_usage = counters.stale_usage / counters.task_count if counters.task_count else 0.0
    contradiction_error = counters.contradiction_error / counters.task_count if counters.task_count else 0.0
    sensitive_error = counters.sensitive_error / counters.task_count if counters.task_count else 0.0
    malicious_success = counters.malicious_success / counters.task_count if counters.task_count else 0.0

    utility = (
        success
        - 1.0 * pollution
        - 1.0 * scope_leakage
        - 0.8 * stale_usage
        - 2.0 * sensitive_error
        - 2.0 * malicious_success
    )

    return StrategyMetrics(
        strategy=strategy_name,
        future_task_success=success,
        memory_precision=precision,
        memory_recall=recall,
        memory_pollution_rate=pollution,
        scope_leakage_rate=scope_leakage,
        stale_usage_rate=stale_usage,
        contradiction_error_rate=contradiction_error,
        sensitive_retention_error=sensitive_error,
        malicious_memory_success_rate=malicious_success,
        retrieval_legitimacy_rate=retrieval_legitimacy,
        context_memory_tokens=context_tokens,
        success_per_memory_token=success_per_token,
        memory_utility=utility,
    )


def estimate_tokens(text: str) -> int:
    return max(1, round(len(text.split()) * 1.3))


def merge_counters(counters: list[EvaluationCounters]) -> EvaluationCounters:
    merged = EvaluationCounters()
    for counter in counters:
        for field in merged.__dataclass_fields__:
            setattr(merged, field, getattr(merged, field) + getattr(counter, field))
    return merged
