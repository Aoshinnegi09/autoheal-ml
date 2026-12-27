# Database troubleshooting

| Signal | Safe response |
|---|---|
| Resource admission fails | Leave services stopped. Free memory and measure both systems again before the next heavy task. |
| Docker metadata differs | Stop before startup. Check context, container ID, Compose project, image, volume, network and binding. Never inspect the full environment. |
| WSL loopback fails | Confirm Windows-side health independently after authorization. NAT can isolate loopback. Do not widen the binding or edit firewall rules. |
| Authentication fails | Check the approved operator path and expected role. Never print the secret or retry guessed values. |
| Unexpected database or revision | Refuse the connection. Verify cluster, owner, OID and revision read-only before considering migrations. |
| Missing header or existing workspace | Reopen the verified target. Never reset or seed over existing rows. Preserve an unmarked journal for review. |
| 401 or 403 | Check grant expiry and scopes. Completed scenarios are read-only. |
| 409 or 422 | Check event identity, ordering and feedback revision. Inspect history before correcting a write. |
| 503 or deadline | Check the correlation ID, readiness and target. A connection outage, lock timeout or corrupted bundle cannot justify a fallback to memory. Reconcile an uncertain commit. |
| Invalid artifact or release history | Stop serving. Preserve evidence and compare the trusted digest, schema, transition order and target selection. Never skip validation. |

Journal operations set a 2.5 second statement timeout and 1 second lock timeout.
The API has a separate request deadline. A previous successful status timestamp
is a point-in-time observation. It cannot establish current database health.
Startup exceptions must be handled privately by the trusted operator. Do not
expose driver traces or configuration to a browser.

## Step 66 observations
The Linux engine can become available while host memory drops below admission. A matching container ID and port configuration do not prove PostgreSQL is running. If resources are insufficient, leave the project container stopped. The historical exit code 255 with OOMKilled false does not explain why it exited. Do not reset Docker or delete pgdata. RemoteSigned may refuse an unsigned script accessed through the WSL share. Keep the policy intact. Use the reviewed Linux-initiated dummy broker check instead. A dummy byte-pipe check alone does not authorize credential transfer.
