# Step 67 performance evidence

Single-thread WSL2 verification on an 8 GB Windows laptop. The provisioned frontend build reported 750 ms for one Vite build. The largest chunk is the lazy research module. Investigate splitting before increasing any warning limit.

| Asset | kB | gzip kB |
|---|---:|---:|
| HTML | 0.41 | 0.28 |
| CSS | 19.53 | 5.26 |
| Main JS | 443.71 | 123.79 |
| Plot JS | 429.05 | 120.56 |
| Research JS | 629.56 | 134.91 |

One single-worker frontend test run took 9.97 seconds. The Python unit suite with coverage took 208.88 seconds. These are elapsed test times. Neither establishes inference speed, memory high-water marks or throughput.

The loopback timing runner stopped before listener startup because Windows RAM stayed below admission. No new latency, Chrome or process memory results. To reproduce later from a provisioned WSL checkout after fresh resource admission, run `.venv/bin/python frontend/measure.py`. It reserves an isolated backend on port 18000, times startup through readiness including polling, then measures liveness, authenticated status, individual predictions and two-item batches. Each group uses two warmups and 20 timed HTTP requests with new connections. Report nearest-rank p50 and p95. Synthetic event dates are independent of the wall clock. The launcher owns and closes only its test process.

For separate browser acceptance use `AUTOHEAL_NO_CAPTURE=1 .venv/bin/python frontend/acceptance.py write --browser` after fresh checks and with ports 18000 and 15173 free. It requires the approved Windows browser setup. The runner defaults to no captures even if Windows does not inherit WSL variables. Only explicit --capture in the Node harness writes uniquely named files under ignored frontend/.tools/captures.

## Final loopback measurement

This later run supersedes the blocked Step 67 timing attempt. The admitted WSL run had 1553 MiB Windows and 2311 MiB Ubuntu available. The isolated memory service reached readiness in 1431 ms including polling. Each row uses two warmups then 20 new loopback connections and nearest-rank percentiles. Serial order and growing history affect the results.

| Endpoint | p50 ms | p95 ms |
|---|---:|---:|
| Liveness | 1.938 | 2.232 |
| Authenticated status | 2.379 | 2.840 |
| One fresh prediction | 11.095 | 17.178 |
| Two fresh predictions per batch | 25.626 | 38.489 |

These numbers include HTTP parsing and JSON transport. Model loading was not timed separately. Available memory is an admission reading, not a measured process peak. The refreshed provisioned UI build took 771 ms.

A separate working-tree copy with its own npm installation built in 809 ms. Five asset paths and digests agreed with the provisioned build. This is a single local build comparison. Hardware variability and platform differences limit timing comparisons.
