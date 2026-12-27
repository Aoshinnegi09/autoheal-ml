import {
	Activity,
	ArrowUpRight,
	CircleAlert,
	CircleCheck,
	CircleDashed,
	Clock,
	Copy,
	Info,
} from "lucide-react";
import type { ReactNode } from "react";
import { lazy, Suspense, useState } from "react";
import { Link } from "react-router-dom";
import { duration, inr, ms, pct, points, short } from "./domain";

const Plot = lazy(() => import("./Plot"));

import { fmt, label, type Step, utc } from "./domain";
export function Panel({
	title,
	to,
	children,
}: {
	title: string;
	to?: string;
	children: ReactNode;
}) {
	return (
		<section>
			<h2>
				{title}
				{to && (
					<Link aria-label={"Explore " + title} to={"/" + to}>
						<ArrowUpRight size={18} />
					</Link>
				)}
			</h2>
			{children}
		</section>
	);
}
export function tone(value?: string | null) {
	const v = value?.toLowerCase().replaceAll(" ", "_") ?? "";
	if (
		[
			"verified",
			"recovery_verified",
			"rollback_verified",
			"restored",
			"healthy",
			"recovered",
			"passed",
			"allow",
			"ready",
			"live",
		].includes(v)
	)
		return "good";
	if (
		[
			"unhealthy",
			"unsafe",
			"critical",
			"flag",
			"rejected",
			"candidate_rejected",
			"manual_intervention",
			"unresolved",
			"failed",
			"canary_failed",
			"blocked",
			"retraining_blocked",
			"failure",
		].includes(v)
	)
		return "bad";
	if (
		/pending|insufficient|waiting|hold|degraded|warning|rolled_back|authentication_required/.test(
			v,
		)
	)
		return "warn";
	if (
		[
			"active",
			"investigating",
			"recorded_evidence",
			"isolated_demo",
			"monitoring",
			"canary",
			"shadow",
			"retraining",
			"evaluating",
			"observe",
			"detected",
			"loading",
		].includes(v)
	)
		return "info";
	return "neutral";
}
export function Badge({ value }: { value?: string | null }) {
	const kind = tone(value);
	const Icon = {
		good: CircleCheck,
		bad: CircleAlert,
		neutral: CircleDashed,
		warn: Clock,
		info: Info,
	}[kind];
	return (
		<span className={"badge " + kind}>
			<Icon aria-hidden size={14} />
			{label(value)}
		</span>
	);
}
export function Identifier({ id }: { id?: string | null }) {
	const [message, set] = useState("");
	if (!id) return <span title="Not available">—</span>;
	return (
		<span className="identifier">
			<code title={id}>{short(id)}</code>
			<button
				type="button"
				title="Copy full identifier"
				aria-label={"Copy identifier " + short(id)}
				onClick={async () => {
					try {
						await navigator.clipboard.writeText(id);
						set("Copied");
					} catch {
						set("Copy unavailable. Select the full value below.");
					}
				}}
			>
				<Copy size={13} />
			</button>
			<span role="status">{message}</span>
			{message.startsWith("Copy unavailable") && <code>{id}</code>}
		</span>
	);
}
export function Gates({ gates }: { gates: Partial<Record<string, boolean>> }) {
	const entries = Object.entries(gates);
	return entries.length ? (
		<div className="gates">
			{entries.map(([k, v]) => (
				<div key={k}>
					<Badge
						value={v === true ? "passed" : v === false ? "failed" : "hold"}
					/>
					{label(k)}
				</div>
			))}
		</div>
	) : (
		<p>No gate results recorded.</p>
	);
}
export function Matrix({ values }: { values?: number[][] }) {
	if (values?.length !== 2 || values.some((r) => r.length !== 2))
		return <p>Confusion matrix unavailable.</p>;
	return (
		<table className="matrix">
			<caption>Confusion matrix · events</caption>
			<thead>
				<tr>
					<th>Actual</th>
					<th>Allow</th>
					<th>Flag</th>
				</tr>
			</thead>
			<tbody>
				{values.map((r, i) => (
					<tr key={i ? "fraud" : "legitimate"}>
						<th scope="row">{i ? "Fraud" : "Legitimate"}</th>
						<td>
							{i ? "FN" : "TN"} · {fmt(r[0])}
						</td>
						<td>
							{i ? "TP" : "FP"} · {fmt(r[1])}
						</td>
					</tr>
				))}
			</tbody>
		</table>
	);
}
export function Tile({
	name,
	value,
	detail,
	help,
}: {
	name: string;
	value: ReactNode;
	detail: string;
	help: string;
}) {
	return (
		<section title={help}>
			<div className="hint">
				{name}
				<details>
					<summary aria-label={"Explain " + name}>
						<Info size={14} />
					</summary>
					<span>{help}</span>
				</details>
			</div>
			<strong>{value}</strong>
			<small>{detail}</small>
		</section>
	);
}
export function Table({
	heads,
	rows,
}: {
	heads: string[];
	rows: ReactNode[][];
}) {
	return rows.length ? (
		<div className={heads.length > 6 ? "scroll wide" : "scroll"}>
			<table>
				<thead>
					<tr>
						{heads.map((h) => (
							<th key={h}>{h}</th>
						))}
					</tr>
				</thead>
				<tbody>
					{rows.map((r, i) => (
						<tr key={String(r[0]) + i.toString()}>
							{r.map((x, j) => (
								<td data-label={heads[j]} key={heads[j]}>
									{x ?? "—"}
								</td>
							))}
						</tr>
					))}
				</tbody>
			</table>
		</div>
	) : (
		<p>No records available for this selection.</p>
	);
}
const privateKey =
	/authorization|password|secret|credential|token|cookie|private_key|environment_variables/i;
