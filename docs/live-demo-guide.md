# AutoHeal ML local demonstration

Use VS Code connected to Ubuntu WSL2. This guide uses the existing project venv,
the project-local Node toolchain and the existing Windows Chrome installation.
Nothing here needs Docker, a database, a global install or a production model.

## Before opening a service

Use two Ubuntu terminals. In each, start at the repository root.

```bash
cd "$(git rev-parse --show-toplevel)"
free -m
df -m .
ss -ltn 'sport = :5173 or sport = :8000'
```

The helper checks Windows memory, Windows C drive space and the two Linux
readings before startup. Each system must have at least 1536 MiB available RAM
and 2048 MiB free storage. Close unused applications if admission fails. Never
stop an unfamiliar process to free a port. If your own Vite session is already
running, keep it and skip the first command.

In terminal one run `bash local-demo.sh frontend`. Open
[the loopback console](http://127.0.0.1:5173/). Recorded simulations A–M
are read-only. A successful page load verifies the frontend alone.

## Connect to an isolated writable demo

On a private Windows desktop with clipboard history and synchronization off,
run the following in terminal two. This opt-in command overwrites the clipboard
without reading its previous contents. Decline if that would be inappropriate.

```bash
bash local-demo.sh backend-copy
```

Confirm with y and keep the terminal open. Wait for application startup.
Check [direct liveness](http://127.0.0.1:8000/health/live) and
[proxied readiness](http://127.0.0.1:5173/health/ready). Use Connect, paste
once into Bearer token without a prefix and select Start session. Clear the
clipboard by copying ordinary text. Do not save the token in a password
manager, file, terminal command, chat or screenshot. The browser keeps it in memory.
The grant expires after 30 minutes. Check the workspace selector as well as the
connection indicator. A connected session can still be viewing the archive.

1. Inspect Model registry and Experiments. The demo incumbent is not a
   production champion. Use the experiment details to discuss validation.
2. Open Predictions. Use the generated synthetic example and Predict 1.
   Compare the uncalibrated score with the model threshold. Note the version,
   decision and prediction time. For a batch choose Queue & add, use a distinct
   event ID for each transaction and submit the combined request.
3. Submit a reviewed outcome for a result. Use revision 2 for a correction.
   A new transaction with feedback can remain immature for seven days in the
   writable demo. In Data quality check pending versus immature outcomes.
   The acceptance runner uses historical synthetic arrivals for the mature
   case. Never change the computer clock or use a future label.
4. Check Audit logs for Decision and Feedback events. In System status compare
   process liveness with model readiness. Missing evaluation evidence is
   possible in this workspace.

## Demonstrate monitoring and recovery

Sign out, stop only the backend you started using Ctrl+C, and leave Vite
running. In terminal two choose one command per session.

```bash
bash local-demo.sh backend-copy B
bash local-demo.sh backend-copy C
bash local-demo.sh backend-copy I
```

Wait for the bounded synthetic worker to finish before connecting with the
new credential each time. B demonstrates input change. C exercises performance
degradation and candidate evaluation. I evaluates the release lifecycle. Scenario
workers complete before HTTP startup. Their authenticated pages show a
completed in-memory run. Playback does not trigger a new deployment.

- In Drift monitoring inspect PSI, KS, corrected significance and practical
  effect. A distribution change alone cannot prove model degradation.
- In Incidents and Self-healing check the reason, evidence quality, maturity,
  candidate controls and independent validation. Compare with recorded D, E
  and F to show a block, wait and rejection.
- In Deployments distinguish shadow scoring from serving. Compare configured
  and observed canary shares. In Rollback & replay jump to Failure, Rollback
  and Verification. Inspect the route and cutoff before advancing.
- In Business impact compare shared strategy totals separately from the active
  and restored cohorts. All costs are synthetic INR.

Sign out and stop only your own backend with Ctrl+C. Restarting creates an
empty journal and a new grant. Stop your own Vite terminal with Ctrl+C only
when finished. See [troubleshooting](dashboard-known-limitations.md).
