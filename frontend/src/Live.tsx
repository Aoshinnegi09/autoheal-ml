import { useState } from "react";
import { ApiError, type Client, useData } from "./api";
import {
	fmt,
	label,
	type Metrics,
	ms,
	type Prediction,
	pct,
	type Scenario,
	type Status,
	short,
	utc,
} from "./domain";
import { columns, Distribution, row } from "./Evidence";
import { Badge, Bars, Facts, Identifier, Loading, Panel, Table } from "./ui";

type Props = { client: Client | null; status?: Status };
export function Monitoring({
	client,
	s,
	quality,
}: {
	client: Client | null;
	s?: Scenario;
	quality: boolean;
}) {
	const { data, error } = useData(client, "monitoring/summary");
	const counts = useData(quality ? client : null, "data-quality");
	const features = Object.entries(data?.features ?? {}).sort(
		(a, b) => (b[1].psi ?? 0) - (a[1].psi ?? 0),
	);
	const [key, set] = useState("");
	const d = key
		? data?.features[key]
		: (data?.predictions ?? s?.stages?.findLast((x) => x.scores)?.scores);
	if (quality) {
		const windows = data
			? [{ ...data.current, quality: data.quality }]
			: s?.windows;
		return (
			<>
				{client && (
					<Panel title="Feedback maturity">
						{counts.data ? (
							<Facts data={counts.data} />
						) : (
							<Loading error={counts.error} />
						)}
					</Panel>
				)}
				<Panel title="Quality decisions">
					{windows?.length ? (
						<>
							<Table
								heads={[
									"Window",
									"Observed",
									"Mature",
									"Coverage",
									"Decision",
									"Reported issues",
								]}
								rows={windows.map((w, i) => [
									i + 1,
									w.n,
									w.mature,
									pct(w.n ? w.mature / w.n : null),
									<Badge key={w.quality.status} value={w.quality.status} />,
									Object.entries(w.quality.issues)
										.map(([k, v]) => label(k) + " · " + v)
										.join(", ") || "None listed",
								])}
							/>
							<p>
								Missing outcomes can delay evaluation. Transaction
								reconciliation and duplicate counts are unavailable in these
								summaries.
							</p>
							{data && (
								<Facts
									data={{
										eligible_for_review: data.eligible_for_review,
										blocks: data.blockers,
										recommendation: data.next_step,
										late: data.current.late,
										missing: data.current.missing,
									}}
								/>
							)}
						</>
					) : client ? (
						<Loading error={error} />
					) : (
						<p>
							No validation windows in this release record. Choose a recorded
							A–F case for window checks.
						</p>
					)}
				</Panel>
			</>
		);
	}
	return (
		<>
			<Panel title="Distribution shift">
				<p>
					PSI measures changes in bin shares. KS measures the largest gap
					between cumulative distributions. Input drift concerns features, while
					prediction drift concerns model scores. A small adjusted p-value is
					evidence of a change. Check practical effect size and mature outcomes
					for degradation. Concept drift concerns the relationship between
					features and outcomes.
				</p>
				{data ? (
					<>
						<Badge value={data.severity} />
						<Facts
							data={{
								features: features.length,
								practical_changes: features.filter(([, v]) => v.practical)
									.length,
								insufficient: features.filter(([, v]) => v.psi == null).length,
								policy: data.current.policy,
								signals: data.signals,
								next_step: data.next_step,
							}}
						/>
						<Facts data={data.current.policy} />
						<Bars
							keys={["PSI", "KS"]}
							rows={features.slice(0, 8).map(([name, x]) => ({
								name,
								PSI: x.psi ?? null,
								KS: x.ks ?? null,
							}))}
						/>
					</>
				) : client ? (
					<Loading error={error} />
				) : (
					<p>Recorded summaries only. Connect for full feature statistics.</p>
				)}
				{s?.windows && (
					<Table
						heads={["Window", "Score PSI", "KS", "Ranked features"]}
						rows={s.windows.map((w, i) => [
							i + 1,
							fmt(w.score_psi),
							fmt(w.score_ks),
							w.ranked.join(", "),
						])}
					/>
				)}
				<Table
					heads={[
						"Feature",
						"PSI",
						"KS",
						"Adjusted p",
						"Missing Δ",
						"Unseen",
						"Severity",
					]}
					rows={features.map(([name, x]) => [
						<button type="button" key={name} onClick={() => set(name)}>
							{name}
						</button>,
						fmt(x.psi),
						fmt(x.ks),
						fmt(x.adjusted_p, 6),
						pct(x.missing_delta),
						pct(x.unseen_rate),
						label(x.severity),
					])}
				/>
			</Panel>
			<Panel title={key || "Prediction scores · latest available comparison"}>
				<button type="button" onClick={() => set("")}>
					Prediction scores
				</button>
				{d && (
					<Table
						heads={["Sample", "Events", "Missing", "Mean"]}
						rows={d.n.map((n, i) => [
							!data && s?.stages
								? i
									? "Challenger"
									: "Control"
								: i
									? "Current"
									: "Reference",
							n,
							d.missing?.[i],
							fmt(d.mean?.[i]),
						])}
					/>
				)}
				<Distribution arms={!data && !!s?.stages} d={d} />
				{d && <Facts data={d} />}
			</Panel>
		</>
	);
}
export function System({ client, status }: Props) {
	const live = useData(client, "health/live"),
		ready = useData(client, "health/ready"),
		monitor = useData(client, "monitoring/summary"),
		summary = useData(client, "metrics/summary");
	const checks = [
		[
			"Liveness",
			live,
			live.data ? "healthy" : null,
			"Checks whether the API process responds.",
		],
		[
			"Readiness",
			ready,
			ready.data ? "ready" : null,
			"Checks whether the serving bundle can load.",
		],
		[
			"Monitoring",
			monitor,
			monitor.data?.severity,
			"Latest evaluation severity.",
		],
		[
			"Mature metrics",
			summary,
			summary.data?.mature && summary.data.metrics
				? "available"
				: "insufficient evidence",
			"Scores require mature feedback.",
		],
	] as const;
	return (
		<>
			<div className="tiles checks">
				{checks.map(([title, x, result, hint]) => (
					<section key={title}>
						<h2>{title}</h2>
						<Badge
							value={
								!client
									? "not checked"
									: x.data
										? (result ?? "unknown")
										: x.code === 404
											? "insufficient evidence"
											: x.code === 403
												? "authentication required"
												: x.error
													? "unavailable"
													: "loading"
							}
						/>
						<p>{client && x.error ? x.error : hint}</p>
						{x.checked && <small>{utc(x.checked)}</small>}
					</section>
				))}
			</div>
			{status && (
				<Panel title="Demo session">
					<Facts data={status} />
					{summary.data && <Facts data={summary.data} />}
					<p>
						{status.storage === "PostgresDemo"
							? "PostgreSQL demo · Identity, schema and journal checked at session refresh. Check readiness separately for current serving status."
							: "In-memory demo · Data is lost on restart. No database check."}{" "}
						Production unavailable.
					</p>
				</Panel>
			)}
		</>
	);
}
function Compare({
	client,
	left,
	right,
}: {
	client: Client | null;
	left: string;
	right: string;
}) {
	const { data, error } = useData(
		client,
		`experiments/compare?left=${left}&right=${right}`,
	);
	return (
		<Panel title="Validation differences">
			{data ? <Facts data={data} /> : <Loading error={error} />}
		</Panel>
	);
}
export function Inventory({
	client,
	page,
}: {
	client: Client | null;
	page: string;
}) {
	const [cursor, move] = useState(0),
		[q, set] = useState(""),
		[selected, choose] = useState<string[]>([]),
		[metric, sort] = useState<keyof Metrics>("average_precision");
	const path =
		page === "models"
			? "models"
			: page === "audit"
				? "audit-events"
				: page === "experiments"
					? "experiments"
					: "predictions";
	const { data, error } = useData(
		client,
		`${path}?limit=10&cursor=${cursor}` as const,
	);
	if (!data) return <Loading error={error} />;
	const items = data.records.filter((x) =>
		JSON.stringify(x).toLowerCase().includes(q.toLowerCase()),
	);
	const runs = items
		.flatMap((x) =>
			"validation" in x
				? [x]
				: "metadata" in x
					? [{ ...x.run, run_id: x.metadata.run_id }]
					: [],
		)
		.sort(
			(a, b) =>
				(Number(b.validation[metric] ?? (metric === "brier" ? Infinity : -1)) -
					Number(
						a.validation[metric] ?? (metric === "brier" ? Infinity : -1),
					)) *
				(metric === "brier" ? -1 : 1),
		);
	const pair = runs.filter((x) => selected.includes(x.run_id));
	return (
		<>
			<Panel title={label(page) + " · history"}>
				<div className="row">
					<input
						placeholder="Filter this page"
						aria-label="Search records"
						value={q}
						onChange={(e) => set(e.target.value)}
					/>
					<button
						type="button"
						disabled={!cursor}
						onClick={() => move(cursor - 10)}
					>
						Previous
					</button>
					<button
						type="button"
						disabled={data.next_cursor == null}
						onClick={() => move(data.next_cursor ?? 0)}
					>
						Next
					</button>
				</div>
				{!items.length && <p>No matching records.</p>}
				{page === "audit" && items.length > 0 && (
					<>
						<Table
							heads={[
								"Recorded UTC",
								"Event",
								"Model",
								"Decision",
								"Reason",
								"Correlation",
							]}
							rows={items.flatMap((x) =>
								"correlation" in x
									? [
											[
												utc(x.timestamp),
												x.event,
												<Identifier
													key={x.change?.model_id}
													id={x.change?.model_id}
												/>,
												label(x.change?.state),
												x.change?.reason,
												<Identifier key={x.correlation} id={x.correlation} />,
											],
										]
									: [],
							)}
						/>
						<p>Actor identity is not provided by this audit feed.</p>
					</>
				)}
				{runs.length > 0 && (
					<>
						<p>
							Lower Brier scores and higher ranking metrics are preferred.
							Inspect dataset and evaluation windows before comparing.
						</p>
						<select
							aria-label="Rank by"
							onChange={(e) => sort(e.target.value as keyof Metrics)}
						>
							{[
								"average_precision",
								"recall",
								"precision",
								"roc_auc",
								"brier",
							].map((k) => (
								<option key={k} value={k}>
									{label(k)}
								</option>
							))}
						</select>
						<Table
							heads={columns}
							rows={runs.map((x) =>
								row(short(x.run_id), {
									...x.validation,
									cost_minor: x.cost_minor ?? undefined,
								}),
							)}
						/>
						{runs.map((r) => (
							<label key={r.run_id}>
								<input
									type="checkbox"
									checked={selected.includes(r.run_id)}
									onChange={(e) =>
										choose(
											e.target.checked
												? [...selected.slice(-1), r.run_id]
												: selected.filter((id) => id !== r.run_id),
										)
									}
								/>{" "}
								Compare {short(r.run_id)}
							</label>
						))}
					</>
				)}
				{items.map((x) => (
					<details
						key={
							"prediction_id" in x
								? x.prediction_id
								: "model_id" in x
									? x.model_id
									: "run_id" in x
										? x.run_id
										: x.timestamp + x.correlation + x.event
						}
					>
						<summary>
							{"prediction_id" in x
								? short(x.prediction_id) +
									" · " +
									label(x.risk) +
									" · " +
									fmt(x.score)
								: "model_id" in x
									? short(x.metadata.parent) +
										" → " +
										short(x.model_id) +
										" · " +
										"v" +
										x.metadata.version +
										" · " +
										label(x.lifecycle.state) +
										(x.demo_selected ? " · Demo incumbent" : "")
									: "run_id" in x
										? x.experiment + " · " + short(x.run_id)
										: utc(x.timestamp) + " · " + x.event}
						</summary>
						{"metadata" in x && (
							<>
								<Badge value={x.lifecycle.state} />
								<Facts
									data={{
										version: x.metadata.version,
										threshold: x.metadata.threshold,
										parent: x.metadata.parent,
										reason: x.lifecycle.reason,
										selected: x.demo_selected,
										artifact_digest: x.run.artifact,
										training_time: x.run.trained,
									}}
								/>
								<p>
									Artifact digest only. Integrity and production approval are
									not independently checked here.
								</p>
							</>
						)}
						{"validation" in x && <Facts data={x.parameters} />}
						<Facts data={x} />
					</details>
				))}
			</Panel>
			{pair.length === 2 &&
				(pair[0].split !== pair[1].split ||
				pair[0].dataset !== pair[1].dataset ||
				pair[0].features !== pair[1].features ? (
					<p role="alert">Incompatible dataset or features.</p>
				) : (
					<Compare
						client={client}
						left={pair[0].run_id}
						right={pair[1].run_id}
					/>
				))}
		</>
	);
}
export function minor(value: string) {
	if (!/^\d{1,14}(\.\d{1,2})?$/.test(value))
		throw Error("Enter INR with up to two decimal places.");
	const [whole, fraction = ""] = value.split(".");
	const n = Number(BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0")));
	if (!Number.isSafeInteger(n) || n < 1)
		throw Error("Amount outside safe paise range.");
	return n;
}
function example() {
	const time = new Date().toISOString();
	return {
		event_id: crypto.randomUUID(),
		account_id: "a1",
		merchant_id: "m1",
		amount: "125.50",
		channel: "web",
		category: "food",
		event_at: time,
		arrival_at: time,
	};
}
function Revisions({ client }: { client: Client }) {
	const [cursor, move] = useState(0);
	const { data, error } = useData(
		client,
		`feedback?limit=10&cursor=${cursor}` as const,
	);
	return (
		<Panel title="Feedback history">
			<p>
				Each row is one submitted revision. Availability alone does not
				establish maturity.
			</p>
			{!data ? (
				<Loading error={error} />
			) : data.records.length ? (
				<Table
					heads={[
						"Prediction",
						"Revision",
						"Source",
						"Outcome",
						"Available UTC",
					]}
					rows={data.records.map((r) => [
						short(r.prediction_id),
						r.revision,
						r.source,
						r.fraud ? "Fraud" : "Legitimate",
						utc(r.available_at),
					])}
				/>
			) : (
				<p>No feedback recorded.</p>
			)}
			<button
				type="button"
				disabled={!cursor}
				onClick={() => move(Math.max(0, cursor - 10))}
			>
				Previous revisions
			</button>
			<button
				type="button"
				disabled={!data?.next_cursor}
				onClick={() => move(data?.next_cursor ?? 0)}
			>
				Next revisions
			</button>
		</Panel>
	);
}
export function Predictions({ client, status }: Props) {
	const [draft, set] = useState(example),
		[batch, queue] = useState<(typeof draft)[]>([]),
		[results, show] = useState<Prediction[]>([]),
		[generation, refreshHistory] = useState(0),
		[revision, refreshRevisions] = useState(0),
		[expanded, toggle] = useState(false),
		[busy, wait] = useState(false),
		[message, tell] = useState(""),
		[ids, map] = useState<string[]>([]);
	const options: Record<string, string[]> = {
		category: ["food", "travel", "retail", "utilities"],
		channel: ["web", "mobile", "pos"],
	};
	const patterns: Record<string, string> = {
		account_id: "a[0-9]{1,10}",
		merchant_id: "m[0-9]{1,10}",
		event_id: "[a-zA-Z0-9_\\-]{1,64}",
	};
	async function submit(add: boolean) {
		if (!client || busy) return;
		tell("");
		wait(true);
		try {
			const all = [...batch, draft];
			if (new Set(all.map((x) => x.event_id)).size !== all.length)
				throw Error(
					"Use a different event ID for each transaction in this batch.",
				);
			const transactions = all.map(({ amount, ...tx }) => {
				if (
					!(Date.parse(tx.event_at) <= Date.parse(tx.arrival_at)) ||
					![tx.event_at, tx.arrival_at].every((t) =>
						/T.*(Z|[+-]\d\d:\d\d)$/.test(t),
					)
				)
					throw Error(
						"Use ISO time with timezone. Arrival must follow the event.",
					);
				return { ...tx, amount_minor: minor(amount), currency: "INR" };
			});
			if (add) {
				queue(all);
				set(example());
				return;
			}
			const r = batch.length
				? await client.post("predictions/batch", { transactions })
				: [await client.post("predictions", transactions[0])];
			if (r.length !== all.length)
				throw Error(
					"Incomplete prediction response. Check history before retrying.",
				);
			show(r);
			refreshHistory((x) => x + 1);
			map(all.map((x) => x.event_id));
			queue([]);
			set(example());
		} catch (e) {
			tell(e instanceof Error ? e.message : "Invalid transaction");
		} finally {
			wait(false);
		}
	}
	return (
		<>
			{client && status?.scopes?.includes("predict") ? (
				<Panel title="Synthetic transaction · INR">
					<p>
						All fields required. Use a unique event ID, account a + digits and
						merchant m + digits. Enter rupees with up to two decimals. Use ISO
						timestamps with a timezone, with arrival at or after the event.
					</p>
					<form
						onSubmit={(e) => {
							e.preventDefault();
							submit((e.nativeEvent as SubmitEvent).submitter?.id === "add");
						}}
					>
						<div className="pair">
							{Object.entries(draft).map(([key, v]) => (
								<label htmlFor={key} key={key}>
									{label(key)} *
									{options[key] ? (
										<select
											id={key}
											value={v}
											onChange={(e) => set({ ...draft, [key]: e.target.value })}
										>
											{options[key].map((x) => (
												<option key={x}>{x}</option>
											))}
										</select>
									) : (
										<input
											id={key}
											required
											pattern={patterns[key]}
											value={v}
											onChange={(e) => set({ ...draft, [key]: e.target.value })}
										/>
									)}
								</label>
							))}
						</div>
						<div className="row">
							<button type="submit" className="primary" disabled={busy}>
								Predict {batch.length + 1}
							</button>
							<button
								type="submit"
								id="add"
								disabled={busy || batch.length >= 31}
							>
								Queue & add
							</button>
							<button
								type="button"
								disabled={busy}
								onClick={() => {
									set(example());
									queue([]);
									tell("");
								}}
							>
								Reset example
							</button>
						</div>
					</form>
					{message && <p role="status">{message}</p>}
					<p>
						Uncalibrated scores · feature attribution unavailable. History
						refreshes after successful predictions.
					</p>
					{results.map((x, i) => (
						<section key={x.prediction_id}>
							<Identifier id={x.prediction_id} />
							<Badge value={x.risk} />
							<p>
								v{x.version} · score {fmt(x.score)} / threshold{" "}
								{fmt(x.threshold)} · {ms(x.latency_ms)} · {utc(x.predicted_at)}
							</p>
							{status.scopes?.includes("feedback") && (
								<form
									className="row"
									onSubmit={async (e) => {
										e.preventDefault();
										const f = new FormData(e.currentTarget);
										const t = new Date().toISOString();
										wait(true);
										try {
											const r = await client.post("feedback", {
												prediction_id: x.prediction_id,
												outcome: {
													event_id: ids[i],
													source: "review",
													revision: Number(f.get("revision")),
													fraud: f.get("fraud") === "yes",
													observed_at: t,
													available_at: t,
												},
											});
											refreshRevisions((x) => x + 1);
											tell("Feedback recorded · revision " + r.revision);
										} catch (error) {
											tell(
												error instanceof ApiError
													? error.message
													: "Feedback failed",
											);
										} finally {
											wait(false);
										}
									}}
								>
									<select aria-label="Outcome" name="fraud">
										<option value="no">Legitimate</option>
										<option value="yes">Fraud</option>
									</select>
									<input
										aria-label="Revision"
										name="revision"
										type="number"
										min="1"
										max="2147483647"
										required
										defaultValue="1"
									/>
									<button type="submit" disabled={busy}>
										Record outcome revision
									</button>
								</form>
							)}
						</section>
					))}
				</Panel>
			) : (
				<p>
					Prediction unavailable. Connect to the local demo launched without a
					scenario for write access.
				</p>
			)}
			{client && (
				<>
					<button
						type="button"
						aria-expanded={expanded}
						onClick={() => toggle(!expanded)}
					>
						{expanded ? "Hide feedback history" : "Show feedback history"}
					</button>
					{expanded && <Revisions key={revision} client={client} />}
				</>
			)}
			<Inventory key={generation} client={client} page="predictions" />
		</>
	);
}
