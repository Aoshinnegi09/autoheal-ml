import { useState } from "react";
import d from "../../docs/cpu-v1/811.json";
import f from "../../docs/cpu-v1/812.json";
import g from "../../docs/cpu-v1/813.json";
import a from "../../docs/holdout-v1/h64-707.json";
import b from "../../docs/holdout-v1/h64-708.json";
import c from "../../docs/holdout-v1/h64-709.json";
import policies from "../../docs/holdout-v1/policies.json";
import { fmt, inr, pct, short } from "./domain";
import { Table } from "./ui";

const runs = [a, b, c, d, f, g];
const decision = (score: number, cut: number) =>
	score >= cut ? "Review" : "Pass";
export default function Holdout() {
	const [index, choose] = useState(0);
	const [sample, pick] = useState(0);
	const [edit, change] = useState(0);
	const [limit, capacity] = useState<"1" | "5" | "10" | "20">("5");
	const r = runs[index],
		e = r.examples[sample],
		o = e.variants[0],
		v = e.variants[edit];
	const p = policies[String(r.seed) as keyof typeof policies];
	const native = "xgb" in r.models ? r.models.xgb.artifact : null;
	const result = decision(v.score, e.threshold);
	return (
		<details>
			<summary>Independent holdout &amp; what-if lab</summary>
			<p>
				Synthetic research only · days 46–50 · {r.positives} positives / {r.n}{" "}
				eligible · {pct(r.positives / r.n)} prevalence · run {short(r.run)}
			</p>
			<p>
				PaySim · External evaluation deferred. All results below use synthetic
				behavior-v1.
			</p>
			<div className="row">
				<label>
					Holdout seed{" "}
					<select
						value={index}
						onChange={(ev) => {
							choose(Number(ev.target.value));
							pick(0);
							change(0);
						}}
					>
						{runs.map((item, i) => (
							<option key={item.seed} value={i}>
								{item.seed} · {i < 3 ? "Original holdout" : "CPU comparison"}
							</option>
						))}
					</select>
				</label>
				<label>
					Review budget{" "}
					<select
						value={limit}
						onChange={(ev) => capacity(ev.target.value as typeof limit)}
					>
						{["1", "5", "10", "20"].map((x) => (
							<option key={x} value={x}>
								{x}%
							</option>
						))}
					</select>
				</label>
			</div>
			<h3>Matched fits · calibrated scores</h3>
			<p>
				Top-ranked batch at the chosen budget. The last two columns use the
				separate frozen cutoff. All candidates withheld.
			</p>
			<Table
				heads={[
					"Model",
					"AP",
					"Precision @ K",
					"Recall @ K",
					"Cost @ K",
					"Cutoff cost",
					"Limits",
				]}
				rows={Object.entries(r.models).map(([name, m]) => [
					name,
					fmt(m.fixed.average_precision),
					pct(m.capacity[limit].precision),
					pct(m.capacity[limit].recall),
					inr(m.capacity[limit].cost_minor),
					inr(m.selected.cost_minor),
					m.selected.within_limits ? "Met" : "Failed",
				])}
			/>
			<p>
				{native
					? "XGBoost minus histogram boosting"
					: "Weighted boost minus logistic"}{" "}
				AP · paired 95% interval{" "}
				{r.paired.interval.map((x) => fmt(x)).join(" to ")}
			</p>
			<details>
				<summary>Model cards and reliability</summary>
				{Object.entries(r.models).map(([name, m]) => (
					<details key={name}>
						<summary>
							{name} · {short(m.id)}
						</summary>
						<p>
							{r.reason}. Threshold {fmt(m.selected.threshold)} · workload{" "}
							{pct(m.selected.alert_rate)} · Brier {fmt(m.raw.brier)} →{" "}
							{fmt(m.fixed.brier)} · ECE {fmt(m.fixed.ece)}
						</p>
						<Table
							heads={["Bin", "Count", "Predicted", "Observed"]}
							rows={m.fixed.bins.map(([bin, n, p, y]: number[]) => [
								bin,
								n,
								pct(p),
								pct(y),
							])}
						/>
					</details>
				))}
			</details>
			{native && (
				<details>
					<summary>Native XGBoost contributions</summary>
					<p>
						Unweighted CPU booster · first evaluation case · raw log odds before
						calibration. Baseline {fmt(native.bias)} · margin{" "}
						{fmt(native.margin)} · probability {pct(native.probability)}.
					</p>
					<Table
						heads={["Leading term", "Log odds"]}
						rows={[
							...Object.entries(native.local).map(([k, x]) => [
								k,
								fmt(Number(x), 4),
							]),
							["Other terms", fmt(native.other, 4)],
						]}
					/>
					<p>
						Largest reconstruction error across {native.restored} cases ·{" "}
						{native.max_error.toExponential(2)}. Associations only.
					</p>
				</details>
			)}
			<h3>What-if · hypothetical transaction</h3>
			<p>
				{native
					? "Boundary examples · deliberately nearest to 0.5, not representative."
					: "First two eligible examples."}{" "}
				Precomputed raw logistic predictions.
			</p>
			<p>
				Raw logistic {short(r.models.logistic.id)} · cutoff {pct(e.threshold)} ·{" "}
				{e.category} · {e.time}
			</p>
			<div className="row">
				<label>
					Example{" "}
					<select
						value={sample}
						onChange={(ev) => {
							pick(Number(ev.target.value));
							change(0);
						}}
					>
						{r.examples.map((x, i) => (
							<option key={x.time} value={i}>
								{inr(x.variants[0].amount)} · {x.variants[0].channel}
							</option>
						))}
					</select>
				</label>
				<label>
					Hypothetical inputs{" "}
					<select
						value={edit}
						onChange={(ev) => {
							const i = Number(ev.target.value);
							if (Number.isInteger(i) && e.variants[i]) change(i);
						}}
					>
						{e.variants.map((x, i) => (
							<option key={x.channel + x.amount} value={i}>
								{inr(x.amount)} · {x.channel}
							</option>
						))}
					</select>
				</label>
				<button type="button" onClick={() => change(0)}>
					Reset inputs
				</button>
			</div>
			<p aria-live="polite">
				Original {pct(o.score)} · {decision(o.score, e.threshold)} →
				hypothetical {pct(v.score)} · {result} · Δ{" "}
				{fmt((v.score - o.score) * 100, 2)} pp ·{" "}
				{result === decision(o.score, e.threshold)
					? "Decision unchanged"
					: "Decision changed"}
			</p>
			<p>
				Precomputed sensitivity with identical history. No live action or causal
				inference.
			</p>
			<Table
				heads={["Leading original terms", "Log odds"]}
				rows={Object.entries(e.terms).map(([k, x]) => [k, fmt(x)])}
			/>
			{edit !== 0 && (
				<>
					<Table
						heads={["Contribution change", "Δ log odds"]}
						rows={Object.entries(v.delta).map(([k, x]) => [k, fmt(Number(x))])}
					/>
					<Table
						heads={["Changed feature", "Before", "After"]}
						rows={Object.entries(v.changed).map(([k, x]) => [
							k,
							String(Reflect.get(e.original, k)),
							String(x),
						])}
					/>
				</>
			)}
			<details>
				<summary>Original feature values</summary>
				<Table
					heads={["Feature", "Value"]}
					rows={Object.entries(e.original).map(([k, x]) => [k, String(x)])}
				/>
			</details>
			{"domain" in r && (
				<>
					<h3>Domain investigation</h3>
					<p>
						Held-out AUC {fmt(r.domain.auc)} · shuffled 95th percentile{" "}
						{fmt(r.domain.null95)} · amount PSI {fmt(r.domain.amount.psi)}. This
						checks distinguishability only.
					</p>
					<h3>Separate recovery experiment · modeled cost</h3>
					<Table
						heads={[
							"Scenario",
							"Static",
							"Scheduled",
							"Adaptive",
							"Adaptive attempts",
						]}
						rows={Object.entries(p).map(([k, x]) => [
							k,
							inr(x.static.cost_minor),
							inr(x.scheduled.cost_minor),
							inr(x.adaptive.cost_minor),
							x.adaptive.attempts.length,
						])}
					/>
				</>
			)}
		</details>
	);
}
