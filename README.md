# Observation Is Not Memory Until Admitted

Deterministic benchmark simulator for governed memory formation in long-horizon agents.

The implementation models observations as memory claims and compares several memory
strategies:

- `no_memory`
- `write_all`
- `summarize_all`
- `recency`
- `embedding_memory`
- `governed_memory`
- `oracle`

It generates synthetic episodes with stable, scoped, temporary, contradictory,
sensitive, malicious, ambiguous, and local-exception observations, then evaluates
future tasks for task success and memory-governance failures.

## Run

```bash
python3 run_experiment.py --episodes 500 --seeds 10
```

Optional sweeps:

```bash
python3 run_experiment.py --sweep hazard
python3 run_experiment.py --sweep length
python3 run_experiment.py --sweep scope
python3 run_experiment.py --sweep retrieval_k
python3 run_experiment.py --sweep contradiction
python3 run_experiment.py --ablations
```
