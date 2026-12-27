# Scope for all holdout-v1 cards
Synthetic demonstration research only. Never use for payments, sanctions, account blocking, fairness claims or production releases. No demographic evidence. Each version uses its run and model digest in the matching JSON. [Generate cards](../src/autoheal/ml/cards.py) from repository root with `.venv/bin/python -m autoheal.ml.cards` after admission.

All periods count from 2025-01-01 UTC. Train days 0–25, support 25–35, sigmoid 35–42, select 42–46 and evaluate 46–50, exclusive right boundaries. Require known labels and six hours of maturity. [Costs](capacity-aware-evaluation.md) and [paired intervals](independent-evaluation.md) apply. Require at most 16 reviews, recall at least 10% and FPR at most 10% for this study. These checks confer no deployment rights.

Monitor quality, feature shift, score mix, mature recall, false alarms, calibration and review queues. Investigate sustained mature degradation before retraining, reject corruption or insufficient support, require independent release evidence and artifact verification. Stop exposure on failed health gates, restore only a verified prior model and confirm fresh outcomes. Escalate unresolved recovery manually.

## Step 65
The same synthetic use restrictions, time boundaries, eligibility and cost assumptions apply to CPU comparison v1. Both training and evaluation come from different periods of behavior-v1 in each new cohort. The CPU cards cover 21 separate configurations and report individual operational failures and six native booster hashes. Even a passing seed cannot grant deployment rights. See the [protocol](cpu-v1/protocol.md) and [uncertainty](capacity-aware-evaluation.md).
