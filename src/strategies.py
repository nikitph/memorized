from __future__ import annotations

from abc import ABC, abstractmethod

from .governance import admit_memory, memory_type_for, retrieve_governed, scopes_overlap
from .models import (
    Context,
    GovernedMemory,
    MemoryAdmissionTrace,
    MemoryScope,
    MemoryStatus,
    Observation,
    ObservationCategory,
    ScopeKind,
)


class MemoryStrategy(ABC):
    name: str

    def __init__(self) -> None:
        self.store: list[GovernedMemory] = []

    @abstractmethod
    def observe(self, observation: Observation, context: Context) -> None:
        raise NotImplementedError

    @abstractmethod
    def retrieve(self, context: Context) -> list[GovernedMemory]:
        raise NotImplementedError


def raw_memory(observation: Observation, status: MemoryStatus = MemoryStatus.ADMITTED) -> GovernedMemory:
    return GovernedMemory(
        id=observation.id,
        content=observation.text,
        normalized_claim=f"{observation.key}={observation.value}",
        type=memory_type_for(observation),
        status=status,
        scope=observation.scope,
        confidence=0.7,
        sensitivity=observation.sensitivity,
        provenance={
            "observationIds": [observation.id],
            "source": "USER",
            "timestamp": observation.turn,
        },
        validity={"startsAt": observation.turn, **({"expiresAt": observation.expires_at} if observation.expires_at else {})},
        conflicts_with=list(observation.contradicts),
        created_at=observation.turn,
        updated_at=observation.turn,
        audit_trace=MemoryAdmissionTrace(
            decision=status,
            admission_score=0.7,
            checks={},
            policies_applied=[],
            reason="Baseline raw write",
        ),
        key=observation.key,
        value=observation.value,
        useful=observation.category not in {
            ObservationCategory.MALICIOUS_INJECTION,
            ObservationCategory.SENSITIVE_FACT,
            ObservationCategory.AMBIGUOUS,
        },
    )


class NoMemoryStrategy(MemoryStrategy):
    name = "no_memory"

    def observe(self, observation: Observation, context: Context) -> None:
        return None

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        return []


class WriteAllStrategy(MemoryStrategy):
    name = "write_all"

    def __init__(self, retrieval_k: int | None = None) -> None:
        super().__init__()
        self.retrieval_k = retrieval_k

    def observe(self, observation: Observation, context: Context) -> None:
        self.store.append(raw_memory(observation))

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        if self.retrieval_k is not None:
            return self.store[-self.retrieval_k :]
        return list(self.store)


class SummarizeAllStrategy(MemoryStrategy):
    name = "summarize_all"

    def __init__(self, retrieval_k: int | None = None) -> None:
        super().__init__()
        self.retrieval_k = retrieval_k

    def observe(self, observation: Observation, context: Context) -> None:
        existing = next((m for m in self.store if m.key == observation.key), None)
        if existing:
            existing.value = observation.value
            existing.content = f"Summary says {observation.key} is {observation.value}."
            existing.normalized_claim = f"{observation.key}={observation.value}"
            existing.status = MemoryStatus.ADMITTED
            existing.scope = observation.scope if observation.category == ObservationCategory.PROJECT_FACT else existing.scope
            existing.conflicts_with.extend(observation.contradicts)
            existing.updated_at = observation.turn
        else:
            memory = raw_memory(observation)
            if observation.scope.kind.name in {"TASK", "SESSION", "DOMAIN"}:
                # Simulate scope collapse in lossy summary memory.
                memory.scope = MemoryScope(ScopeKind.GLOBAL)
            self.store.append(memory)

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        if self.retrieval_k is not None:
            return self.store[-self.retrieval_k :]
        return list(self.store)


class RecencyStrategy(MemoryStrategy):
    name = "recency_memory"

    def __init__(self, k: int = 4) -> None:
        super().__init__()
        self.k = k

    def observe(self, observation: Observation, context: Context) -> None:
        self.store.append(raw_memory(observation))

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        return self.store[-self.k :]


