# Security architecture, threat model and authorization

Review scope follows [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/). This is a defensive source and fixture review. It does not certify security.

## Trust boundaries

An untrusted browser reaches the Vite loopback origin, which proxies health and versioned API paths to one FastAPI worker. Treat any other local process, pasted token, transaction, feedback and artifact as untrusted. The in-memory service controls one synthetic workspace. The separately gated database operator has no browser entry point. CI uses a disposable service. The sealed research cohort is outside the workflow.

| Severity and risk | Control and remaining exposure |
|---|---|
| High if exposed publicly · bearer replay and shared workspace | Loopback only. Server grants, digest comparisons and 30 minute lifetime. All readers see shared history. No tenant isolation, TLS, remote identity service or central session revocation. |
| High if release trust is lost · malicious native model | Operator-pinned manifest, bounded reads and research-only loading. Protect the expected digest separately. A writer of both files and pins can replace both. Signing and isolated native execution remain pending. |
| Medium · ambiguous requests and role escalation | Duplicate authorization headers, noncanonical bearer syntax, ambiguous JSON keys, invalid constants, version coercion and numeric timestamps rejected. Unknown grant permissions fail validation. Server controls scope assignment. |
| Medium · exhaustion | One active request, five second async timeout, 64 KiB streaming cap, 32 transactions per batch and bounded counters. No distributed enforcement. CPU work in a thread can outlive client cancellation. Malformed input rejected before dependency checks and public health are outside the authentication budget. |
| Medium · local disclosure | No health bearer, no-store API responses, no redirects or ambient cookies, no browser persistence, redacted errors and request logs. Browser extensions, clipboard managers, development tooling and a compromised host remain risks. |
| Medium · supply chain | Exact locks and immutable action refs reduce drift. Continuous advisory coverage, existing bootstrap maintenance, Windows base wheel hashes and service image pinning remain open. |
| Low · evidence portability | Operator path and interpreter are intentionally pinned. Review machine-specific documentation and images before release. |

## Permissions enforced in backend/http.py

| Operation | Required access |
|---|---|
| Liveness, readiness and bundled recorded evidence | Public. Health returns minimal state. |
| Status, model registry, experiments, history, metrics, audit, monitoring, incidents, replay and release inspection | read |
| Single or batch prediction | predict |
| Feedback and corrections | feedback |
| Monitoring evaluation | monitor |
| Request retraining, approve candidates, promote, roll back or edit configuration through HTTP | No grant. Controlled simulations execute outside HTTP. |

The default demo has read, predict and feedback. A–F have read and monitor. G–M have read only. Operator-defined scope bundles implement these roles. Authentication identifies a grant. Authorization checks permission for the route. Clearing an injected grant revokes it server-side. Sign-out clears the client and cancels requests. It cannot revoke a copied shared token. Restarting a generated-token demo rotates access. The launcher uses 32 random bytes and a SHA-256 digest, and avoids raw token arguments. Clipboard mode is opt-in. Disable history and sync, then overwrite the clipboard after pasting. The broker uses separate signed-executable and interpreter checks and a private pipe. No database secret is needed for the dashboard.

## Request and audit behavior

Missing, malformed, invalid and expired credentials yield 401 with a Bearer challenge. Valid grants without permission yield 403. Missing resources yield 404, conflicting retries 409, oversize 413, unsupported media 415, schema errors 422 and unavailability 503. Unexpected failures are sanitized. Retry-After accompanies 429. Failed authentication shares 12 attempts per process per fixed minute. Valid subjects share 60 attempts per route template each minute across tokens. The 1024-key table resets each minute. Boundary bursts remain possible. Health and authentication failures do not consume a valid subject's route quota.

FastAPI emits a structured request record through autoheal.api at INFO with UTC, correlation ID, method, route template, status, event and pseudonymous subject when known. Configure a trusted INFO sink to retain these. Rate and denial outcomes are distinguishable. The domain journal records accepted decisions, feedback revisions and simulation transitions. Idempotent replays return existing results without another entry. HTTP success alone cannot distinguish replay from creation. Conflicts have a 409 trace. Failures before a route and restoration failures may lack actor or durable event evidence. Ordered SHA-256 fingerprints detect changes against a trusted reference. External append-only storage and authenticated signatures are absent.

The API restricts CORS to explicit loopback origins when enabled. CORS governs browser reads and provides no access grant. React renders data as text. Preview restricts scripts to self, denies frames, objects and forms and permits inline styles for charts. Development needs Vite refresh and lacks the preview script policy. No externally supplied HTML is required. Server-side input validation remains essential even when the UI validates a form.

Model checks cover feature order, schema, library versions, preprocessing, calibration fixture parity, threshold, CPU mode and bounded UBJ files. The loader rejects traversal and symlink ancestry. Use a private immutable directory to prevent races between checking and opening a path. No new pickle loader or production model is enabled.

## Interview questions

- Why use integer minor units? They prevent floating-point rounding of money. Reject booleans even though Python treats them as integers.
- Can a user edit the frontend to become an operator? The backend checks grants independently. Missing permission yields 403.
- Why bind SQL parameters? Values stay separate from query syntax. Generate database identifiers internally and restrict their format. Never interpolate a supplied name.
- Does a SHA-256 match prove authenticity? It proves agreement with a digest. Trust depends on who supplied and protected the digest.
- Why avoid storing a bearer token in the browser? Script injection could retrieve it on later visits. In-memory state reduces persistence but an active script can still act as the user.
- Why keep production deployment off? Synthetic experiments cannot establish real-world fitness. Operational acceptance, trusted provenance and a qualified champion are outstanding.

## Release review correction

An opt-out environment flag failed across the WSL to Windows Node boundary. The test runner replaced twelve demonstration screenshots. The verified backup restored all original digests. The new helper denies writes by default, validates labels and uses unique names in an ignored directory. A direct Node regression exercises suppression when the environment is empty. This protects historical evidence and limits unintended publication of future captures.
