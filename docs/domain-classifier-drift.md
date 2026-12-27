# Can a classifier identify the time window?

A balanced 24-tree forest of depth four compares validation and independent mature samples by log amount, channel and category. No timestamps, identifiers, history lengths or outcomes enter fitting. Accounts numbered 0 modulo 3 are reserved for scoring only. Minimum 30 observations per class in each partition. The two windows can share merchants. Conditioning on outcome availability can affect composition.

|Seed|Held-out AUC|99-shuffle 95th percentile|Amount PSI|KS|Wasserstein minor units|Channel JS bits|
|---|---:|---:|---:|---:|---:|---:|
|707|.5345|.5624|.0303|.0645|3570|.00022|
|708|.5311|.5586|.0440|.0564|2333|.00509|
|709|.4848|.5536|.0200|.0294|1113|.00622|

No unseen channels. No compelling separation under this descriptive reference. Five joint shuffles per feature group give held-out AUC loss in the JSON. Channel loss on 707 was .0453 but only .0079 on 708. Negative losses are retained. Row shuffles ignore clustering, so this is not a formal account-level significance test. Identical-window and 100-fold amount shift controls pass in test_holdout.py.

A forest can learn that a particular channel now appears with larger amounts even when each marginal barely moves. PSI compares binned proportions, KS compares cumulative distributions, Wasserstein measures displacement, JS compares category mixtures. Page-Hinkley tracks accumulating mature errors over time and requires separate outcome evidence. Input shift alone cannot confirm performance loss.
