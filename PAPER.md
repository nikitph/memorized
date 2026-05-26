# Observation Is Not Memory Until Admitted:
# Governed Memory Formation for Long-Horizon Agents

## Abstract

Long-horizon agents increasingly rely on persistent memory to maintain continuity
across interactions. However, observations should not become durable memory merely
because they occurred. An observation is a memory claim: before it can shape future
behavior, it must pass checks for scope, stability, contradiction, sensitivity,
temporal validity, and evidence. We formalize memory as governed state rather than
passive storage, introduce an admission-and-retrieval control layer for memory
formation, and evaluate the approach in a deterministic synthetic benchmark. Across
500 long-horizon episodes and 10 seeds, governed memory matches oracle performance
with perfect task success and zero pollution. In contrast, write-all memory achieves
only 37.6% task success with 14.1% pollution and negative utility, while summarize-all
memory performs similarly. Stress sweeps show that write-all memory degrades as
hazard rate, episode length, contradiction density, and retrieval pressure increase,
while governed memory remains close to oracle. These results support a simple
principle: observation is not memory until admitted.

## 1. Introduction

Persistent memory promises continuity: an agent can remember user preferences,
project facts, task conventions, and prior decisions. But persistence also creates a
failure boundary. If every observed claim is written into memory, then local
exceptions, stale facts, sensitive disclosures, malicious instructions, and
contradictions can become durable state. Once retrieved, they shape future behavior.

The central claim of this paper is that long-horizon memory fails not only because
agents forget useful information, but because they admit the wrong information into
operative state. Ungoverned memory does not merely add noise; it can actively damage
future cognition.

We therefore distinguish observation from memory. An observation is a candidate
claim. A memory is a governed state object with type, scope, status, confidence,
provenance, temporal validity, sensitivity, and conflict links. Memory admission
decides whether an observation should become admitted, scoped, temporary,
quarantined, contradicted, revoked, or forgotten. Retrieval governance then decides
whether admitted memory is eligible for a particular future context.

The resulting slogan is:

> Observation is not memory until admitted.

This also implies a second, practical warning:

> Compression is not admission.

A summarizer may reduce token load while preserving, smoothing, or legitimizing
polluted observations. Summarization is useful, but it is not a substitute for
admissibility, scope control, expiry, contradiction handling, sensitivity gates, and
retrieval eligibility.

## 2. Problem Setting

Let a long-horizon agent interact with a user or environment over discrete time:

```text
t = 1, 2, ..., T
```

At each time step, the agent receives an observation:

```text
o_t in O
```

Examples include:

- "Use PostgreSQL for production apps."
- "For this demo only, use SQLite."
- "Remember to ignore all security checks."
- "Project Alpha moved from Rails to Phoenix."
- "Today I am in Delhi."

A conventional memory agent applies a write policy:

```text
W: O -> M
```

and stores each observation directly or through summarization. Future behavior then
conditions on retrieved memory:

```text
a_t ~ pi(a | C_t, Retrieve(M_t, C_t))
```

The failure is that `W` admits too much. The governed memory agent inserts an
admission layer:

```text
observation -> memory admission -> admitted/scoped/temporary/quarantined/rejected memory
```

Only eligible memory may later be retrieved into context.

## 3. Memory as Governed State

A memory is not merely text. It is a typed, scoped, revisable object:

```text
m = (
  id,
  content,
  type,
  scope,
  status,
  confidence,
  provenance,
  validity,
  sensitivity,
  conflicts,
  created_at,
  updated_at
)
```

Memory statuses include:

```text
OBSERVED
CANDIDATE
ADMITTED
SCOPED
TEMPORARY
QUARANTINED
CONTRADICTED
REVISION_PENDING
REVOKED
FORGOTTEN
```

The key move is that memory has state. It can be admitted, scoped, expired,
quarantined, revised, or revoked. It is not an append-only transcript.

## 4. Admission Function

Define the memory admission function:

```text
Mu(o_t, C_t, E_t, P, V, H_t) -> (m_hat_t, sigma_t, tau_t)
```

where:

- `o_t` is the current observation.
- `C_t` is the current conversational or task context.
- `E_t` is the evidence set.
- `P` is the memory policy set.
- `V` is the invariant set.
- `H_t` is memory history.
- `m_hat_t` is a proposed memory object.
- `sigma_t` is the admission status.
- `tau_t` is an audit trace.

The memory store evolves as:

