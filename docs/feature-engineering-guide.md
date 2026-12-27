# Point-in-time feature guide

Suppose two purchases arrive at 09:00 and 09:20 for the same account. The first is ₹100 and the second is ₹250. At the second decision, one earlier purchase contributes 10000 paise to a one-hour sum. A purchase timestamped 08:59 but delivered at 09:25 cannot alter that decision. An outcome arriving tomorrow cannot label either event today.

[History.push](../src/autoheal/features/history.py) rejects duplicates, ambiguous order and excess state. It reads account, merchant and pair history before indexing the current transaction. Relative amounts, frequency, timing, novelty and category features describe behavior without directly scoring the identifier. The 193 default definitions exclude optional outcome history. Missing history differs from zero spend. Median imputation and missing indicators are fitted on training rows. Category encoders tolerate unseen values.

Check [feature tests](../tests/unit/test_features.py), [feature definitions](feature-engineering.md) and [preprocessing](../src/autoheal/ml/backend.py). When adding a window, change the schema signature, rebuild training features, test delayed deliveries and refuse old incompatible models.
