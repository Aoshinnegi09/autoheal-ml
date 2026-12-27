import monitoring from "../../docs/monitoring-results.json";
import releases from "../../docs/release-results-v1.json";

export type Metrics = {
	precision?: number | null;
	recall?: number | null;
	f1?: number | null;
	average_precision?: number | null;
	roc_auc?: number | null;
	fpr?: number | null;
	fnr?: number | null;
	brier?: number | null;
	confusion?: number[][];
	cost_minor?: number;
	cost_per_event?: number;
	prevalence?: number;
};
export type Arm = {
	n: number;
	mature: number;
	positive: number;
	negative: number;
	coverage: number;
	supported: boolean;
	metrics: Metrics;
	recall_wilson: number[] | null;
};
export type Drift = {
	n: number[];
	missing: number[];
	psi?: number | null;
	ks?: number | null;
	p?: number | null;
	adjusted_p?: number | null;
	missing_delta?: number;
	unseen_rate?: number;
	js_bits?: number;
	counts?: number[][];
	categories?: string[];
	edges?: number[];
	severity?: string;
	units?: string;
	practical?: boolean;
	mean?: (number | null)[];
};
export type Stage = {
	segments?: Record<string, number[]>;
	stage: string;
	revision: number;
	n: number;
	configured_pct: number;
	observed_pct: number | null;
	errors: number;
	effective: Arm;
	incumbent: Arm;
	challenger: Arm;
	gates: Partial<Record<string, boolean>>;
	supported: boolean;
	passed: boolean;
	disagreement: number | null;
	absolute_difference: number | null;
	overhead_ms: number | null;
	serving_ms: number | null;
	scores: Drift | null;
	delay_s: number;
};
export type Step = {
	at: string;
	state: string;
	reason: string;
	active?: string | null;
	allocation?: number;
	revision?: number;
	sequence?: number;
	incident_id?: string;
	model_id?: string;
	candidate_id?: string;
	training_ms?: number;
	post?: WindowReport;
	evidence?: Stage;
};
export type Quality = { status: string; issues: Record<string, number> };
export type WindowReport = {
	model_id: string;
	at: string;
	start: string;
	end: string;
	n: number;
	mature: number;
	positive: number;
	negative: number;
	coverage: number;
	missing: number;
	immature: number;
	revisions: number;
	late: number;
	performance: Metrics;
	policy: {
		investigate: number;
		substantial: number;
		alpha: number;
		effect: number;
		coverage: number;
	};
};
export type Candidate = {
	candidate_id: string;
	incident_id: string;
	parent: string;
	verdict: string;
	gates: Partial<Record<string, boolean>>;
	reasons: string[];
	evaluation_ms: number;
	incumbent?: Metrics;
	challenger?: Metrics;
	cost_benefit_interval?: number[];
	window: WindowReport;
};
export type Investigation = {
	incident_id: string | null;
	features: Record<string, Drift>;
	predictions: Drift;
	quality: Quality;
	current: WindowReport;
	reference: WindowReport;
	severity: string;
	ranked: string[];
	action: string;
	cause: string;
	signals: string[];
	blockers: string[];
	next_step: string;
	eligible_for_review: boolean;
	limitation: string;
};
type Strategy = {
	attempts: number;
	total_minor: number;
	final: Metrics;
	training_ms?: number;
};
export type Comparison = {
	n: number;
	static: Strategy;
	scheduled: Strategy;
	intelligent: Strategy;
	limitation: string;
};
export type Scenario = {
	scenario: string;
	simulation_id: string;
	active_model: string | null;
	state: string | null;
	elapsed_s: number;
	seed: number;
	timeline?: Step[];
	stages?: Stage[];
	comparison?: Comparison;
	model_id?: string;
	previous?: string;
	incident_id?: string;
	release_id?: string;
	rollback_count?: number;
	rollback_ms?: number | null;
	verification_delay_s?: number | null;
	recovery_s?: number | null;
	detection_s?: number | null;
	exposed_after_failure?: number | null;
	cause?: string;
	action?: string;
	reference?: Metrics;
	before?: Metrics;
	after?: Metrics | null;
	training_ms?: number | null;
	healthy_reference?: Metrics;
	windows?: {
		score_psi: number;
		score_ks: number;
		quality: Quality;
		n: number;
		mature: number;
		ranked: string[];
	}[];
	candidates?: Candidate[];
};
export type Status = {
	demo: boolean;
	storage: string;
	schema_revision?: string;
	persistence_checked_at?: string;
	events: number;
	champion: string | null;
	scopes?: string[];
	expires?: string;
};
export type Run = {
	split: string;
	experiment: string;
	run_id: string;
	dataset: string;
	features: string;
	seed: number;
	trained: string;
	duration_ms: number;
	parameters: Record<string, string | number | boolean>;
	validation: Metrics;
	training: Metrics;
	artifact: string;
	cost_minor: number | null;
	calibration: string;
};
export type Model = {
	model_id: string;
	demo_selected: boolean;
	metadata: {
		version: number;
		parent: string | null;
		rollback_to: string | null;
		threshold: number;
		run_id: string;
	};
	run: Run;
	lifecycle: { state: string; reason: string | null };
};
export type Prediction = {
	prediction_id: string;
	model_id: string;
	version: number;
	score: number;
	threshold: number;
	risk: "flag" | "allow";
	predicted_at: string;
	latency_ms: number;
};
export type Audit = {
	timestamp: string;
	event: string;
	correlation: string;
	change: { model_id: string; state: string; reason: string | null } | null;
};
export type Page<T> = { records: T[]; next_cursor: number | null };
export type Replay = {
	events: { kind: string; event_id: string; at: string; evidence: Step }[];
	cohorts: {
		revision: number;
		predictions: number;
		mature: number;
		pending: number;
		positives: number;
	}[];
	routing: Step | null;
};
export const archive: Scenario[] = [
	...monitoring.map((x) => ({
		...x.result,
		timeline: x.timeline,
		windows: x.windows,
		candidates: x.candidate,
	})),
	...releases.results,
];
export const sensitivity = releases.seed_sensitivity;
export const descriptions: Record<string, [string, string]> = {
	A: [
		"Normal operation",
		"Check whether a stable stream produces unnecessary alerts.",
	],
	B: [
		"Input drift",
		"Change the transaction channel while preserving the label relationship.",
	],
	C: [
		"Performance degradation",
		"Invert the relationship between amount and fraud to test retraining.",
	],
	D: [
		"Corrupted input",
		"Inject negative amounts to check quarantine and training blocks.",
	],
	E: [
		"Delayed labels",
		"Withhold outcomes to test how the policy handles uncertainty.",
	],
	F: [
		"Candidate rejection",
		"Restore the original relationship during independent evaluation.",
	],
	G: [
		"Staged release",
		"Verify a challenger through paired shadow scoring and limited traffic.",
	],
	H: [
		"Unhealthy canary",
		"Change the population while only some accounts use the challenger.",
	],
	I: [
		"Automatic rollback",
		"A release fails after activation. Check whether restoring its predecessor actually improves outcomes.",
	],
	J: [
		"Corrupted artifact",
		"Damage a disposable challenger copy before shadow inference.",
	],
	K: [
		"Insufficient evidence",
		"Restrict canary volume to test minimum support.",
	],
	L: ["Unsafe fallback", "Invalidate the previous artifact before rollback."],
	M: [
		"Interrupted rollback",
		"Interrupt the transaction before commit and after acknowledgement loss.",
	],
};
export const fmt = (v?: number | null, d = 3) =>
	v == null || !Number.isFinite(v)
		? "—"
		: v !== 0 && Math.abs(v) < 0.0001
			? v.toExponential(2)
			: v.toLocaleString("en-US", { maximumFractionDigits: d });
