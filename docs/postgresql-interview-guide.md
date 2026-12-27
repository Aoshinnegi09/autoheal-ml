# PostgreSQL interview guide

**How does the system remember an old prediction?** It saves a decision with
its input fingerprint, score, threshold and model ID. The model record links
to its training run and artifact. A retry uses the old decision, even if the
current model changes.

**What if the server committed but the reply was lost?** Read the original
event ID. An identical request returns the original result. Different data
under that ID is a conflict. A new ID could create a duplicate side effect.

**What does a transaction protect?** All SQL chunks in one journal write
commit together. Ingestion commits one bounded batch with its receipt and
checkpoint. A failure in a later ingestion batch leaves earlier batches intact.

**Why use a lock as well as a primary key?** The key prevents two rows using
the same journal position. The lock makes cooperating writers check the
latest committed event history before choosing a position. A real database
race is still needed to verify the behavior under contention.

**Why use a small pool?** Each open connection consumes memory. Two connections
and bounded waiting limit pressure on the laptop. Pre-ping detects a stale
connection before use but cannot resolve a lost commit acknowledgement.

**Why keep corrected labels?** Revision history makes the evidence at an
earlier cutoff reproducible. A label that arrived later must not enter an
earlier model evaluation.

**What proves a rollback worked?** A restored pointer only proves the route
changed. The restored model needs fresh mature outcomes and passing gates.
The demo checks evidence from a simulated evaluation window.

**What did SQLite prove?** It exercised SQL transaction handling, typed
serialization and application logic. It did not prove PostgreSQL isolation,
server identity, disk durability or restart behavior.

**What should you show in an interview?** Follow [setup](postgresql-setup.md),
inspect the journal checkpoint test, then compare history and audit events in
the memory demo. Identify which evidence came from each store. Do not describe
the memory demo as a live PostgreSQL deployment.

## Step 66 review

**Why PostgreSQL?** Transactions and constraints let several requests safely share one durable record of decisions and outcomes. SQLAlchemy manages pooled connections, sessions and SQL. Alembic orders schema changes and records the revision to prevent incompatible application startup.

**What does ACID mean here?** Atomicity commits all journal chunks together. Consistency includes checks on positive amounts and linked events. Isolation lets cooperating writers serialize their decisions. Durability concerns whether committed data survives restart and must be verified on the actual storage.

**Why start a new process?** Recreating a service in one interpreter could reuse cached state. A new process must recover from storage alone. Restarting the database adds a separate check of its physical volume. A clean restart is not a power-loss experiment.

**What protects credentials?** Windows DPAPI protects the stored XML. A reviewed private input channel avoids passwords in arguments and files. When the launcher is blocked, leave it blocked. A database outage must surface as unavailable without a silent fallback.

**Why save more than the booster?** The numeric order, training medians, category columns, sigmoid and cutoff determine the final decision. The eight-case restored bundle reproduced every native term and decision.
