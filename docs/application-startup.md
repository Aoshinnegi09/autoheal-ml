# Local demonstration modes

Run from the repository root in Ubuntu. Keep the 1536 MiB available memory and 2048 MiB disk checks on both hosts. If blocked, free resources and try later.

1. Recorded research. Run `bash local-demo.sh frontend` and open http://127.0.0.1:5173/#/lab. Use the recorded workspace without a database or token.
2. In-memory writable demonstration. With explicit consent to replace the clipboard and history/sync disabled, use a second Ubuntu terminal for `bash local-demo.sh backend-copy`. Choose Connect, paste once, clear the clipboard and select the backend workspace. This generates a new short-lived demo token. Memory records disappear on exit. Do not use a database password here.
3. PostgreSQL-backed review. The prepared read-only operator path is gated. Do not start a database from the app. Require independent connectivity, trusted dummy transport, authenticated identity review and separate disposable migration and initialization approval first. Normal reopen refuses an empty or incompatible database. See [security](database-security.md). There is no verified live startup command for this machine yet.

The status view distinguishes Memory and PostgresDemo. The latter requires an accepted schema revision and timestamp. Last successful verification is historical evidence. If the backend becomes unavailable, check readiness and reconcile writes by original ID. Never replace missing persistent state with a memory session.
