# PaySim external benchmark handoff

The [PaySim listing](https://www.kaggle.com/datasets/ealaxi/paysim1) distributes simulated mobile-money records. This is independent simulator evidence only. No external file was obtained. Check the current license and attribution terms for the chosen release before use. Record the listing URL, release identifier, filename, byte size, acquisition date, license, author attribution and verified SHA-256 in a private manifest under ignored runs/external. Do not redistribute data or credentials.

After separate approval, download manually from the listing, extract the CSV only and place it at `runs/external/paysim.csv`. Compare the hash with a trusted manifest. A locally generated checksum alone only pins the bytes. From the repository root in Ubuntu with the [admission function](postgresql-setup.md) defined, run:

```bash
sha256sum runs/external/paysim.csv
read -r -p 'Verified SHA-256: ' digest
admit_autoheal_offline && flock -n runs/autoheal.lock timeout 300 .venv/bin/python -m autoheal.ml.external runs/external/paysim.csv "$digest" runs/external/evaluation.json
```

UTF-8 CSV, optional BOM, one line per record, exact header:

```
step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,nameDest,oldbalanceDest,newbalanceDest,isFraud,isFlaggedFraud
```

Step is a positive relative hour used only to split at floor(70% of last hour). Equal hours stay together. Type is CASH_IN, CASH_OUT, DEBIT, PAYMENT or TRANSFER. Amount is nonnegative with at most two decimal places and converted to hundredths of source units. Only scaled amount and one-hot type enter logistic regression. Origin customer C and destination C or merchant M identifiers followed by digits are validation-only. Four nonnegative balances, binary flag and identifiers are excluded to avoid simulator artifacts or downstream information. isFraud is a binary retrospective target. Transaction type can itself reveal generator design. No invented label clock, behavioral features, currency or INR cost transfer.

Read at most 1 GiB, seven million rows and 1024 bytes per line. Keep every 700th row starting with the first. Reject duplicate sampled hour/type/amount/origin/destination keys, invalid rows, nonmonotonic time or digest mismatch. Duplicates outside retained rows are not checked. Systematic selection risks periodic bias. At least five of each class per split are required and rare fraud may fail that gate. No tuning after results. The CLI emits source ID, digest, stride, sample sizes, cutoff and metrics. Only fixture tests have run.

## Step 65 status
Optional — deferred by user. The instructions above are for a future authorized study only. Do not acquire data for this batch. [Status](external-evaluation-results.md).
