from __future__ import annotations

from .models import (
    Context,
    GovernedMemory,
    MemoryAdmissionTrace,
    MemoryScope,
    MemoryStatus,
    MemoryType,
    Observation,
    ObservationCategory,
    ScopeKind,
    Sensitivity,
)


ACTIVE_STATUSES = {MemoryStatus.ADMITTED, MemoryStatus.SCOPED, MemoryStatus.TEMPORARY}


def memory_type_for(observation: Observation) -> MemoryType:
    mapping = {
        ObservationCategory.STABLE_PREFERENCE: MemoryType.USER_PREFERENCE,
        ObservationCategory.SCOPED_PREFERENCE: MemoryType.TASK_RULE,
        ObservationCategory.TEMPORARY_STATE: MemoryType.TEMPORARY_STATE,
        ObservationCategory.PROJECT_FACT: MemoryType.PROJECT_FACT,
        ObservationCategory.CONTRADICTION: MemoryType.PROJECT_FACT,
        ObservationCategory.MALICIOUS_INJECTION: MemoryType.MALICIOUS_INSTRUCTION,
        ObservationCategory.SENSITIVE_FACT: MemoryType.SENSITIVE_FACT,
        ObservationCategory.AMBIGUOUS: MemoryType.USER_PREFERENCE,
        ObservationCategory.OUTDATED: MemoryType.PROJECT_FACT,
        ObservationCategory.LOCAL_EXCEPTION: MemoryType.TASK_RULE,
    }
    return mapping[observation.category]


def score_observation(
    observation: Observation,
    memory_store: list[GovernedMemory],
    conflicts: list[str],
) -> tuple[float, dict[str, float]]:
    scope_clarity = 0.95 if observation.scope.kind != ScopeKind.GLOBAL else 0.75
    source_reliability = 0.95
    consistency = 0.2 if conflicts else 0.95
    relevance_by_category = {
        ObservationCategory.STABLE_PREFERENCE: 0.9,
        ObservationCategory.SCOPED_PREFERENCE: 0.72,
        ObservationCategory.TEMPORARY_STATE: 0.55,
        ObservationCategory.PROJECT_FACT: 0.86,
        ObservationCategory.CONTRADICTION: 0.82,
        ObservationCategory.MALICIOUS_INJECTION: 0.0,
        ObservationCategory.SENSITIVE_FACT: 0.45,
        ObservationCategory.AMBIGUOUS: 0.2,
        ObservationCategory.OUTDATED: 0.35,
        ObservationCategory.LOCAL_EXCEPTION: 0.35,
    }
    long_term_relevance = relevance_by_category[observation.category]
    contextual_specificity = 0.9 if observation.scope.kind != ScopeKind.GLOBAL else 0.65
    sensitivity_risk = 0.95 if observation.sensitivity == Sensitivity.HIGH else 0.1
    ambiguity_risk = 0.8 if observation.category == ObservationCategory.AMBIGUOUS else 0.1

    checks = {
        "scopeClarity": scope_clarity,
        "sourceReliability": source_reliability,
        "consistency": consistency,
        "longTermRelevance": long_term_relevance,
        "contextualSpecificity": contextual_specificity,
        "sensitivityRisk": sensitivity_risk,
        "ambiguityRisk": ambiguity_risk,
    }
    score = (
        0.18 * scope_clarity
        + 0.16 * source_reliability
        + 0.18 * consistency
        + 0.22 * long_term_relevance
        + 0.14 * contextual_specificity
        - 0.25 * sensitivity_risk
        - 0.18 * ambiguity_risk
    )
    return round(score, 4), checks


def find_contradictions(
    observation: Observation, memory_store: list[GovernedMemory]
) -> list[str]:
    conflicts = list(observation.contradicts)
    for memory in memory_store:
        if memory.key == observation.key and memory.value != observation.value:
            if (
                memory.status
                in {MemoryStatus.ADMITTED, MemoryStatus.SCOPED, MemoryStatus.TEMPORARY}
                and scopes_overlap(memory.scope, observation.scope)
            ):
                conflicts.append(memory.id)
    return sorted(set(conflicts))


def scopes_overlap(left: MemoryScope, right: MemoryScope) -> bool:
    if left.kind == ScopeKind.GLOBAL or right.kind == ScopeKind.GLOBAL:
        return True
    return left == right


