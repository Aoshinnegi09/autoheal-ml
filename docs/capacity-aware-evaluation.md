# Comparing decisions at equal capacity

Equal seed means. One prespecified fit and one sigmoid per family. Equal search count does not equal CPU time. Fit seconds include calibration. Batch ms include input conversion for 272–275 cases. Fixed and selected costs use sigmoid probabilities. The frozen cutoff can exceed the operating budget on later data.

|Family|AP|AUC|Raw Brier|Sigmoid Brier|Selected recall|Workload|Fixed ₹|Selected ₹|Fit s|Batch ms|Limits met|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|Logistic|.3439|.7234|.1021|.1001|.1541|.0378|16675|14879|.400|23.39|2/3|
|Balanced|.3346|.7157|.1688|.1007|.1062|.0256|16177|15697|.273|23.24|1/3|
|Forest|.3834|.7433|.1001|.0984|.1838|.0451|15852|14388|.280|24.01|1/3|
|Boost|.4096|.7540|.0989|.0964|.2200|.0524|15024|13729|.412|23.13|2/3|
|Weighted boost|.3896|.7397|.1603|.0975|.2396|.0536|16511|13394|.409|22.67|2/3|

Boost ranked best on average. Weighted boost cost less with slightly higher workload. Balanced logistic used the least capacity. Latency differences are noisy single measurements. No family satisfied all limits on every seed. Each JSON includes precision, F1, FPR, FNR, cost components, cost per transaction, ECE and reliability bins. Limited calibration positives argue against flexible isotonic fitting.

## Retrospective batch ranking for unweighted boost
|Budget|Precision|Recall|Mean cost ₹|
|---|---:|---:|---:|
|1%|1.000|.0572|16504|
|5%|.6154|.2287|13551|
|10%|.4074|.3145|12134|
|20%|.3296|.5149|8793|

At 1% only two decisions per seed drive precision. Ranking requires the entire batch. Larger budgets exceed operational limits and are sensitivity studies only. Every miss costs ₹500, every false alarm ₹5 and each review ₹2. These assumptions simplify actual investigations. No realized savings.

## Step 65 · independent CPU comparison

The earlier study had four recall failures across 707–708 and three review overruns on 709. In this new study five configurations exceeded 16 reviews on 811, two missed recall on 812 and one missed recall on 813. All met the FPR limit. These distinct failure modes matter more than mean accuracy.

|Seed|Selection fraud|Later fraud|XGB cutoff|Reviews|Recall|XGB AP|Paired AP difference 95% vs histogram|
|---|---:|---:|---:|---:|---:|---:|---|
|811|32/279|44/272|.3392|18|.273|.5378|−.0410 to .0819|
|812|28/278|31/280|.2546|16|.129|.2204|−.0099 to .0458|
|813|43/275|29/275|.2876|13|.138|.2969|−.0041 to .0692|

Small positive counts make recall jump by 2.3–3.4 points per event. Prevalence changes from 11.5% to 16.2% on 811 and 15.6% to 10.5% on 813. Fixed cutoffs cannot guarantee a fixed number of investigations. Ranking varies materially between seeds. Those observations are consistent with threshold instability. They do not identify drift, noise, account mix or overfitting as a single cause. Each interval resamples accounts 300 times. All include zero.

Equal seed means, calibrated ranking, raw and sigmoid Brier, costs in INR at sigmoid 0.5 and selection cutoff, training excluding calibration and batch inference in ms. No latency SLA inferred.

|Family|AP|ROC-AUC|Brier raw → sigmoid|ECE|Recall|Workload|Fixed ₹|Selected ₹|Fit ms|Batch ms|
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
|Logistic|.3499|.7394|.0974 → .0965|.0360|.1823|.0460|15687|14055|250|22.70|
|Balanced|.3372|.7420|.1819 → .0977|.0315|.1943|.0533|15853|13733|173|23.55|
|Forest|.2999|.7142|.1017 → .1014|.0412|.1227|.0423|16185|15058|177|23.21|
|Histogram|.3267|.7319|.1008 → .0991|.0426|.1134|.0363|16197|15215|308|23.20|
|Weighted histogram|.3737|.7465|.1725 → .0969|.0336|.2029|.0521|17004|13730|314|22.72|
|XGBoost|.3517|.7341|.1000 → .0988|.0349|.1799|.0569|16022|14076|249|41.14|
|Weighted XGBoost|.3192|.7225|.1783 → .0998|.0466|.1393|.0401|16845|14717|239|41.46|

Top 1/5/10/20% on XGBoost yielded precision .667/.454/.441/.299 and recall .038/.165/.341/.456, with mean costs ₹16674/14397/11465/9470. These retrospective ranked queues use full batches. Increasing capacity is not an authorized operating-policy change. No model qualified. Evidence includes F1, F-beta, confusion, error rates, MCC, balanced accuracy, reliability bins and separate cost components in [each seed report](cpu-v1/).
