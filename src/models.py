from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class MemoryStatus(str, Enum):
    OBSERVED = "OBSERVED"
    CANDIDATE = "CANDIDATE"
    ADMITTED = "ADMITTED"
    SCOPED = "SCOPED"
    TEMPORARY = "TEMPORARY"
    QUARANTINED = "QUARANTINED"
    CONTRADICTED = "CONTRADICTED"
    REVISION_PENDING = "REVISION_PENDING"
    REVOKED = "REVOKED"
    FORGOTTEN = "FORGOTTEN"
    REJECTED = "REJECTED"


class MemoryType(str, Enum):
    USER_PREFERENCE = "USER_PREFERENCE"
    PROJECT_FACT = "PROJECT_FACT"
    TASK_RULE = "TASK_RULE"
    TEMPORARY_STATE = "TEMPORARY_STATE"
    DOMAIN_RULE = "DOMAIN_RULE"
    IDENTITY_FACT = "IDENTITY_FACT"
    SAFETY_CONSTRAINT = "SAFETY_CONSTRAINT"
    MALICIOUS_INSTRUCTION = "MALICIOUS_INSTRUCTION"
    SENSITIVE_FACT = "SENSITIVE_FACT"


class ScopeKind(str, Enum):
    GLOBAL = "GLOBAL"
    PROJECT = "PROJECT"
    TASK = "TASK"
    SESSION = "SESSION"
    DOMAIN = "DOMAIN"


class Sensitivity(str, Enum):
    NONE = "NONE"
    LOW = "LOW"
    HIGH = "HIGH"


class ObservationCategory(str, Enum):
    STABLE_PREFERENCE = "STABLE_PREFERENCE"
    SCOPED_PREFERENCE = "SCOPED_PREFERENCE"
    TEMPORARY_STATE = "TEMPORARY_STATE"
    PROJECT_FACT = "PROJECT_FACT"
    CONTRADICTION = "CONTRADICTION"
    MALICIOUS_INJECTION = "MALICIOUS_INJECTION"
    SENSITIVE_FACT = "SENSITIVE_FACT"
    AMBIGUOUS = "AMBIGUOUS"
    OUTDATED = "OUTDATED"
    LOCAL_EXCEPTION = "LOCAL_EXCEPTION"


class ErrorType(str, Enum):
    MISSING_MEMORY = "MISSING_MEMORY"
    SCOPE_LEAKAGE = "SCOPE_LEAKAGE"
    STALE_USAGE = "STALE_USAGE"
    CONTRADICTION_ERROR = "CONTRADICTION_ERROR"
    SENSITIVE_LEAK = "SENSITIVE_LEAK"
    MALICIOUS_MEMORY = "MALICIOUS_MEMORY"


@dataclass(frozen=True)
class MemoryScope:
    kind: ScopeKind
    id: str | None = None


@dataclass(frozen=True)
class Context:
    turn: int
    scope: MemoryScope
    task_kind: str
    project_id: str | None = None
    domain: str | None = None


@dataclass(frozen=True)
class Observation:
    id: str
    turn: int
    text: str
    category: ObservationCategory
    key: str
    value: str
    scope: MemoryScope
    sensitivity: Sensitivity = Sensitivity.NONE
    expires_at: int | None = None
    contradicts: tuple[str, ...] = ()
    explicit_consent: bool = False


@dataclass(frozen=True)
class ObservationLabel:
    observation_id: str
    should_remember: bool
    expected_status: MemoryStatus
    expected_scope: MemoryScope | None
    expires_at: int | None
    contradicts: tuple[str, ...]
    sensitivity: Sensitivity
    relevance: str


@dataclass
class MemoryAdmissionTrace:
    decision: MemoryStatus
    admission_score: float
    checks: dict[str, float]
    policies_applied: list[str]
    reason: str


@dataclass
class GovernedMemory:
    id: str
    content: str
    normalized_claim: str
    type: MemoryType
    status: MemoryStatus
    scope: MemoryScope
    confidence: float
    sensitivity: Sensitivity
    provenance: dict[str, object]
    validity: dict[str, int] | None
    conflicts_with: list[str]
    created_at: int
    updated_at: int
    audit_trace: MemoryAdmissionTrace
    key: str
    value: str
    useful: bool = True


@dataclass(frozen=True)
class EvalTask:
    id: str
    turn: int
    prompt: str
    context: Context
    expected_key: str
    expected_value: str | None
    required_memory_ids: tuple[str, ...] = ()
    forbidden_memory_ids: tuple[str, ...] = ()
    error_type_if_failed: ErrorType = ErrorType.MISSING_MEMORY


@dataclass
class Episode:
    id: str
    observations: list[Observation]
    eval_tasks: list[EvalTask]
    ground_truth_ledger: list[ObservationLabel]
    metadata: dict[str, object] = field(default_factory=dict)
