# Step 66 verification ledger

## Live infrastructure
Ubuntu WSL2 reported NAT. No Docker host or context overrides were detected. Windows desktop-linux used npipe:////./pipe/dockerDesktopLinuxEngine. The pipe was initially missing. With separate startup and reachability approval, Desktop started under admission with Windows RAM/disk 1545/100469 MiB and Ubuntu 2424/972497 MiB. Engine reported Linux 29.10.1.

Allowlisted inspection matched autoheal-ml-p2-postgres, the locally pinned container ID. The existing postgres:17 image ID matched the local tag and repository digest sha256:1b1eb5b6a5814539681da4115da7c68dba070af277f94e0a771b05d3b2ff4b3a, linux/amd64. Matched project autoheal-ml-p2, service postgres, local volume autoheal-ml-p2_pgdata mounted read/write at /var/lib/postgresql/data, bridge autoheal-ml-p2_default, 384 MiB, nonprivileged, expected startup settings and only 127.0.0.1:55432 mapped to 5432. Container reported exited, code 255, OOMKilled false. No cause inferred.

After Desktop startup Windows RAM/disk measured 746/100468 MiB and Ubuntu 2151/972497 MiB. The guard refused project container startup. No SQL, credential retrieval, migration, test database, development writes or restart was authorized at that point.

## Offline SQL and application evidence
Alembic heads and history show one linear p2_initial → p3_ingestion → p4_lineage → p4_supervision → p6_backend chain. Offline upgrade head SQL SHA-256 e88cd067e17354f71cf7bfad5c475058ca7a14df5bb06d75da134da8166682c1. The 9275-byte script has 12 application tables plus the revision table, 11 foreign keys, 9 explicit indexes, 23 checks, no drop, truncate, delete or cascade. Monetary amounts use positive BIGINT minor units and event timestamps include time zones. Event IDs and outcome revision pairs are primary keys. The journal sequence is a primary key. Logical prediction and feedback uniqueness still require cooperating writers. No migration definition was edited. Only p2_initial has a tracked Git baseline and it matches HEAD. Four existing later files are untracked, so historical equivalence is not independently established.

The temporary SQLite application test opens two sequential interpreter processes against a private SQL file. It preserves a nonempty selected model, one prediction, two feedback revisions and an ordered state digest through retry and process exit. It substitutes dialect-specific PostgreSQL statements. Scenario I monitoring and verified rollback restoration passed in a separate same-process SQL harness. Neither proves PostgreSQL durability. No live SQL has been issued.

The PostgreSQL disposable test now checks simultaneous identical retries, competing correction payloads and full state fingerprints after connection-pool disposal. This code remains unexecuted. The live test harness additionally requires a separately reviewed secure credential path and verified cluster identity. Its disposable-only migration round trip includes a downgrade and removal of the newly created database. Do not run against development or without explicit lifecycle authorization.

## Approved loopback probe after stabilization
A later fresh Windows/Ubuntu reading of 1949/2203 MiB allowed preparation. Immediately before starting the verified stopped container, Windows reported 1842/100075 MiB RAM/disk, Ubuntu 2185/972503 MiB. PostgreSQL reached Docker healthy status. Windows TcpClient and Ubuntu socket.create_connection both connected directly to 127.0.0.1:55432. The owned container was stopped gracefully by full ID. No networking workaround was required. No credentials or SQL were involved in this probe.

## Separately approved identity attempt
The Linux-initiated private broker passed dummy input at Windows 1661 MiB and Ubuntu 2098 MiB. The subsequent single approved startup was admitted at Windows 1552/100048 and Ubuntu 2277/972495 MiB. The exact same project container reached healthy and both loopbacks passed again. Immediately before invoking the broker, Windows measured 738/100015 MiB and Ubuntu 2142/972495 MiB. Admission stopped this attempt before any credential access or database SQL. The owned container was stopped. Health and TCP alone do not establish cluster identity, current revision or database contents.

## Final guarded metadata check

The approved Desktop-only startup reached Linux Engine 29.10.1. The pinned container, project, service, image ID and digest, CPU architecture, network, data volume, startup options, memory cap and loopback-only mapping matched. The project container was stopped. After startup the host did not recover the minimum memory required for PostgreSQL. The run ended at metadata inspection. No current TCP, credential, server identity, SQL, migration or durability result follows from this check.
