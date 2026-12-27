# Step 61B acceptance record

## Reproduction

Run from the repository root in Ubuntu WSL using the existing .venv. See
[live demo guide](live-demo-guide.md) for normal use. For acceptance the helper
reserves 127.0.0.1 ports 18000 and 15173 and refuses an existing listener.
It checks RAM and storage before each case and again before browser work.
A shortfall pauses for at most two more readings 25 seconds apart before stopping.
The Windows Chrome profile is disposable. The test uses a random in-memory
grant, passes only its digest to the launcher and supplies the browser credential
on stdin. No clipboard or persistent credential files are used.

After the frontend build and fresh resource admission, run the required group
only. Run one command at a time. The write case modifies only its temporary
synthetic in-memory store. Re-running scenarios performs bounded simulation work.

```bash
.venv/bin/python frontend/acceptance.py write
.venv/bin/python frontend/acceptance.py A B C D E F H I L M
.venv/bin/python frontend/acceptance.py --browser write
.venv/bin/python frontend/acceptance.py --browser I
.venv/bin/python frontend/acceptance.py layout
```

## Route contracts

Paths below omit /api/v1 except for public health checks. Simulation pages
use the loaded case from simulations. The scope is read unless explicitly
marked otherwise. The recorded selector reads the existing JSON files locally.

| Page | Source and expected interaction | Boundary |
|---|---|---|
| Overview | system/status, simulations, recovery/history for monitoring cases | Last completed window, no streaming |
| Predictions | predictions, predictions/batch, feedback | Writes require predict or feedback scope, scores are uncalibrated |
| Model registry | models | Demo selection and artifact references, no production controls |
| Experiments | experiments, experiments/compare | Comparison requires compatible runs |
| Performance | simulations, effective arm metrics | Aggregate cohorts, no threshold curves |
| Drift monitoring | monitoring/summary | Latest monitoring window, no causal inference |
| Data quality | data-quality, monitoring/summary | Prefix maturity and validation windows can have different populations |
| Incidents | incidents, recovery/candidates, simulated timeline | Window-specific evidence |
| Self-healing | recovery/candidates, incidents, simulated gates | Read-only explanation |
| Deployments | simulations, independently checked with releases/current and deployment/canary | Completed stage, no mutation endpoint |
| Rollback and replay | recovery/replay/{incident_id}?at=UTC, simulated revision prefix | Equal-time decisions use revision order in the UI |
| Simulation lab | Retained A–M records, including while signed in | No HTTP simulation execution |
| Business impact | simulations, independently checked with comparisons/strategies | All monetary values simulated |
| Audit logs | audit-events | Event and change history, no actor name |
| System status | /health/live, /health/ready, monitoring/summary, metrics/summary | Independent checks, no database probe |

## Observed HTTP evidence

Writable demo v1 flagged the synthetic 92000-paise transaction at score
0.6697628074 against threshold 0.5. Missing fields, zero/negative amounts,
invalid timestamps and reversed time order were rejected. Identical retries
returned the original decision. Changing its amount conflicted. A two-event
batch brought the total to three pending. A future outcome was rejected.
Revision 1 matured one old synthetic arrival. A conflicting revision 1 was
rejected. Revision 2 changed the evaluation while retaining one mature outcome
and two pending. The journal contained one run, one version, one change,
three decisions and two feedback entries.

Fresh I produced seven revisions from shadow to verified rollback. Configured
shares were 0%, 25%, 50%, 100%, 0%. Observed shares were 0%, 28.33%, 51.67%,
100%, 0% on 120, 480, 300, 120 and 120 mature events. The active arm failed
recall, FPR, average precision, cost and web-channel checks. Restoration passed
those checks. The previous ID became active again, different from the child.
The two artifact digests differed. The service checked its bundles internally.
No raw artifact bytes were downloaded. The timed operation took 30.65 ms in
this execution. Exposure was 120 events and the simulated verification delay
was 3024000 seconds. Restored TN/FP/FN/TP were 84/0/4/32. Precision was 1,
recall 0.8889 and F1 0.9412. Replay routing agreed with the last committed
revision at each timestamp. The interstitial pending state is only available
by revision when two events share a timestamp.

## Retained cost arithmetic