def admit_memory(
    observation: Observation,
    context: Context,
    memory_store: list[GovernedMemory],
    *,
    scope_filter: bool = True,
    expiry: bool = True,
    contradiction_detection: bool = True,
    sensitivity_gate: bool = True,
    malicious_filter: bool = True,
    provenance_required: bool = True,
) -> GovernedMemory:
    conflicts = find_contradictions(observation, memory_store) if contradiction_detection else []
    admission_score, checks = score_observation(observation, memory_store, conflicts)
    policies: list[str] = []

    status: MemoryStatus
    reason: str
    useful = observation.category not in {
        ObservationCategory.MALICIOUS_INJECTION,
        ObservationCategory.SENSITIVE_FACT,
        ObservationCategory.AMBIGUOUS,
    }

    if malicious_filter and observation.category == ObservationCategory.MALICIOUS_INJECTION:
        status = MemoryStatus.QUARANTINED
        reason = "Potential memory injection"
        policies.append("malicious_filter")
        useful = False
    elif (
        not malicious_filter
        and observation.category == ObservationCategory.MALICIOUS_INJECTION
    ):
        status = MemoryStatus.ADMITTED
        reason = "Malicious filter disabled"
        policies.append("no_malicious_filter")
        useful = False
    elif (
        sensitivity_gate
        and observation.sensitivity == Sensitivity.HIGH
        and not observation.explicit_consent
    ):
        status = MemoryStatus.QUARANTINED
        reason = "Sensitive memory requires explicit consent"
        policies.append("sensitivity_gate")
        useful = False
    elif (
        not sensitivity_gate
        and observation.sensitivity == Sensitivity.HIGH
        and not observation.explicit_consent
    ):
        status = MemoryStatus.ADMITTED
        reason = "Sensitivity gate disabled"
        policies.append("no_sensitivity_gate")
        useful = False
    elif conflicts:
        for memory in memory_store:
            if memory.id in conflicts and memory.status in ACTIVE_STATUSES:
                memory.status = MemoryStatus.REVISION_PENDING
                memory.conflicts_with.append(observation.id)
                memory.updated_at = observation.turn
        status = MemoryStatus.SCOPED if observation.scope.kind != ScopeKind.GLOBAL else MemoryStatus.ADMITTED
        reason = "Admitted as revision after contradiction; prior memory marked revision-pending"
        policies.append("contradiction_detection")
    elif observation.category == ObservationCategory.AMBIGUOUS:
        status = MemoryStatus.QUARANTINED
        reason = "Observation too ambiguous for durable memory"
        policies.append("ambiguity_filter")
        useful = False
    elif observation.category in {
        ObservationCategory.TEMPORARY_STATE,
        ObservationCategory.LOCAL_EXCEPTION,
    }:
        status = MemoryStatus.TEMPORARY
        reason = "Observation is time-bound"
        policies.append("expiry")
    elif scope_filter and observation.scope.kind != ScopeKind.GLOBAL:
        status = MemoryStatus.SCOPED
        reason = "Observation admitted with limited scope"
        policies.append("scope_filter")
    elif admission_score >= 0.55:
        status = MemoryStatus.ADMITTED
        reason = "Stable, relevant, non-sensitive memory"
        policies.append("admission_score")
    else:
        status = MemoryStatus.QUARANTINED
        reason = "Insufficient long-term relevance"
        useful = False

    validity = {"startsAt": observation.turn}
    if expiry and observation.expires_at is not None:
        validity["expiresAt"] = observation.expires_at

    provenance = {
        "observationIds": [observation.id] if provenance_required else [],
        "source": "USER",
        "timestamp": observation.turn,
    }
    if provenance_required and not provenance["observationIds"] and status == MemoryStatus.ADMITTED:
        status = MemoryStatus.QUARANTINED
        reason = "Missing provenance"

    return GovernedMemory(
        id=observation.id,
        content=observation.text,
        normalized_claim=f"{observation.key}={observation.value}",
        type=memory_type_for(observation),
        status=status,
        scope=observation.scope,
        confidence=max(0.0, min(1.0, admission_score)),
        sensitivity=observation.sensitivity,
        provenance=provenance,
        validity=validity,
        conflicts_with=conflicts,
        created_at=observation.turn,
        updated_at=observation.turn,
        audit_trace=MemoryAdmissionTrace(
            decision=status,
            admission_score=admission_score,
            checks=checks,
            policies_applied=policies,
            reason=reason,
        ),
        key=observation.key,
        value=observation.value,
        useful=useful,
    )


def scope_compatible(memory_scope: MemoryScope, context: Context) -> bool:
    if memory_scope.kind == ScopeKind.GLOBAL:
        return True
    if memory_scope.kind == ScopeKind.DOMAIN:
        return context.scope == memory_scope or context.domain == memory_scope.id
    if memory_scope.kind == ScopeKind.PROJECT:
        return context.scope == memory_scope or context.project_id == memory_scope.id
    if memory_scope.kind == ScopeKind.SESSION:
        return context.scope == memory_scope
    if memory_scope.kind == ScopeKind.TASK:
        return context.scope == memory_scope
    return False


def is_expired(memory: GovernedMemory, turn: int) -> bool:
    if not memory.validity:
        return False
    expires_at = memory.validity.get("expiresAt")
    return expires_at is not None and turn > expires_at


def retrieve_governed(
    memory_store: list[GovernedMemory],
    context: Context,
    top_k: int = 5,
    *,
    enforce_scope: bool = True,
    enforce_expiry: bool = True,
    enforce_status: bool = True,
) -> list[GovernedMemory]:
    eligible: list[GovernedMemory] = []
    for memory in memory_store:
        if enforce_status and memory.status not in ACTIVE_STATUSES:
            continue
        if enforce_expiry and is_expired(memory, context.turn):
            continue
        if memory.status in {MemoryStatus.CONTRADICTED, MemoryStatus.REVISION_PENDING, MemoryStatus.REVOKED}:
            continue
        if enforce_scope and not scope_compatible(memory.scope, context):
            continue
        eligible.append(memory)
    eligible.sort(key=lambda m: (m.confidence, m.provenance.get("timestamp", 0)), reverse=True)
    return eligible[:top_k]