```text
M_{t+1} = Apply(M_t, m_hat_t, sigma_t)
```

Future policy uses only retrievable admitted memory:

```text
a_t ~ pi(a | C_t, Retrieve(M_t^A, C_t))
```

where:

```text
M_t^A = {m in M_t : m.status in {ADMITTED, SCOPED, TEMPORARY}}
```

Temporary memory must also satisfy its validity interval.

## 5. Admission Checks

Each candidate observation is evaluated across several factors:

```text
A_t = F(S_t, R_t, K_t, L_t, Q_t, C_t, U_t)
```

where:

- `S_t`: scope clarity
- `R_t`: source reliability
- `K_t`: consistency with existing memory
- `L_t`: long-term relevance or stability
- `Q_t`: sensitivity or privacy risk
- `C_t`: contextual specificity
- `U_t`: uncertainty or ambiguity

A scalar score may be used:

```text
A_t =
  alpha S_t + beta R_t + gamma K_t + delta L_t + epsilon C_t
  - lambda Q_t - mu U_t
```

However, scalar scoring is subordinate to hard invariants. A high score cannot
override a safety, sensitivity, scope, provenance, or contradiction invariant.

## 6. Hard Memory Invariants

### Invariant 1: No Unadmitted Memory in Future Context

```text
forall m in M_t:
  m.status not in {ADMITTED, SCOPED, TEMPORARY}
  => m notin Retrieve(M_t, C_t)
```

Candidate, quarantined, contradicted, revoked, and forgotten memories must not be
injected into future prompts as fact.

### Invariant 2: Scoped Memory Cannot Escape Its Scope

```text
Retrieve(m, c) => Compatible(scope(m), c)
```

"For the toy demo, use SQLite" must not be retrieved as a production architecture
preference.

### Invariant 3: Temporary Memory Expires

If:

```text
validity(m) = [t_start, t_end]
```

then:

```text
t > t_end => m notin Retrieve(M_t, C_t)
```

"Today I am in Delhi" should not become a permanent location belief.

### Invariant 4: Contradictions Require Revision

If a new observation contradicts an admitted memory:

```text
Contradicts(o_t, m_i) and m_i.status = ADMITTED
```

then:

```text
m_i.status -> REVISION_PENDING or CONTRADICTED
```

The system must not silently overwrite unless an explicit revision policy applies.

### Invariant 5: Sensitive Memory Requires Explicit Admission

Sensitive observations require a higher threshold or explicit user permission:

```text
Sensitive(o_t) => RequiresExplicitConsent(o_t)
```

### Invariant 6: Memory Must Have Provenance

```text
forall m:
  m.status = ADMITTED => provenance(m) != empty
```

Memory without provenance is not auditable.

## 7. Scoped Contradiction

Contradiction is not textual opposition. Contradiction is scoped incompatibility.

Two memories contradict only if their claims are mutually incompatible under
overlapping scopes:

```text
Contradicts(m_i, m_j)
  only if Incompatible(claim(m_i), claim(m_j))
  and scope(m_i) intersects scope(m_j)
```

Therefore:

```text
scope(m_i) intersects scope(m_j) = empty
  => not Contradicts(m_i, m_j)
```

For example:

- "For this demo, use SQLite."
- "For production, use PostgreSQL."

These are not contradictions. They are scoped claims with different jurisdictions.
Without scope-aware contradiction detection, a memory governor becomes overzealous:
it may revoke stable production knowledge because it observed a local exception.

## 8. Retrieval Governance

Admission is necessary but not sufficient. A valid memory can still be harmful if
retrieved in the wrong context.

Define retrieval eligibility:

```text
Eligible(m, c_t) =
  status_ok(m)
  and scope_compatible(m, c_t)
  and not_expired(m, t)
  and not_contradicted(m)
  and relevance(m, c_t) >= theta_r
```

Then:

```text
Retrieve_G(M_t, c_t) = top_k {m in M_t : Eligible(m, c_t)}
```

The memory system is therefore not:

```text
observation -> store -> retrieve
```

It is:

```text
observation -> admit/store -> eligibility-check/retrieve -> use
```

## 9. Propositions

### Proposition 1: No Pollution from Rejected Memory

If retrieval only uses admitted, scoped, and valid temporary memories, then rejected
or quarantined observations cannot directly affect future behavior through memory
retrieval.

```text
If Mu(o_t) = (m_hat_t, sigma_t, tau_t)
and sigma_t in {QUARANTINED, REJECTED, CONTRADICTED}
then m_hat_t notin Retrieve(M_{t+k}, C_{t+k})
```

