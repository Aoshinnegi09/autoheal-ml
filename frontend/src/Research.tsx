import { useState } from "react";
import a from "../../docs/research-v1/research-63.json";
import b from "../../docs/research-v1/research-64.json";
import c from "../../docs/research-v1/research-65.json";
import { fmt, inr, ms, pct, short } from "./domain";
import Holdout from "./Holdout";
import { Bars, Panel, Table } from "./ui";

function Curve({ points, roc = false }: { points: number[][]; roc?: boolean }) {
	const name = roc ? "ROC" : "Precision–recall";
	const line = points.map((p) => [roc ? p[3] : p[2], roc ? p[2] : p[1]]);
	return (
		<figure>
			<figcaption>{name} · sampled validation points</figcaption>
			<svg viewBox="0 0 300 152" width="100%" role="img" aria-label={name}>
				<title>{name}</title>
				{[0, 0.5, 1].map((t) => (
					<g key={t}>
						<path stroke="var(--line)" d={`M34 ${120 - 110 * t}H292`} />
						<text x="3" y={124 - 110 * t} fill="currentColor" fontSize="10">
							{t}
						</text>
					</g>
				))}
				{roc && (
					<path
						d="M34 120L292 10"
						stroke="var(--muted)"
						strokeDasharray="4 4"
					/>
				)}
				<polyline
					fill="none"
					stroke="var(--accent)"
					strokeWidth="2"
					points={line
						.map(([x, y]) => `${34 + x * 258},${120 - y * 110}`)
						.join(" ")}
				/>
				<text x="34" y="136" fontSize="10" fill="currentColor">
					0
				</text>
				<text x="285" y="136" fontSize="10" fill="currentColor">
					1
				</text>
				<text
					x="160"
					y="143"
					textAnchor="middle"
					fontSize="10"
					fill="currentColor"
				>
					{roc ? "False-positive rate → recall" : "Recall → precision"}
				</text>
			</svg>
			<details>
				<summary>{name} data</summary>
				<Table
					heads={
						roc ? ["False-positive rate", "Recall"] : ["Recall", "Precision"]
					}
					rows={line.map(([x, y]) => [pct(x), pct(y)])}
				/>
			</details>
		</figure>
	);
}
const runs = [a, b, c];
export default function Research() {
	const [index, choose] = useState(0);
	const r = runs[index],
		t = r.models.tuned,
		v = t.validation,
		cal = t.calibration.fixed;
	return (
		<Panel title="Research · synthetic development">
			<Holdout />
			<div className="row">
				<select
					aria-label="Research seed"
					value={index}
					onChange={(e) => choose(Number(e.target.value))}
				>
					{runs.map((run, i) => (
						<option key={run.run} value={i}>
							Seed {run.seed}
						</option>
					))}
				</select>
				<span>
					{r.version} · {r.n} transactions · Run {short(r.run)}
				</span>
			</div>
			<p>
				Recorded research only · No serving bundle or promotion evaluation.
				Separate from the recovery scenarios and connected workspace.
			</p>
			<h3>
				Validation · {v.positives} positives among {v.n} mature outcomes
			</h3>
			<p>
				AP measures ranking. Recall and workload use a fixed 0.5 cutoff.
				Isolation uses an anomaly score.
			</p>
			<Table
				heads={[
					"Design",
					"AP",
					"ROC-AUC",
					"Recall",
					"Workload",
					"Fit",
					"Batch inference",
					"RSS MiB",
				]}
				rows={Object.entries(r.models).map(([key, m]) => [
					key.replaceAll("_", " "),
					fmt(m.validation.average_precision),
					fmt(m.validation.roc_auc),
					pct(m.validation.recall),
					pct(m.validation.alert_rate),
					ms(m.fit_s * 1000),
					ms(m.predict_ms),
					fmt(m.rss_mib, 1),
				])}
			/>
			<h3>Tuned histogram boosting</h3>
			<p>
				At 0.5 · TN {v.tn} · FP {v.fp} · FN {v.fn} · TP {v.tp}. Curves show a
				sample of the ranking. Areas use all scores.
			</p>
			<div className="pair">
				<Curve points={v.points} />
				<Curve points={v.points} roc />
			</div>
			<details>
				<summary>Search · {r.search.trials.length} temporal trials</summary>
				<Table
					heads={[
						"Leaves",
						"Rate",
						"Balanced",
						"Fold 1 AP",
						"Fold 2 AP",
						"Mean AP",
					]}
					rows={r.search.trials.map((x) => [
						String(x.params[0]),
						String(x.params[1]),
						String(x.params[2]),
						fmt(x.fold_ap[0]),
						fmt(x.fold_ap[1]),
						fmt(x.mean_ap),
					])}
				/>
			</details>
			<details>
				<summary>Calibration and review capacity</summary>
				<p>
					Later threshold window · {cal.n} eligible · Brier{" "}
					{fmt(t.later_raw.brier, 4)} raw → {fmt(cal.brier, 4)} sigmoid.
					Threshold chosen on this same window. Costs are simulated.
				</p>
				<Bars
					title="Reliability by occupied score bin"
					rows={cal.bins.map(([i, n, p, y]) => ({
						name: `${i * 10}% · n=${n}`,
						Score: 100 * p,
						Observed: 100 * y,
					}))}
					keys={["Score", "Observed"]}
					percent
				/>
				<Table
					heads={["Cutoff", "Reviews", "Recall", "FPR", "Cost"]}
					rows={[...t.tradeoffs, t.selected].map((x) => [
						fmt(x.threshold, 5),
						x.tp + x.fp,
						pct(x.recall),
						pct(x.fpr),
						inr(x.cost_minor),
					])}
				/>
				<p>
					Last row is the selected policy. Capacity {r.policy.capacity} reviews.
				</p>
			</details>
			<details>
				<summary>Feature importance and local explanation</summary>
				<Table
					heads={["Group", "Validation AP loss", "Later AP loss"]}
					rows={Object.entries(t.explain.permutation_ap_loss).map(
						([k, value]) => [
							k,
							fmt(value, 4),
							fmt(t.later_importance[k as keyof typeof t.later_importance], 4),
						],
					)}
				/>
				<p>
					Logistic baseline · Largest signed contributions to the first
					validation logit. Associations do not establish causes.
				</p>
				<Table
					heads={["Transformed feature", "Log-odds contribution"]}
					rows={Object.entries(r.models.logistic.explain.local).map(
						([k, value]) => [k, fmt(value, 4)],
					)}
				/>
			</details>
		</Panel>
	);
}