export function Technical({ data }: { data: unknown }) {
	const [open, set] = useState(false);
	return (
		<details className="raw" onToggle={(e) => set(e.currentTarget.open)}>
			<summary>Technical details</summary>
			{open && (
				<pre>
					{JSON.stringify(
						data,
						(k, v) => (privateKey.test(k) ? undefined : v),
						2,
					)}
				</pre>
			)}
		</details>
	);
}
function field(k: string, v: unknown): ReactNode {
	if (v == null) return "—";
	if (typeof v === "boolean") return v ? "Yes" : "No";
	if (typeof v === "number") {
		if (k.endsWith("_minor") || k === "cost_per_event") return inr(v);
		if (k.endsWith("_ms")) return ms(v);
		if (k.endsWith("_s")) return duration(v);
		if (k.endsWith("_pct")) return points(v);
		if (
			[
				"recall",
				"precision",
				"coverage",
				"mature_fraction",
				"fpr",
				"fnr",
				"average_precision",
				"missing_delta",
				"unseen_rate",
				"disagreement",
			].includes(k)
		)
			return pct(v);
		return fmt(v);
	}
	if (Array.isArray(v))
		return v.length
			? v.map((x) => (typeof x === "number" ? fmt(x) : String(x))).join(" · ")
			: "None";
	if (typeof v === "string" && /^[a-f0-9]{24,}$/i.test(v))
		return <Identifier id={v} />;
	if (
		typeof v === "string" &&
		/^\d{4}-\d\d-\d\dT/.test(v) &&
		Number.isFinite(Date.parse(v))
	)
		return utc(v);
	return typeof v === "string" && v.includes("_") ? label(v) : String(v);
}
export function Facts({ data }: { data: object }) {
	const entries = Object.entries(data).filter(
		([k, v]) =>
			!privateKey.test(k) &&
			(!v ||
				typeof v !== "object" ||
				(Array.isArray(v) && v.every((x) => typeof x !== "object"))),
	);
	return (
		<>
			{!Array.isArray(data) && (
				<dl>
					{entries.map(([k, v]) => (
						<div key={k}>
							<dt>{label(k)}</dt>
							<dd>{field(k, v)}</dd>
						</div>
					))}
				</dl>
			)}
			{(Array.isArray(data) || entries.length < Object.keys(data).length) && (
				<Technical data={data} />
			)}
		</>
	);
}
export type PlotProps = {
	rows: Record<string, string | number | null>[];
	keys: string[];
	percent?: boolean;
	unit?: string;
	title?: string;
};
export function Bars(props: PlotProps) {
	const { rows, keys, percent, title, unit } = props;
	const name = title ?? keys.join(" / ");
	const suffix = percent ? "%" : (unit ?? "");
	if (!rows.some((r) => keys.some((k) => typeof r[k] === "number")))
		return <p>No measured cohorts.</p>;
	return (
		<figure aria-label={name}>
			<figcaption>
				{name}
				{suffix && " · " + suffix}
			</figcaption>
			<Suspense fallback={<Loading />}>
				<Plot {...props} />
			</Suspense>
			<details>
				<summary>Chart data</summary>
				<Table
					heads={["Group", ...keys]}
					rows={rows.map((r) => [
						r.name,
						...keys.map((k) =>
							typeof r[k] === "number" ? fmt(r[k]) + " " + suffix : "—",
						),
					])}
				/>
			</details>
		</figure>
	);
}
export function Timeline({ steps }: { steps?: Step[] }) {
	return steps?.length ? (
		<ol>
			{steps.map((e, i) => {
				const Icon = /fail|reject|unsafe/i.test(e.reason)
					? CircleAlert
					: tone(e.state) === "good"
						? CircleCheck
						: Activity;
				return (
					<li
						aria-current={i === steps.length - 1 ? "step" : undefined}
						key={e.revision ?? e.sequence}
					>
						<Icon
							size={18}
							className={
								Icon === CircleAlert
									? "bad"
									: Icon === CircleCheck
										? "good"
										: ""
							}
						/>
						<details>
							<summary>
								{label(e.state)}{" "}
								{e.allocation != null &&
									e.state === "CANARY" &&
									e.allocation + "%"}
								<small>
									{label(e.reason)} · {utc(e.at)}
								</small>
							</summary>
							<Facts data={e} />
						</details>
					</li>
				);
			})}
		</ol>
	) : (
		<p>No recorded transitions.</p>
	);
}
export function Loading({ error }: { error?: string }) {
	return error ? (
		<p role="alert">{error}</p>
	) : (
		<p role="status" className="loading">
			Loading evidence…
		</p>
	);
}
