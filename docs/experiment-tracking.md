# Reproducing the local experiment

The tracker writes sorted, finite JSON with exclusive creation. It does not
use MLflow. Each seed stores a run digest over the data and feature digests,
plan, seed, source fingerprint and requirements lock. Model IDs also include
the design name. The documents record library versions, platform, training
support and exclusions, hyperparameters, trial failures, fit and prediction
duration, RSS snapshots, score digests and rejection reasons.

Use Ubuntu WSL at the repository root. Define the resource check function
from [the offline setup guide](postgresql-setup.md) in the current shell.
The function exports fresh host readings and one-thread settings. It does
not require database access. To verify retained reports without training:

```bash
(cd docs/research-v1 && sha256sum -c SHA256SUMS)
```

To regenerate a study for an explicit reproducibility check, choose 63, 64
or 65. Keep each output path new. The process cap includes dataset creation.

```bash
mkdir -p runs
seed=63
admit_autoheal_offline && flock -n runs/autoheal.lock timeout 300 \
  .venv/bin/python -m autoheal.ml.research "$seed" "runs/replay-$seed.json"
```

For the focused tests:

```bash
admit_autoheal_offline && .venv/bin/python -m pytest -q tests/unit/test_research.py
```

Compare dataset and schema identities first, followed by score_digest and
full-precision metrics in corresponding designs. Exact score reproducibility
was checked for seed 63 fixed boosting in this environment. Different
platforms can introduce floating-point differences. Timing and memory vary.
The source fingerprint spans every Python file under src/autoheal. Subsequent
type annotations and the independent sequential detector change this digest.
The source fingerprint is not an archived source tree. Retained JSON
checksums establish integrity relative to trusted copies of SHA256SUMS.

The three reports occupy about 232 KiB on disk. Per-design RSS is a snapshot,
not incremental model size or a per-fit peak. No scikit-learn model files
are distributed. They have no approved safe loader in this application.
The existing validated NumPy bundles remain separate. Do not load arbitrary
pickle or joblib files. Do not activate a research report as a model.

## Step 64
[Holdout evidence](holdout-v1/) uses a separate frozen plan, source checks, per-seed dataset and feature fingerprints, evaluator digest, model IDs, timings and RSS snapshots. The manifest protects the policy results and per-seed JSON against accidental change. No estimator serialization or MLflow service. Reproduce from [independent evaluation](independent-evaluation.md). The card generator reads only the retained research reports.
