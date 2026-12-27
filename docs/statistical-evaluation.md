# Paired uncertainty and interpretation

Resample account clusters jointly for both methods using the validation predictions, 300 draws per contrast per seed. Percentile 95% intervals assume independent accounts. Cross-account merchant effects and common time shocks can violate this. No simultaneous coverage adjustment, pooled significance or future-period guarantee is claimed. Seeds are different development streams, not additional independent real-world sites.

| Seed | First minus second | AP difference | 95% interval |
|---|---|---:|---|
| 63 | balanced-logistic | -0.0213 | [-0.0441, 0.0032] |
| 63 | logistic-basic | 0.1745 | [0.0655, 0.2591] |
| 63 | tuned-boost | -0.0038 | [-0.0764, 0.0462] |
| 63 | tuned-logistic | -0.0046 | [-0.0702, 0.0654] |
| 63 | weighted_forest-forest | -0.0045 | [-0.0779, 0.0759] |
| 64 | balanced-logistic | 0.0527 | [0.0191, 0.0788] |
| 64 | logistic-basic | 0.1210 | [0.0187, 0.2251] |
| 64 | tuned-boost | -0.0125 | [-0.0800, 0.0322] |
| 64 | tuned-logistic | 0.0385 | [-0.0429, 0.1151] |
| 64 | weighted_forest-forest | 0.0308 | [-0.0482, 0.1103] |
| 65 | balanced-logistic | -0.0062 | [-0.0225, 0.0092] |
| 65 | logistic-basic | 0.0693 | [-0.0266, 0.1615] |
| 65 | tuned-boost | 0.0000 | [0.0000, 0.0000] |
| 65 | tuned-logistic | 0.0488 | [-0.0221, 0.1184] |
| 65 | weighted_forest-forest | -0.0621 | [-0.1093, -0.0019] |

All tuned versus logistic intervals include zero. The experiment does not establish a reliable boosting advantage.