export const pct = (v?: number | null) =>
	v == null || !Number.isFinite(v) ? "—" : fmt(v * 100, 2) + "%";
export const ms = (v?: number | null) => (v == null ? "—" : fmt(v, 2) + " ms");
export const inr = (v?: number | null) =>
	v == null
		? "—"
		: new Intl.NumberFormat("en-IN", {
				style: "currency",
				currency: "INR",
				minimumFractionDigits: 0,
				maximumFractionDigits: 2,
			}).format(v / 100);
export const short = (id?: string | null) =>
	!id ? "—" : id.length > 18 ? id.slice(0, 8) + "…" + id.slice(-8) : id;
export const label = (v?: string | null) =>
	v
		? v
				.replaceAll("_", " ")
				.toLowerCase()
				.replace(/^./, (s) => s.toUpperCase())
		: "Unavailable";
export const day = (v?: string) =>
	v
		? new Date(v).toLocaleDateString("en-US", {
				month: "short",
				day: "numeric",
				timeZone: "UTC",
			})
		: "—";
export const utc = (v?: string) =>
	v ? new Date(v).toISOString().slice(0, 19).replace("T", " ") + " UTC" : "—";
export function duration(v?: number | null) {
	if (v == null || !Number.isFinite(v)) return "—";
	const seconds = Math.round(v * 100) / 100;
	if (seconds === 0 && v !== 0) return fmt(v, 4) + " s";
	return (
		[
			[Math.floor(seconds / 86400), "d"],
			[Math.floor((seconds % 86400) / 3600), "h"],
			[Math.floor((seconds % 3600) / 60), "min"],
			[Number((seconds % 60).toFixed(2)), "s"],
		]
			.filter(([n]) => n)
			.map(([n, u]) => n + " " + u)
			.join(" ") || "0 s"
	);
}
export const points = (n?: number | null) =>
	n == null ? "—" : fmt(n, 2) + "%";
export type Cohort = {
	name: string;
	metrics: Metrics;
	arm?: Arm;
	time?: string;
	model?: string;
};
export function cohorts(s: Scenario): Cohort[] {
	if (s.stages)
		return s.stages.map((x) => ({
			name:
				x.stage === "CANARY"
					? x.configured_pct + "% canary"
					: x.stage === "ROLLED_BACK"
						? "Restored"
						: label(x.stage),
			metrics: x.effective.metrics,
			arm: x.effective,
			time: s.timeline?.find((e) => e.revision === x.revision + 1)?.at,
			model:
				x.stage === "CANARY"
					? "Mixed"
					: (s.timeline?.find((e) => e.revision === x.revision)?.active ??
						undefined),
		}));
	const out: Cohort[] = [];
	if (s.reference) out.push({ name: "Reference", metrics: s.reference });
	if (s.before) out.push({ name: "Current", metrics: s.before });
	if (s.after) out.push({ name: "Recovered", metrics: s.after });
	return out;
}
