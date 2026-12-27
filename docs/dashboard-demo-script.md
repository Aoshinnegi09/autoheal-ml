# Interview walkthrough

Prepare recorded I and, if admitted, a separate authenticated demo before
presenting. Do not show the token form or terminal during screen sharing.
If a live operation is unavailable, say so and identify the archive badge.

## Five minutes

| Time | Action and explanation |
|---|---|
| 0:00–0:40 | Overview. Identify source, latest cohort and positive support. Explain that fraud ranking and detection are separate measurements. |
| 0:40–1:30 | Performance. Read one confusion matrix by actual class and decision. A missed fraud and an unnecessary review have different costs. |
| 1:30–2:15 | Self-healing. Show a decision and gate checklist. Use recorded D or F to explain why a blocked release can be a correct result. Return to I. |
| 2:15–3:10 | Deployments. Explain paired shadow scoring and deterministic account routing. Compare planned share with realized share. |
| 3:10–4:15 | Rollback & replay. Jump to the failed active cohort. Stop at restoration and ask whether health is proven yet. Advance to verification and inspect the new outcomes. |
| 4:15–5:00 | Business impact. State the shared-population comparison, scheduled tie and limits of synthetic evidence. Explain the database and production boundaries. |

## Ten minutes

| Time | Action and explanation |
|---|---|
| 0:00–1:00 | Identify the selected workspace and show System status. A live HTTP process can still lack a ready model or mature feedback. |
| 1:00–2:00 | Open the registry and experiment details. Trace dataset, feature set, version and artifact digest. A digest identifies bytes but does not grant promotion. |
| 2:00–3:30 | In a writable session score a generated transaction. Submit a review, then a correction. Show history and audit entries. Explain why a new label may still be immature. |
| 3:30–4:30 | Switch explicitly to recorded B. Compare input shift and score drift. PSI measures a change in bin shares. KS measures the maximum cumulative gap. |
| 4:30–5:30 | Use recorded C and F to distinguish eligibility, retraining and independent candidate evaluation. Explain temporal leakage if future labels were allowed. |
| 5:30–6:30 | In I, inspect shadow, limited rollout, expansion and activation. Read effective counts and compare them with challenger-only evidence. |
| 6:30–8:00 | Replay the failed release, previous target verification, restoration and confirmation on fresh outcomes. Keep execution time distinct from simulated detection and verification delays. |
| 8:00–9:00 | Contrast I with L and M. An unsafe fallback needs manual intervention. Retrying an interrupted rollback should not commit twice. |
| 9:00–10:00 | Compare simulated costs, acknowledge the scheduled tie and explain what durable multi-user operation would require. Return to the backend workspace and sign out. |

### Questions to expect

**Why does the replay use revision order?** Two recorded decisions can have the
same simulated timestamp. Revision order preserves the intermediate state.

**How is the local demonstration isolated?** Each process owns an in-memory
journal and a grant with explicit scopes. The browser uses one origin and a
sequential request queue. Read-only runs never get prediction permissions.

**Is this a calibrated probability?** No. A threshold converts the model score
into a decision. Calibration requires separate validation.

## Interview follow-ups

- Why can a ready server lack performance metrics? Serving requires an eligible
  model. Evaluation also needs outcomes that have had enough time to mature.
- Why count new requests when testing the archive? A reply can arrive after a
  workspace switch. Counting request starts tests whether the new view fetched
  protected data.
- Why verify after rollback? Restoring a pointer proves routing changed.
  Fresh mature outcomes determine whether the restored model is healthy.
- What mistake can invalidate a cost comparison? Comparing different populations
  as if they were the same transactions. Use the paired strategy figures.
