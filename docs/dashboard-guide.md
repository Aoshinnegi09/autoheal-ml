# Interview walkthrough

1. Open Overview on recorded I. Identify the evidence source and explain how average precision measures ranking and recall measures missed fraud. Open Performance and check class counts before comparing rates.
2. Open Deployments. Compare configured canary share with observed traffic. Account-level routing and small samples explain why they can differ. Shadow scores are never charged as extra transactions.
3. Open Self-healing and expand a gate. In Rollback & replay jump to failure, then rollback, then verification. A restored route and evidence of recovery are separate decisions. Distinguish measured execution milliseconds from the synthetic waiting period.
4. In Simulation lab inspect A for stability, B for input shift, C for degradation, D for corruption, E for delayed labels and F for rejection. Compare G staged release, H canary failure, J artifact damage, K low support, L unsafe fallback and M reconciliation with I.
5. Show Business impact. Compare only like populations. A cheaper static model or a tie is a real result. Synthetic INR does not predict realized savings.
6. Connect to a loaded backend and inspect Drift monitoring. PSI compares bin proportions. KS measures a maximum cumulative gap. Neither proves a causal change. Look for mature labels before claiming performance degradation.
7. In a separate writable demo use Predictions, reset the example, score it and submit a reviewed label. Refresh history. A score is uncalibrated. Missing metrics are shown as a dash.

Interview question — Why queue requests? The backend permits one concurrent request. Deduplicating identical reads also protects the rate budget.

Interview question — Why avoid an automatic retry after a write timeout? The server may have already recorded the request. Check history first.

Study confidence intervals, delayed supervision, immutable model lineage, deterministic routing, browser session security and the difference between shadow scoring and serving.

## Dashboard review checklist

Use the recorded workspace at http://127.0.0.1:5173/ after following
[local startup](local-demo.md). No token is needed for this checklist.

1. Check Overview in both themes, collapse the rail and use Tab to reach the
   metric help controls. At 200% browser zoom check the drawer, headings and
   chart alternatives. Use Escape to dismiss the empty connection dialog.
2. Browse A–M in Simulation lab. Filter for quality cases and inspect D and E.
   Compare the invalid amount block with the wait for labels. F should show
   protective rejection. Never equate a rejected candidate with a broken test.
3. On I, open Performance, read the matrix orientation and compare positive
   support. In Deployments compare planned and observed shares. Narrow the
   window and check that table cells retain their labels.
4. In Self-healing expand the failed gate checklist. In Replay jump to failure
   and rollback separately. Verification must remain hidden until its event.
   Restart, change speed and step with the keyboard.
5. In Business impact read the shared population and the separate traffic
   cohorts. These answer different questions. The former compares strategies
   on common events. The latter describes separate windows with different
   routing. Neither estimates realized savings.
6. Confirm Audit logs shows a connection action. System status should show
   four unchecked cards before connecting. No historical selection should
   submit a transaction or a service request.

Interview question — Why does the chart module load separately? Routes without
charts can render without downloading Recharts. A chart route still needs both
files, so compare the total bytes as well as the initial entry size.

Interview question — Why use container queries? A table in a half-width panel
can be narrow even on a desktop monitor. The available panel width determines
whether column headings or per-cell labels are easier to read.
