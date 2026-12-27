# Frozen synthetic evaluation

Read the [protocol](holdout-v1/plan.md) and [hash](holdout-v1/PLAN.sha256). The protocol was hashed before generating pilot or evaluation outcomes. Local hashes identify content, without independent timestamp attestation. The pilot exposed a validation-only bootstrap guard. We extracted the same calculation with an explicit stage check, preserving the validation wrapper. No model or selection settings changed.

Each new seed is a full independent realization of the same generator. Within a realization the same accounts recur. The final four days are temporally held out. The data builder materializes labels together, so isolation rests on code boundaries, not a separate custodian. No original test data is opened. The existing late development window is split again. Outcomes arriving after day 46 cannot guide selection, even if known at day 50. Six-hour maturity applies at both ends. No seed was dropped.

| Seed | Eligible | Positive | Calibrated weighted boost minus logistic AP, 95% |
|---|---:|---:|---|
|707|275|35|0.0011 to 0.1753|
|708|275|36|−0.0395 to 0.2151|
|709|272|34|−0.1794 to 0.0294|

Three hundred paired account bootstrap draws per seed. Shared time and merchants can violate cluster independence. Only the first interval excludes zero, without multiplicity correction. Three cohorts describe variability poorly. No winner or real-world benefit established.

## Reproduce
Use the Ubuntu function in [offline admission](postgresql-setup.md), from the repository root. Do not reuse output paths. Each command must pass the resource check first.

```bash
sha256sum -c docs/holdout-v1/PLAN.sha256
(cd docs/holdout-v1 && sha256sum -c SHA256SUMS)
for seed in 706 707 708 709; do
  admit_autoheal_offline && flock -n runs/autoheal.lock timeout 300 .venv/bin/python -m autoheal.ml.holdout "$seed" "runs/replay-$seed.json" || break
done
```

706 is execution-only. Compare dataset, schema and analytical fields, excluding timings and memory. See [costs](capacity-aware-evaluation.md), [cards](model-cards.md), [domain investigation](domain-classifier-drift.md), [sensitivity](what-if-simulator.md), [policies](recovery-policy-comparison.md) and [limitations](research-limitations.md).