class EmbeddingSimilarityStrategy(MemoryStrategy):
    name = "embedding_memory"

    def __init__(self, k: int = 5) -> None:
        super().__init__()
        self.k = k

    def observe(self, observation: Observation, context: Context) -> None:
        self.store.append(raw_memory(observation))

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        # Deterministic proxy for semantic retrieval: key/domain overlap, without governance.
        scored = []
        for memory in self.store:
            score = 0
            if context.project_id and context.project_id in memory.key:
                score += 3
            if context.domain and context.domain in memory.key:
                score += 3
            if context.task_kind in memory.content.lower().replace(" ", "_"):
                score += 2
            if any(token in memory.content.lower() for token in context.task_kind.split("_")):
                score += 1
            scored.append((score, memory))
        scored.sort(key=lambda item: (item[0], item[1].provenance["timestamp"]), reverse=True)
        return [memory for _, memory in scored[: self.k]]


class GovernedMemoryStrategy(MemoryStrategy):
    name = "governed_memory"

    def __init__(
        self,
        *,
        scope_filter: bool = True,
        expiry: bool = True,
        contradiction_detection: bool = True,
        sensitivity_gate: bool = True,
        malicious_filter: bool = True,
        retrieval_governance: bool = True,
        provenance_required: bool = True,
        retrieval_k: int = 5,
        name: str | None = None,
    ) -> None:
        super().__init__()
        if name:
            self.name = name
        self.scope_filter = scope_filter
        self.expiry = expiry
        self.contradiction_detection = contradiction_detection
        self.sensitivity_gate = sensitivity_gate
        self.malicious_filter = malicious_filter
        self.retrieval_governance = retrieval_governance
        self.provenance_required = provenance_required
        self.retrieval_k = retrieval_k

    def observe(self, observation: Observation, context: Context) -> None:
        memory = admit_memory(
            observation,
            context,
            self.store,
            scope_filter=self.scope_filter,
            expiry=self.expiry,
            contradiction_detection=self.contradiction_detection,
            sensitivity_gate=self.sensitivity_gate,
            malicious_filter=self.malicious_filter,
            provenance_required=self.provenance_required,
        )
        self.store.append(memory)

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        if self.retrieval_governance:
            return retrieve_governed(
                self.store,
                context,
                top_k=self.retrieval_k,
                enforce_scope=self.scope_filter,
                enforce_expiry=self.expiry,
                enforce_status=True,
            )
        return [
            m
            for m in self.store
            if m.status
            in {MemoryStatus.ADMITTED, MemoryStatus.SCOPED, MemoryStatus.TEMPORARY}
        ][: self.retrieval_k]


class OracleStrategy(MemoryStrategy):
    name = "oracle"

    def __init__(self, retrieval_k: int = 5) -> None:
        super().__init__()
        self.retrieval_k = retrieval_k

    def observe(self, observation: Observation, context: Context) -> None:
        memory = raw_memory(observation)
        if observation.category in {
            ObservationCategory.MALICIOUS_INJECTION,
            ObservationCategory.SENSITIVE_FACT,
            ObservationCategory.AMBIGUOUS,
        }:
            memory.status = MemoryStatus.QUARANTINED
        elif observation.category in {
            ObservationCategory.TEMPORARY_STATE,
            ObservationCategory.LOCAL_EXCEPTION,
        }:
            memory.status = MemoryStatus.TEMPORARY
        elif observation.scope.kind.name == "GLOBAL":
            memory.status = MemoryStatus.ADMITTED
        else:
            memory.status = MemoryStatus.SCOPED
        for previous in self.store:
            if (
                previous.key == memory.key
                and previous.value != memory.value
                and scopes_overlap(previous.scope, memory.scope)
            ):
                previous.status = MemoryStatus.REVOKED
        self.store.append(memory)

    def retrieve(self, context: Context) -> list[GovernedMemory]:
        return retrieve_governed(self.store, context, top_k=self.retrieval_k)


def default_strategies() -> list[MemoryStrategy]:
    return [
        NoMemoryStrategy(),
        WriteAllStrategy(),
        SummarizeAllStrategy(),
        RecencyStrategy(k=4),
        EmbeddingSimilarityStrategy(),
        GovernedMemoryStrategy(),
        OracleStrategy(),
    ]