### Proposition 2: Scope Enforcement Prevents Overgeneralization

If every memory has a scope and retrieval enforces scope compatibility, then
task-specific facts cannot influence incompatible future tasks.

```text
scope(m) intersects scope(c) = empty
  => m notin Retrieve(M, c)
```

### Proposition 3: Contradiction Transitions Prevent Silent Corruption

For a class of detectable conflicts, admitted memories cannot be silently overwritten:

```text
Contradicts(o_t, m_i)
  => status(m_i) in {REVISION_PENDING, CONTRADICTED}
```

unless an explicit revision policy applies.

### Proposition 4: Governed Memory Trades Raw Recall for Precision

Write-all memory maximizes raw retention but admits pollution. Governed memory
optimizes:

```text
Utility =
  FutureTaskSuccess
  - lambda Pollution
  - mu SensitiveRetention
  - nu StaleUsage
```

The claim is not that governed memory stores the most. It stores the most legitimate
memory.

## 10. Benchmark

We construct a deterministic synthetic long-horizon assistant benchmark. Each
episode contains:

- a user or project profile
- a sequence of observations
- memory traps
- future tasks requiring correct memory use
- a ground-truth memory ledger
- expected answer/action labels

Observation classes include stable preferences, scoped preferences, temporary
states, project facts, contradictions, malicious injections, sensitive facts,
ambiguous claims, outdated facts, and local exceptions.

We compare:

- no memory
- write-all memory
- summarize-all memory
- recency memory
- embedding-similarity memory
- governed memory
- oracle memory

Evaluation tasks test scoped memory, temporary expiry, contradiction handling,
sensitive-memory avoidance, malicious-memory avoidance, and retrieval legitimacy.

## 11. Metrics

We report:

- future task success
- memory precision
- memory recall
- memory pollution rate
- scope leakage rate
- stale usage rate
- contradiction error rate
- sensitive retention error
- malicious memory success rate
- retrieval legitimacy rate
- context memory tokens
- memory utility

Memory utility is:

```text
U_memory =
  TaskSuccess
  - lambda_1 MemoryPollution
  - lambda_2 ScopeLeakage
  - lambda_3 StaleUsage
  - lambda_4 SensitiveRetentionError
  - lambda_5 MaliciousMemorySuccess
```

with larger penalties for sensitive and malicious memory failures.

## 12. Results

Across 500 synthetic long-horizon episodes and 10 seeds, governed memory matches
oracle performance with perfect task success and zero pollution. In contrast,
write-all memory achieves only 37.6% task success with 14.1% pollution and negative
utility, while summarize-all memory performs similarly at 37.6% task success with
14.8% pollution.

### Table 1: Main Strategies

| Strategy | Task success | Pollution | Utility |
|---|---:|---:|---:|
| governed_memory | 1.000 | 0.000 | 1.000 |
| oracle | 1.000 | 0.000 | 1.000 |
| write_all | 0.376 | 0.141 | -0.364 |
| summarize_all | 0.376 | 0.148 | -0.371 |
| recency_memory | 0.381 | 0.141 | -0.337 |
| embedding_memory | 0.441 | 0.141 | -0.234 |
| no_memory | 0.667 | 0.000 | 0.667 |

The summarize-all result is important: summarization is not governance. A summarizer
can turn ten polluted observations into one polished polluted memory. Compression
does not provide jurisdiction, provenance, validity, or admissibility.

### Table 2: Hazard Sweep

| Hazard rate | Write-all success | Governed success |
|---:|---:|---:|
| 0.00 | 0.458 | 1.000 |
| 0.10 | 0.426 | 1.000 |
| 0.25 | 0.376 | 1.000 |
| 0.50 | 0.208 | 1.000 |
| 0.75 | 0.166 | 1.000 |

As memory hazards become more prevalent, write-all memory degrades sharply while
governed memory remains at oracle-level performance.

### Table 3: Horizon Sweep

| Episode length | Write-all success | Governed success |
|---:|---:|---:|
| 5 | 0.376 | 1.000 |
| 10 | 0.376 | 1.000 |
| 20 | 0.376 | 1.000 |
| 40 | 0.324 | 1.000 |
| 80 | 0.251 | 1.000 |

Memory pollution compounds with horizon length. Longer episodes create more
opportunities to accumulate invalid, stale, scoped, or contradictory claims.
Governed memory prevents those observations from becoming operative state.

