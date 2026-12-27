# Demonstrate AutoHeal ML

## 30 seconds

Open the [overview](screenshots/I-overview.png). Explain that a fraud score arrives immediately but correctness may take days to establish. Point to the restored route. Ask what evidence should justify returning traffic to an old model.

## 60 seconds

Use the recorded workspace. Spend 15 seconds on normal A, 15 on B where drift leads to investigation, then 30 on I. Open Performance and Rollback & replay. Compare active and restored cohorts. State that they use different synthetic events.

## Three minutes

1. Show an event and explain integer money, event time, arrival and quarantine. Show the [feature boundary](feature-engineering-guide.md).
2. Open Simulation lab → Open research comparison. Compare ranking and review workload. Explain why the selected cutoff can fail later.
3. Compare C and F. Two performance breaches lead to training. Independent evidence determines whether the candidate survives.
4. Replay I through shadow, canary, activation and rollback. Finish on verified restoration. Mention L where the unsafe fallback blocks automatic action.

## Seven minutes

Use the first three minutes above. In a pre-admitted writable session, open Predictions, use a unique synthetic ID and Predict 1. Retry identically. Queue two new IDs for a batch. Submit feedback then a higher revision. Inspect history and the audit page. Explain pending versus immature outcomes. Sign out, switch back to recorded evidence and show M. End with the CI diagram and distinguish SQLite reconstruction from live PostgreSQL acceptance.

If the machine is short of memory use the static gallery. Identify it as prerecorded. If authentication fails, check health and readiness before rotating the demo grant. Never project a token entry or clipboard screen.
