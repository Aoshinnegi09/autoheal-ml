# Synthetic research cards

[Shared intended use, periods, uncertainty and controls](model-governance.md). These cards prohibit financial use.

## Seed 707 · 35 positives in 275 evaluations

Dataset `ed21534ef2c319325a45cc7442b0cf3ab173eab7483db3340d380de8c624f151` with 201 positives among 1907 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · 23055900ff4c

Parameters `{"C": 0.010487676979549028, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2168, Brier 0.1091.

Threshold 0.36182, reviews 3, recall 0.000, FPR 0.013, modeled ₹17521.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to recall below 10%.

### boost · e1589ae45ea0

Parameters `{"categorical_features": "from_dtype", "class_weight": null, "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3283, Brier 0.1036.

Threshold 0.37181, reviews 15, recall 0.171, FPR 0.037, modeled ₹14575.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### forest · 94ba374ed151

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "class_weight": null, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "max_leaf_nodes": null, "max_samples": null, "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "monotonic_cst": null, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3196, Brier 0.1043.

Threshold 0.34968, reviews 13, recall 0.143, FPR 0.033, modeled ₹15066.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### logistic · 738ace91f4bc

Parameters `{"C": 0.010487676979549028, "class_weight": null, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2018, Brier 0.1101.

Threshold 0.32632, reviews 10, recall 0.057, FPR 0.033, modeled ₹16560.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to recall below 10%.

### weighted_boost · cd064927dcd2

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2965, Brier 0.1053.

Threshold 0.35344, reviews 11, recall 0.114, FPR 0.029, modeled ₹15557.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

## Seed 708 · 36 positives in 275 evaluations

Dataset `968e5c432f8cc05370688cbbf28b939a563da1491d1f2a2d2af5f3cbc653c12d` with 178 positives among 1904 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · 641ac98431e4

Parameters `{"C": 0.010504201680672268, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3022, Brier 0.1050.

Threshold 0.42714, reviews 5, recall 0.083, FPR 0.008, modeled ₹16520.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to recall below 10%.

### boost · d03c4bc68f55

Parameters `{"categorical_features": "from_dtype", "class_weight": null, "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4440, Brier 0.0972.

Threshold 0.45867, reviews 9, recall 0.194, FPR 0.008, modeled ₹14528.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### forest · c67f86a1d0a3

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "class_weight": null, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "max_leaf_nodes": null, "max_samples": null, "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "monotonic_cst": null, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3570, Brier 0.1044.

Threshold 0.33207, reviews 5, recall 0.056, FPR 0.013, modeled ₹17025.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to recall below 10%.

### logistic · fb3af7534913

Parameters `{"C": 0.010504201680672268, "class_weight": null, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3123, Brier 0.1047.

Threshold 0.37817, reviews 7, recall 0.111, FPR 0.013, modeled ₹16029.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### weighted_boost · 998d9c146551

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4113, Brier 0.0984.

Threshold 0.41718, reviews 11, recall 0.222, FPR 0.013, modeled ₹14037.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

## Seed 709 · 34 positives in 272 evaluations

Dataset `57741d5ad20ba0acdb3d5d0f45bc7648b3bc1f78552b1855491325c4559ce99f` with 171 positives among 1897 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · fa544cda0480

Parameters `{"C": 0.010542962572482866, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4848, Brier 0.0879.

Threshold 0.39621, reviews 13, recall 0.235, FPR 0.021, modeled ₹13051.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### boost · a92dd819549c

Parameters `{"categorical_features": "from_dtype", "class_weight": null, "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4565, Brier 0.0884.

Threshold 0.42167, reviews 19, recall 0.294, FPR 0.038, modeled ₹12083.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to review volume above 16.

### forest · ceb0432cbc3a

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "class_weight": null, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "max_leaf_nodes": null, "max_samples": null, "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "monotonic_cst": null, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4738, Brier 0.0867.

Threshold 0.34578, reviews 19, recall 0.353, FPR 0.029, modeled ₹11073.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to review volume above 16.

### logistic · 83981a1abaa6

Parameters `{"C": 0.010542962572482866, "class_weight": null, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "n_jobs": null, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.5177, Brier 0.0855.

Threshold 0.36259, reviews 14, recall 0.294, FPR 0.017, modeled ₹12048.00. Operating limits met = True.

Withheld because synthetic research only, release gates untested.

### weighted_boost · ba20cba1268c

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "interaction_cst": null, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_depth": null, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "monotonic_cst": null, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4611, Brier 0.0886.

Threshold 0.38552, reviews 22, recall 0.382, FPR 0.038, modeled ₹10589.00. Operating limits met = False.

Withheld because synthetic research only, release gates untested.

Failed due to review volume above 16.

## Step 65 · CPU comparison v1

Synthetic behavior-v1 only. See [CPU protocol](cpu-v1/protocol.md).

## Seed 811 · 44 positives in 272 evaluations

Dataset `f27a090412e38a844c8c0af8f0aacbd792d744c651f29a2eb9d65c032bf7a162` with 180 positives among 1905 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · 80b965ef6353

Parameters `{"C": 0.010498687664041995, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.5071, Brier 0.1097.

Threshold 0.33266, reviews 24, recall 0.318, FPR 0.044, modeled ₹15098.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

Failed due to review volume above 16.

### boost · dfd5664967b7

Parameters `{"categorical_features": "from_dtype", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.5001, Brier 0.1103.

Threshold 0.41691, reviews 11, recall 0.205, FPR 0.009, modeled ₹17532.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### forest · c4c1cf3a0553

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.4654, Brier 0.1141.

Threshold 0.34650, reviews 15, recall 0.205, FPR 0.026, modeled ₹17560.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### logistic · ca21ce3e0734

Parameters `{"C": 0.010498687664041995, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.5175, Brier 0.1071.

Threshold 0.39628, reviews 18, recall 0.250, FPR 0.031, modeled ₹16571.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

Failed due to review volume above 16.

### weighted_boost · 419a0c66481c

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.5178, Brier 0.1122.

Threshold 0.35458, reviews 18, recall 0.273, FPR 0.026, modeled ₹16066.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

Failed due to review volume above 16.

### weighted_xgb · 54343b103488

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 9.583333333333334, "tree_method": "hist"}`

Sigmoid AP 0.4678, Brier 0.1139.

Threshold 0.36522, reviews 17, recall 0.250, FPR 0.026, modeled ₹16564.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 61148 bytes, SHA-256 `86d54311164a52b48fdeb7a6ce4e8dee91f4533a36591e7568c1062fc6325c56`.

Failed due to review volume above 16.

### xgb · d6394f28c7ce

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 1, "tree_method": "hist"}`

Sigmoid AP 0.5378, Brier 0.1110.

Threshold 0.33916, reviews 18, recall 0.273, FPR 0.026, modeled ₹16066.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 60534 bytes, SHA-256 `5fd77a2a7ec8ec6cb3de3dfd837a9f65bbe4aa9506d0109382cf9dc24be4d666`.

Failed due to review volume above 16.

## Seed 812 · 31 positives in 280 evaluations

Dataset `ac6ab4e1a33e1db37cd4af166b8a0386bbf56f8f453513ac851a9773d2197530` with 187 positives among 1906 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · f587d1053619

Parameters `{"C": 0.01049317943336831, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2215, Brier 0.0957.

Threshold 0.27214, reviews 15, recall 0.161, FPR 0.040, modeled ₹13080.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### boost · da844f88d8f7

Parameters `{"categorical_features": "from_dtype", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2096, Brier 0.0965.

Threshold 0.37066, reviews 8, recall 0.032, FPR 0.028, modeled ₹15051.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

Failed due to recall below 10%.

### forest · a81b6386f5bb

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.1910, Brier 0.0994.

Threshold 0.30150, reviews 14, recall 0.129, FPR 0.040, modeled ₹13578.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### logistic · e1de1b87de99

Parameters `{"C": 0.01049317943336831, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2264, Brier 0.0957.

Threshold 0.27941, reviews 13, recall 0.194, FPR 0.028, modeled ₹12561.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### weighted_boost · 5f5a325afd28

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2814, Brier 0.0914.

Threshold 0.32232, reviews 10, recall 0.129, FPR 0.024, modeled ₹13550.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### weighted_xgb · 03f8ca87fd53

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 9.192513368983958, "tree_method": "hist"}`

Sigmoid AP 0.2307, Brier 0.0932.

Threshold 0.31984, reviews 4, recall 0.065, FPR 0.008, modeled ₹14518.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 61284 bytes, SHA-256 `44fe5d46f450069267c0010d160ff79330f4afb8c24434171b0616ce99296816`.

Failed due to recall below 10%.

### xgb · 8c4e6940cf24

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 1, "tree_method": "hist"}`

Sigmoid AP 0.2204, Brier 0.0955.

Threshold 0.25457, reviews 16, recall 0.129, FPR 0.048, modeled ₹13592.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 60602 bytes, SHA-256 `8e0b1c490416fcb195cc40a2ed72be4d0e0da8312427efd8602c905eab66be6b`.

## Seed 813 · 29 positives in 275 evaluations

Dataset `24d7564e4ada9ee510008595a39783b0fbdd2b3ea8b792559bd379aa3cecf099` with 199 positives among 1926 training examples. Feature schema `e798c13991a30394867b90998fa7604f41f8ab106249769e2d6b6c2e909750cc`.

### balanced · 98852c6b7297

Parameters `{"C": 0.010384215991692626, "class_weight": "balanced", "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2830, Brier 0.0876.

Threshold 0.35374, reviews 5, recall 0.103, FPR 0.008, modeled ₹13020.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### boost · b4b58c8b34dd

Parameters `{"categorical_features": "from_dtype", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2703, Brier 0.0905.

Threshold 0.40318, reviews 11, recall 0.103, FPR 0.033, modeled ₹13062.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### forest · 5d211fa90437

Parameters `{"bootstrap": true, "ccp_alpha": 0.0, "criterion": "gini", "max_depth": 5, "max_features": "sqrt", "min_impurity_decrease": 0.0, "min_samples_leaf": 20, "min_samples_split": 40, "min_weight_fraction_leaf": 0.0, "n_estimators": 12, "n_jobs": 1, "oob_score": false, "random_state": 42, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.2432, Brier 0.0907.

Threshold 0.40384, reviews 6, recall 0.034, FPR 0.020, modeled ₹14037.00. Operating limits met = False.

Withheld because Synthetic research only. No release approval..

Failed due to recall below 10%.

### logistic · a01ae27cc57e

Parameters `{"C": 0.010384215991692626, "dual": false, "fit_intercept": true, "intercept_scaling": 1, "l1_ratio": 0.0, "max_iter": 200, "penalty": "deprecated", "random_state": 42, "solver": "lbfgs", "tol": 1e-08, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3058, Brier 0.0866.

Threshold 0.35937, reviews 7, recall 0.103, FPR 0.016, modeled ₹13034.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### weighted_boost · bd9dec2b85fd

Parameters `{"categorical_features": "from_dtype", "class_weight": "balanced", "early_stopping": false, "l2_regularization": 1, "learning_rate": 0.06, "loss": "log_loss", "max_bins": 63, "max_features": 1.0, "max_iter": 32, "max_leaf_nodes": 7, "min_samples_leaf": 20, "n_iter_no_change": 10, "random_state": 42, "scoring": "loss", "tol": 1e-07, "validation_fraction": 0.1, "verbose": 0, "warm_start": false}`

Sigmoid AP 0.3220, Brier 0.0870.

Threshold 0.36719, reviews 15, recall 0.207, FPR 0.037, modeled ₹11575.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

### weighted_xgb · ca4bae1279e1

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 8.678391959798995, "tree_method": "hist"}`

Sigmoid AP 0.2592, Brier 0.0923.

Threshold 0.36707, reviews 12, recall 0.103, FPR 0.037, modeled ₹13069.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 61148 bytes, SHA-256 `d2510558e67796d6fc32a5d52dd765f7efec61402175def7d3c9e71ddfacebc2`.

### xgb · c27eb8942373

Parameters `{"device": "cpu", "enable_categorical": false, "eval_metric": "logloss", "learning_rate": 0.06, "max_bin": 63, "max_depth": 3, "min_child_weight": 5, "n_estimators": 32, "n_jobs": 1, "objective": "binary:logistic", "random_state": 42, "reg_lambda": 1, "scale_pos_weight": 1, "tree_method": "hist"}`

Sigmoid AP 0.2969, Brier 0.0900.

Threshold 0.28755, reviews 13, recall 0.138, FPR 0.037, modeled ₹12571.00. Operating limits met = True.

Withheld because Synthetic research only. No release approval..

CPU booster 3.2.0, 60604 bytes, SHA-256 `e750dd3552edf828eabb89ea67ebbfb415d25a6fd2b0effd012e3cc0a884164f`.