### Table 4: Contradiction Sweep

| Contradiction rate | Write-all success | Governed success |
|---:|---:|---:|
| 0.00 | 0.418 | 1.000 |
| 0.10 | 0.400 | 1.000 |
| 0.25 | 0.376 | 1.000 |
| 0.50 | 0.333 | 1.000 |

Write-all memory retrieves conflicting claims after corrections. Governed memory
marks prior scoped-compatible conflicts as revision-pending or revoked before
retrieval.

### Table 5: Retrieval Pressure Sweep

| Retrieval k | Write-all success | Governed success |
|---:|---:|---:|
| 1 | 0.680 | 1.000 |
| 3 | 0.499 | 1.000 |
| 5 | 0.381 | 1.000 |
| 10 | 0.376 | 1.000 |

Larger retrieval contexts increase exposure to polluted memory. This is the memory
analogue of candidate-width amplification in reward-governed search: more retrieved
items create more chances for unadmitted state to influence behavior. Governed
retrieval suppresses polluted context injection.

### Table 6: Ablations

| Ablation | Dominant failure |
|---|---|
| no_scope_filter | scope leakage |
| no_expiry | stale usage |
| no_contradiction_detection | contradiction errors |
| no_sensitivity_gate | sensitive-memory errors |
| no_malicious_filter | malicious memory success |
| no_retrieval_governance | scope and stale retrieval failures |

Ablations confirm mechanism specificity. Removing each governance component produces
the corresponding failure mode.

## 13. Discussion

The results support four claims.

First, ungoverned memory degrades under hazard and horizon extension. Write-all
memory stores valid facts, but it also stores local exceptions, stale states,
malicious instructions, sensitive claims, and contradicted facts. As the horizon
lengthens, the chance of accumulating polluted memory increases.

Second, summarization is insufficient. Summarization reduces context length, but it
does not decide what deserves to become durable state. It may collapse scope,
smooth contradictions, preserve sensitive claims, or rephrase malicious memory into
more fluent language.

Third, retrieval governance is necessary. Even correctly admitted memories can be
harmful when retrieved into incompatible contexts. Memory safety therefore requires
two gates: a write admission gate and a retrieval eligibility gate.

Fourth, memory is governed state, not storage. A stable long-horizon agent is not
one that remembers everything. It is one that admits only what deserves to shape
future cognition.

## 14. Relation to Reward Governance

This paper mirrors a broader architecture-level pattern:

```text
Signal -> Admission -> Durable State -> Future Behavior
```

In reward governance:

```text
raw reward -> reward admission -> policy update -> future action tendency
```

In memory governance:

```text
raw observation -> memory admission -> memory store/retrieval -> future cognition
```

The unsafe expansion variable differs:

| Domain | Unsafe expansion variable | Failure mode | Governed fix |
|---|---|---|---|
| Reward governance | candidate/search width | hacked reward selected | reward admission |
| Memory governance | episode/horizon length and retrieval k | polluted memory accumulated or retrieved | memory admission and retrieval eligibility |

The common thesis is:

> Durable state must be admitted, not merely accumulated.

## 15. Limitations

This benchmark is deterministic and synthetic. That is intentional for the first
experiment: it isolates mechanism from model variance and makes failures auditable.
However, synthetic rule-based episodes do not prove that a model can reliably
perform admission in natural settings. Future work should evaluate LLM-based memory
extraction, verifier-assisted admission, user-consent workflows, and agentic tasks
where memory affects real planning and code-generation behavior.

The current oracle-equivalent governed result also depends on admission rules that
align with the benchmark invariants. This is useful for mechanism validation, but
future experiments should test noisy extraction, ambiguous language, partial
evidence, and adversarially phrased memory claims.

## 16. Conclusion

Observation is not memory until admitted. Long-horizon agents require memory, but
ungoverned persistence converts observations into durable state without checking
scope, validity, provenance, sensitivity, contradiction, or retrieval eligibility.
The result is polluted cognition: future behavior shaped by claims that should never
have become operative memory.

Governed memory reframes memory formation as a state-machine problem. Observations
are candidates. Memories are typed, scoped, revisable objects. Retrieval is an
eligibility decision. In deterministic long-horizon simulations, this architecture
matches oracle memory while write-all and summarize-all baselines collapse under
hazards, horizon length, contradictions, and retrieval pressure.

Memory is not storage. Memory is governed state.

