import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { type Client, useData } from "./api";
import {
	archive,
	cohorts,
	type Drift,
	descriptions,
	duration,
	fmt,
	inr,
	label,
	type Metrics,
	ms,
	pct,
	points,
	type Scenario,
	short,
	utc,
} from "./domain";
import {
	Badge,
	Bars,
	Facts,
	Gates,
	Identifier,
	Loading,
	Matrix,
	Panel,
	Table,
	Technical,
	Tile,
	Timeline,
} from "./ui";

type Props = { s: Scenario; client: Client | null };
const percent = (v?: number | null) =>
	v == null ? null : Math.round(v * 10000) / 100;
export const columns = [
	"Cohort",
	"Avg precision",
	"Recall",
	"Precision",
	"F1",
	"ROC AUC",
	"FPR",
	"FNR",
	"Brier",
	"Simulated INR",
];
export function row(name: string, m: Metrics) {
	return [
		name,
		pct(m.average_precision),
		pct(m.recall),
		pct(m.precision),
		pct(m.f1),
		fmt(m.roc_auc),
		pct(m.fpr),
		pct(m.fnr),
		fmt(m.brier),
		inr(m.cost_minor),
	];
}
function Trend({ s, filter }: { s: Scenario; filter?: string }) {
	return (
		<Bars
			percent
			keys={["Avg precision", "Recall", "False positive rate"]}
			rows={cohorts(s)
				.filter((c) => !filter || c.model === filter)
				.map(({ name, metrics: m }) => ({
					name,
					"Avg precision": percent(m.average_precision),
					Recall: percent(m.recall),
					"False positive rate": percent(m.fpr),
				}))}
		/>
	);
}
export function Distribution({
	d,
	arms = false,
}: {
	d?: Drift | null;
	arms?: boolean;
}) {
	return d?.counts?.[0] ? (
		<Bars
			title="Binned observations"
			unit="events"
			keys={arms ? ["Control", "Challenger"] : ["Reference", "Current"]}
			rows={d.counts[0].map((v, i) => ({
				name: d.categories?.[i] ?? "Bin " + (i + 1),
				[arms ? "Control" : "Reference"]: v,
				[arms ? "Challenger" : "Current"]: d.counts?.[1]?.[i] ?? null,
			}))}
		/>
	) : (
		<p>Distribution bins unavailable.</p>
	);
}
export function Overview({ s }: { s: Scenario }) {
	const c = cohorts(s).at(-1),
		stage = s.stages?.at(-1);
	return (
		<>
			<div className="tiles">
				<Tile
					name="Transactions"
					value={fmt(s.comparison?.n ?? s.windows?.at(-1)?.n, 0)}
					detail={
						s.comparison ? "Common strategy cohort" : "Latest observed window"
					}
					help="Number of observations in the indicated sample"
				/>
				<Tile
					name="Average precision"
					value={pct(c?.metrics.average_precision)}
					detail={
						(c?.name ?? "No cohort") +
						" · reference " +
						pct(
							s.healthy_reference?.average_precision ??
								s.reference?.average_precision,
						)
					}
					help="Ranking quality across recall levels"
				/>
				<Tile
					name="Recall"
					value={pct(c?.metrics.recall)}
					detail={fmt(c?.arm?.positive) + " mature positives"}
					help="Share of known fraud detected"
				/>
				<Tile
					name="Recovery state"
					value={<Badge value={s.state ?? s.action} />}
					detail={"Active · " + short(s.active_model)}
					help="Last recorded decision in this isolated scenario"
				/>
			</div>
			<div className="split">
				<div className="stack">
					<Panel title="Model performance" to="performance">
						<p>
							Effective routing by cohort ·{" "}
							{utc(c?.time ?? s.timeline?.at(-1)?.at)}
						</p>
						<Trend s={s} />
					</Panel>
					<Panel title="Business impact" to="impact">
						<p>Simulated INR · common cohort</p>
						<Costs s={s} />
					</Panel>
				</div>
				<div className="stack">
					<Panel title="Recovery timeline" to="healing">
						<Timeline steps={s.timeline} />
					</Panel>
					<Panel title="Release health" to="deployments">
						<Identifier id={s.active_model} />
						<Facts
							data={{
								stage: stage?.stage,
								quality: s.windows?.at(-1)?.quality.status,
								score_psi:
									s.windows?.at(-1)?.score_psi ??
									s.stages?.findLast((x) => x.scores)?.scores?.psi,
								traffic_pct: stage?.observed_pct,
								errors: stage?.errors,
								rollback_count: s.rollback_count,
							}}
						/>
					</Panel>
				</div>
			</div>
			<div className="pair">
				<Panel title="Prediction distribution" to="drift">
					<Distribution arms d={s.stages?.findLast((x) => x.scores)?.scores} />
				</Panel>
				<Panel title="Score drift · PSI" to="drift">
					<Bars
						keys={["PSI"]}
						rows={
							s.windows?.map((w, i) => ({
								name: "Window " + (i + 1),
								PSI: w.score_psi,
							})) ??
							s.stages
								?.filter((x) => x.scores)
								.map((x) => ({
									name: "Revision " + x.revision,
									PSI: x.scores?.psi ?? null,
								})) ??
							[]
						}
					/>
				</Panel>
			</div>
		</>
	);
}
export function Performance({ s }: { s: Scenario }) {
	const [filter, set] = useState("");
	const all = cohorts(s),
		cs = all.filter((x) => !filter || x.model === filter);
	return (
		<>
			<Panel title="Cohort comparison">
				<Trend s={s} filter={filter} />
				<p>
					Only aggregate metrics are retained. No continuous stream or threshold
					curves.
				</p>
				<select aria-label="Model" onChange={(e) => set(e.target.value)}>
					<option value="">All models</option>
					{Array.from(new Set(all.map((x) => x.model))).map(
						(m) =>
							m && (
								<option key={m} value={m}>
									{short(m)}
								</option>
							),
					)}
				</select>
				<Table heads={columns} rows={cs.map((x) => row(x.name, x.metrics))} />
			</Panel>
			<Panel title="Classification errors">
				<p>
					Rows show actual labels and columns show decisions. Prefer higher
					recall and average precision, and lower false positive rates and Brier
					scores on comparable cohorts.
				</p>
				<div className="matrices">
					{cs.map((c) => (
						<div key={c.name}>
							<h3>{c.name}</h3>
							<Matrix values={c.metrics.confusion} />
							<Technical data={c.metrics} />
						</div>
					))}
				</div>
			</Panel>
			<Panel title="Mature outcomes">
				<Technical data={cs} />
				<Table
					heads={[
						"Stage",
						"Mature",
						"Not mature",
						"Positive",
						"Negative",
						"Coverage",
						"Recall interval",
						"TN / FP",
						"FN / TP",
					]}
					rows={cs.map(({ name, arm: a, metrics: m }) => [
						name,
						a?.mature,
						a && a.n - a.mature,
						a?.positive,
						a?.negative,
						pct(a?.coverage),
						a?.recall_wilson?.map(pct).join(" – "),
						...[0, 1].map((i) => m.confusion?.[i]?.join(" / ")),
					])}
				/>
				<p>
					— indicates an undefined or unavailable estimate. Recall intervals use
					Wilson bounds where recorded.
				</p>
			</Panel>
		</>
	);
}
function Costs({ s }: { s: Scenario }) {
	const c = s.comparison;
	return c ? (
		<Table
			heads={[
				"Strategy",
				"Attempts",
				"Total INR",
				"Δ vs static",
				"Reduction",
				"Training",
			]}
			rows={(["static", "scheduled", "intelligent"] as const).map((k) => {
				const x = c[k],
					base = c.static.total_minor;
				return [
					label(k),
					x.attempts,
					inr(x.total_minor),
					inr(base - x.total_minor),
					pct(base ? (base - x.total_minor) / base : null),
					ms(x.training_ms),
				];
			})}
		/>
	) : (
		<p>Matched strategy comparison unavailable.</p>
	);
}
export function RecoveryCost({ s }: { s: Scenario }) {
	const a = s.stages?.find((x) => x.stage === "ACTIVE")?.effective;
	const b = s.stages?.find((x) => x.stage === "ROLLED_BACK")?.effective;
	const before = a?.metrics.cost_minor,
		after = b?.metrics.cost_minor;
	if (before == null || after == null) return null;
	return (
		<div className="callout">
			<b>Separate active and restored cohorts</b>
			<p>
				{inr(before)} across {a?.n} events → {inr(after)} across {b?.n} events.{" "}
				{before > 0
					? pct((before - after) / before) +
						" reduction in observed cohort cost."
					: ""}{" "}
				These observations use separate traffic windows. Strategy totals use a
				shared population.
			</p>
			<Table
				heads={["Cohort", "Avg precision", "Recall", "Simulated INR"]}
				rows={[
					[
						"Active",
						pct(a?.metrics.average_precision),
						pct(a?.metrics.recall),
						inr(before),
					],
					[
						"Restored",
						pct(b?.metrics.average_precision),
						pct(b?.metrics.recall),
						inr(after),
					],
				]}
			/>
		</div>
	);
}
export function Impact({ s }: { s: Scenario }) {
	const c = s.comparison;
	const strategies = ["static", "scheduled", "intelligent"] as const;
	return (
		<>
			<Panel title="Simulated INR · shared population">
				{c && (
					<>
						<Bars
							title="Strategy cost"
							unit="INR"
							keys={["Cost"]}
							rows={strategies.map((k) => ({
								name: label(k),
								Cost: c[k].total_minor / 100,
							}))}
						/>
						<p>
							{fmt(c.n)} shared events.{" "}
							{c.scheduled.total_minor === c.intelligent.total_minor
								? "Scheduled and intelligent strategies tie."
								: ""}{" "}
							{c.static.total_minor < c.intelligent.total_minor
								? "Static inference costs less in this case."
								: ""}
						</p>
					</>
				)}
				<Costs s={s} />
				<p>
					{s.comparison?.limitation} Synthetic data, seed sensitivity, label
					delays and temporal changes limit generalization. No realized savings.
				</p>
				<Facts
					data={{
						exposure: s.exposed_after_failure,
						training: ms(s.training_ms),
						rollback: ms(s.rollback_ms),
					}}
				/>
			</Panel>
			<Panel title="Effective charges by cohort">
				<RecoveryCost s={s} />
				<Table
					heads={[
						"Cohort",
						"False positives",
						"False negatives",
						"Cost",
						"Cost per event",
					]}
					rows={cohorts(s).map(({ name, metrics: m }) => [
						name,
						m.confusion?.[0]?.[1],
						m.confusion?.[1]?.[0],
						inr(m.cost_minor),
						inr(m.cost_per_event),
					])}
				/>
			</Panel>
			<Panel title="Recorded strategy results · simulated INR">
				<Bars
					title="Total strategy cost by case"
					unit="INR"
					keys={["Static", "Scheduled", "Intelligent"]}
					rows={archive.flatMap((x) =>
						x.comparison
							? [
									{
										name: x.scenario,
										Static: x.comparison.static.total_minor / 100,
										Scheduled: x.comparison.scheduled.total_minor / 100,
										Intelligent: x.comparison.intelligent.total_minor / 100,
									},
								]
							: [],
					)}
				/>
				<p>
					Compare within each case. Static can cost less. No strategy is
					universally superior.
				</p>
				<Table
					heads={["Scenario", "Static", "Scheduled", "Intelligent"]}
					rows={archive.flatMap((x) =>
						x.comparison
							? [
									[
										x.scenario,
										...[
											x.comparison.static,
											x.comparison.scheduled,
											x.comparison.intelligent,
										].map((y) => inr(y.total_minor)),
									],
								]
							: [],
					)}
				/>
			</Panel>
		</>
	);
}
export function Deployments({ s }: { s: Scenario }) {
	const stages = s.stages ?? [];
	return (
		<>
			<Panel title="Challenger exposure · %">
				<p>
					Canary labels show the configured percentage. Each bar measures the
					completed traffic window. The following decision sets the next route.
				</p>
				<Bars
					percent
					keys={["Configured", "Observed"]}
					rows={stages.map((x) => ({
						name:
							x.stage === "CANARY"
								? points(x.configured_pct) + " canary"
								: x.stage === "ROLLED_BACK"
									? "Restored"
									: label(x.stage),
						Configured: x.configured_pct,
						Observed: x.observed_pct,
					}))}
				/>
				<Table
					heads={[
						"Stage",
						"Configured %",
						"Actual %",
						"Events",
						"Errors",
						"Disagreement",
						"Overhead",
						"Serving",
						"Decision",
					]}
					rows={stages.map((x) => [
						label(x.stage),
						x.configured_pct,
						<span key={x.revision} title={String(x.observed_pct ?? "")}>
							{points(x.observed_pct)}
						</span>,
						x.n,
						x.errors,
						pct(x.disagreement),
						ms(x.overhead_ms),
						ms(x.serving_ms),
						<Badge
							key={x.revision}
							value={
								!x.supported
									? "insufficient"
									: x.passed === true
										? "passed"
										: x.passed === false
											? "failed"
											: "not checked"
							}
						/>,
					])}
				/>
			</Panel>
			<Panel title="Routing history">
				<Timeline steps={s.timeline} />
			</Panel>
			{stages.map((x) => (
				<Panel
					key={x.revision}
					title={label(x.stage) + " · revision " + x.revision}
				>
					<Table
						heads={columns}
						rows={[
							row("Incumbent", x.incumbent.metrics),
							row("Challenger", x.challenger.metrics),
						]}
					/>
					<h3>Eligibility checks</h3>
					<Gates gates={x.gates} />
					<Table
						heads={[
							"Arm",
							"Events",
							"Mature",
							"Positive",
							"Negative",
							"Coverage",
						]}
						rows={[x.incumbent, x.challenger, x.effective].map((a, i) => [
							["Incumbent", "Challenger", "Effective"][i],
							a.n,
							a.mature,
							a.positive,
							a.negative,
							pct(a.coverage),
						])}
					/>
					{x.segments && (
						<Table
							heads={["Channel", "Events", "Challenger routed"]}
							rows={Object.entries(x.segments).map(([k, v]) => [k, v[0], v[1]])}
						/>
					)}
					<Technical data={x} />
				</Panel>
			))}
		</>
	);
}
export function Workflow({ s, client, healing }: Props & { healing: boolean }) {
	const result = useData(client, "incidents?limit=20");
	const candidates = useData(client, "recovery/candidates?limit=20");
	const [q, set] = useState("");
	return (
		<>
			<div className="pair">
				<Panel title={healing ? "Recovery decision" : "Investigation"}>
					<Badge value={s.state ?? s.action} />
					<p>
						{label(s.timeline?.at(-1)?.reason ?? s.cause)} ·{" "}
						{utc(s.timeline?.at(-1)?.at)}
					</p>
					<Facts
						data={{
							scenario: s.scenario,
							detected_at: s.timeline?.find(
								(t) => t.state === "DETECTED" || t.reason.includes("fail"),
							)?.at,
							incident: s.incident_id ?? s.timeline?.[0]?.incident_id,
							suspected_cause: s.cause,
							action: s.action,
							active: s.active_model,
							previous: s.previous,
							decision: s.state,
							detection: duration(s.detection_s),
							recovery: duration(s.recovery_s),
							verification_delay: duration(s.verification_delay_s),
							execution: duration(s.elapsed_s),
						}}
					/>
					<p>
						{descriptions[s.scenario][1]} Associations alone cannot establish
						causation.
					</p>
					<Link to="/replay">Open historical replay →</Link>
				</Panel>
				<Panel title="Decision sequence">
					<Timeline steps={s.timeline} />
				</Panel>
			</div>
			{healing && (
				<Panel title="Retraining safeguards">
					<div className="gates">
						{s.timeline?.map((step, i) => (
							<div key={step.revision ?? step.sequence}>
								<small>{i + 1}</small>
								<Badge value={step.state} />
							</div>
						))}
					</div>
					<p>
						Distribution changes trigger investigation. Retraining requires
						usable data and mature labels. A candidate must pass independent
						evaluation, and release verification follows separately.
					</p>
				</Panel>
			)}
			<Panel title={client ? "Incident records" : "Recorded decision history"}>
				<input
					aria-label="Filter incidents"
					placeholder="Filter state, model or time"
					onChange={(e) => set(e.target.value.toLowerCase())}
				/>
				{client && !result.data ? (
					<Loading error={result.error} />
				) : (
					<Table
						heads={["Time", "Incident", "Model", "State", "Signal"]}
						rows={(result.data?.records ?? s.timeline ?? [])
							.filter((x) => JSON.stringify(x).toLowerCase().includes(q))
							.map((x) => [
								utc(x.at),
								<Identifier
									key="incident"
									id={x.incident_id ?? s.incident_id}
								/>,
								<Identifier key="model" id={x.model_id ?? x.active} />,
								label(x.state),
								label(x.reason),
							])}
					/>
				)}
			</Panel>
			<Panel title="Candidate review">
				<p>
					Only measured decisions appear here. A hold, block or rejection may be
					the intended safeguard.
				</p>
				{client && !candidates.data ? (
					<Loading error={candidates.error} />
				) : (
					(candidates.data?.records ?? s.candidates ?? []).map((c) => (
						<article key={c.candidate_id}>
							<h3>
								<Identifier id={c.candidate_id} /> · {label(c.verdict)}
							</h3>
							<p>
								{c.reasons.map((x) => label(x)).join(", ")} · Evaluation{" "}
								{ms(c.evaluation_ms)}
							</p>
							<Gates gates={c.gates} />
							{c.incumbent && c.challenger && (
								<Table
									heads={columns}
									rows={[
										row("Incumbent", c.incumbent),
										row("Candidate", c.challenger),
									]}
								/>
							)}
							<Technical data={c} />
						</article>
					))
				)}
				{(!client || candidates.data) &&
					!s.candidates?.length &&
					!candidates.data?.records.length && (
						<p>No candidate training record in this view.</p>
					)}
				{s.stages?.map((x) => (
					<details key={x.revision}>
						<summary>
							{label(x.stage)} · revision {x.revision} ·{" "}
							{!x.supported
								? "Insufficient support"
								: x.passed === true
									? "Passed"
									: x.passed === false
										? "Failed"
										: "Not checked"}
						</summary>
						<Gates gates={x.gates} />
					</details>
				))}
			</Panel>
		</>
	);
}
export function ReplayView({ s, client }: Props) {
	const events = s.timeline ?? [];
	const [index, set] = useState(0),
		[play, toggle] = useState(false),
		[speed, rate] = useState(1);
	const now = events[index],
		id = s.incident_id ?? now?.incident_id;
	const next = events[index + 1];
	const result = useData(
		client && id && now && next?.at !== now.at ? client : null,
		`recovery/replay/${id}?at=${encodeURIComponent(now?.at ?? "")}`,
	);
	useEffect(() => {
		if (!next) {
			toggle(false);
			return;
		}
		if (!play) return;
		const timer = setTimeout(() => set(index + 1), 1800 / speed);
		return () => clearTimeout(timer);
	}, [play, next, index, speed]);
	if (!now) return <p>No historical events retained.</p>;
	function jump(i: number) {
		toggle(false);
		set(i);
	}
	const measured =
		s.stages?.filter((x) => x.revision < (now.revision ?? 0)) ?? [];
	return (
		<>
			<Panel title="Historical simulation replay">
				<progress
					aria-label="Replay position"
					max={events.length}
					value={index + 1}
				/>
				<p>
					Read only · {utc(now.at)} · Event {index + 1} of {events.length}
				</p>
				<input
					aria-label="Replay event"
					type="range"
					min={0}
					max={events.length - 1}
					value={index}
					onChange={(e) => jump(+e.target.value)}
				/>
				<div className="row">
					<button type="button" onClick={() => jump(0)}>
						Restart
					</button>
					<button
						type="button"
						disabled={!index}
						onClick={() => jump(index - 1)}
					>
						Previous
					</button>
					<button type="button" disabled={!next} onClick={() => toggle(!play)}>
						{play && next ? "Pause" : "Play"}
					</button>
					<button
						type="button"
						disabled={!next}
						onClick={() => jump(index + 1)}
					>
						Next
					</button>
					<select
						aria-label="Playback speed"
						value={speed}
						onChange={(e) => rate(+e.target.value)}
					>
						{[0.5, 1, 2].map((x) => (
							<option key={x} value={x}>
								{x}×
							</option>
						))}
					</select>
					{["Failure", "Rollback", "Verification"].map((v, i) => {
						const at = events.findIndex((x) =>
							[/fail|unsafe/i, /^rolled_back$/i, /verified/i][i].test(
								i ? x.state : x.reason,
							),
						);
						return (
							<button
								type="button"
								key={v}
								disabled={at < 0}
								onClick={() => jump(at)}
							>
								{v}
							</button>
						);
					})}
				</div>
			</Panel>
			<div className="pair">
				<Panel title="Routing at cutoff">
					<Timeline steps={events.slice(0, index + 1)} />
				</Panel>
				<Panel title="Observed evidence">
					<Badge value={now.state} />
					<h3>{label(now.reason)}</h3>
					{!next && <RecoveryCost s={s} />}
					<Facts
						data={{
							active: now.active,
							allocation_pct: now.allocation,
							reason: now.reason,
						}}
					/>
					{measured.length > 0 && (
						<Table
							heads={["Stage", "Mature", "Simulated INR", "Decision"]}
							rows={measured.map((x) => [
								label(x.stage),
								x.effective.mature,
								inr(x.effective.metrics.cost_minor),
								!x.supported
									? "Insufficient support"
									: x.passed === true
										? "Passed"
										: x.passed === false
											? "Failed"
											: "Not checked",
							])}
						/>
					)}
					{!next && (
						<Facts
							data={{
								challenger: s.model_id,
								previous: s.previous,
								rollback_execution: ms(s.rollback_ms),
								exposed: s.exposed_after_failure,
								detection_delay: duration(s.detection_s),
								verification_delay: duration(s.verification_delay_s),
							}}
						/>
					)}
					{client &&
						id &&
						next?.at !== now.at &&
						(result.data ? (
							<Facts data={result.data} />
						) : (
							<Loading error={result.error} />
						))}
				</Panel>
			</div>
		</>
	);
}