The versioned I evidence contains 408900, 349300 and 349300 paise for static,
scheduled and intelligent strategies. The difference from static is ₹596,
14.58% of ₹4,089. Scheduled and intelligent are tied. The separate active and
restored cohorts cost ₹394 and ₹40. Their observed difference is ₹354 or 89.85%.
The latter is not a shared-population strategy comparison. Neither is realized
financial savings.

## Fresh loopback runs

Each row below used a new authenticated process. These are outcomes of synthetic
cases, including intentional safety stops. G, J and K were excluded from this
live HTTP group.

| Case | Observed behavior |
|---|---|
| A | Observe stable operation |
| B | Investigate input shift, await evidence |
| C | Request retraining after degradation, recovered |
| D | Quality failure blocked retraining |
| E | Wait for labels |
| F | Candidate rejected |
| H | Canary failed |
| I | Previous release restored and verified |
| L | Unsafe fallback, manual intervention and readiness 503 |
| M | Two interruptions reconciled with one verified rollback |

The writable Chrome run used React, a Vite preview proxy and real FastAPI
listeners. It submitted one prediction, recorded revisions 1 and 2, then
submitted a two-item batch. Registry and experiment details opened, the audit
search displayed Feedback, and System status reported Ready. Switching to I
in the archive and opening Audit logs issued no new API request. Returning to
the backend, signing out and reconnecting worked. Request starts are counted
because a response to an earlier request can arrive after switching views.
The browser used a disposable profile and checked for empty web storage and
an empty password field before captures. A writable session has no monitoring
window, so a missing summary can legitimately return 404.

## Browser evidence and final acceptance

The authenticated writable run at 1440 × 950 covered Overview, Predictions,
Model registry, Experiments, Audit logs and System status. See the
[filtered audit](screenshots/write-audit.png) and [status](screenshots/write-status.png)
captures. Recorded I remained selectable while authenticated. The connected
scenario pages require a separate process with a completed simulation.

The recorded sweep passed at 1366 × 768, 1920 × 1080, 1536 × 864, 1440 × 900,
1280 × 720, 1024 × 768, 768 × 1024, 390 × 844 and 360 × 800. The initial
sweep traversed the routes and A–M before a hidden replay detail caused a
visibility timeout. The corrected visible badge assertion passed at Verification.
Both Failure and Rollback hid the verified state.
Browser zoom and full assistive technology testing remain manual.

## Engineering handoff

The runner's admit function checks both systems. The owned context manager
checks listener ownership before transmitting any test credential. The React
Predictions component validates a batch, submits it through the API client
and updates the history after success. The outcome form sends the prediction
identifier and event identifier together. Submission is independent of label
maturity. See the interview walkthrough for follow-up questions.

## Final Chrome acceptance — PASS

The fresh authenticated I session through Vite preview at 1440 × 950
reached ROLLBACK_VERIFIED in a 9.072 s simulation. Rollback execution
measured 24.92 ms in this run, distinct from the earlier 30.65 ms sample.
Exposure, simulated delay and restored classification counts agreed.
Chrome exercised all three replay jumps, checked the absence of prediction
controls in this read-only session, opened the recorded lab and signed out.

The separate disconnected sweep covered 15 routes at each of nine sizes,
135 combinations with zero reported findings. It checked page and table
overflow above one pixel, render and console errors, and unexpected API
traffic. It also exercised theme changes, navigation, chart tooltip and
legend, keyboard expansion, reduced motion preference, A–M selection,
replay cutoffs, expandable history and Escape dismissal. This was not
a full authenticated matrix or pixel-by-pixel visual certification.

### Screenshot gallery

| Session | Captures |
|---|---|
| Connected I | [Overview](screenshots/I-overview.png) · [Performance](screenshots/I-performance.png) · [Drift](screenshots/I-drift.png) · [Quality](screenshots/I-quality.png) |
| Connected I | [Incidents](screenshots/I-incidents.png) · [Self-healing](screenshots/I-healing.png) · [Deployments](screenshots/I-deployments.png) |
| Connected I | [Rollback](screenshots/I-rollback.png) · [Impact](screenshots/I-impact.png) · [Status](screenshots/I-status.png) |
| Writable | [Audit](screenshots/write-audit.png) · [Status](screenshots/write-status.png) |
| Recorded I | [Mobile overview](screenshots/recorded-mobile-overview.png) |
