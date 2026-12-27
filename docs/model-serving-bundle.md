# Research CPU scoring bundle v1

Step 65 persisted the tree but the tree consumes transformed columns. A raw observation needs the fitted training medians, missing indicators, categorical vocabulary, ordering and the sigmoid map that turns a raw probability into the thresholded risk score. Keeping only trees would silently change predictions after a restart.

The local exporter regenerated the frozen seed 811 unweighted fit. It required the same dataset digest, training gate and byte-identical UBJSON hash as the retained CPU study. It stores no Python object, executable code or credentials. The entry point is autoheal.ml.serving_bundle. Input is a batch of 1–32 validated point-in-time vectors using the original feature pipeline. This is research scoring only, without a live account history service or production authorization.

- manifest.json contains schema and ordered fields, fit and model IDs, dataset, fixed CPU configuration, library versions, imputation values, vocabulary, missing and unknown policies, sigmoid coefficients, threshold, artifact and example SHA-256.
- model.ubj stores the native booster with embedded identity.
- cases.json contains eight synthetic examples and original reference outputs. All files are individually bounded to 1 MiB. The pinned manifest is the trust root. Never accept a checksum supplied by the same untrusted party as a model.

After defining the Ubuntu guard from [setup](postgresql-setup.md), verify the local ignored export with this command from the repository root.

```bash
admit_autoheal_offline && .venv/bin/python -m autoheal.ml.serving_bundle verify runs/step66/bundle bf695c138b04b3f8f820e010bfc90c516b4529b25bb441616d9729c4ae4570ea
```

A fresh checkout needs a new local export to an unused location. Keep the printed digest separately, compare it with the trusted reference, and run verify in a second process.

```bash
admit_autoheal_offline && flock -n runs/autoheal.lock .venv/bin/python -m autoheal.ml.serving_bundle export runs/rebuilt-811
```

The first process exited before the second started. Maximum errors across eight rows were zero for raw margins, raw probabilities, all native contributions and calibrated probabilities. The cutoff 0.33915701746809657 and all decisions matched, including one flagged example. This demonstrates parity on these cases only. Incompatible manifest versions and altered booster bytes were rejected. Never use pickle or upload third-party native models.
