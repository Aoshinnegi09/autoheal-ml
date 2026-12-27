import { useEffect, useState } from "react";
import type {
	Audit,
	Candidate,
	Investigation,
	Metrics,
	Model,
	Page,
	Prediction,
	Replay,
	Run,
	Scenario,
	Status,
	Step,
} from "./domain";

type Endpoints = {
	"system/status": Status;
	"health/live": { status: string; demo: boolean };
	"health/ready": { status: string; demo: boolean };
	"monitoring/summary": Investigation;
	"metrics/summary": {
		total: number;
		pending: number;
		immature: number;
		mature: number;
		metrics: Record<string, Metrics> | null;
	};
	"data-quality": {
		accepted: number;
		pending: number;
		mature: number;
		immature: number;
		mature_fraction: number | null;
	};
	"recovery/status": {
		active_model: string | null;
		simulation: Scenario | null;
		latest: Step | null;
	};
	simulations: Page<Scenario>;
	models: Page<Model>;
	experiments: Page<Run>;
	predictions: Page<Prediction>;
	feedback: Page<{
		prediction_id: string;
		revision: number;
		source: string;
		available_at: string;
		fraud: boolean;
	}>;
	"audit-events": Page<Audit>;
	incidents: Page<Step>;
	"recovery/candidates": Page<Candidate>;
	"monitoring/history": Page<Investigation>;
	"releases/history": Page<Step>;
	"recovery/history": Page<Step>;
};
export type ListPath = {
	[K in keyof Endpoints]: Endpoints[K] extends Page<unknown> ? K : never;
}[keyof Endpoints];
type Path =
	| keyof Endpoints
	| `${ListPath}?${string}`
	| `recovery/replay/${string}`
	| `experiments/compare?${string}`;
type Result<K extends Path> = K extends keyof Endpoints
	? Endpoints[K]
	: K extends `${infer Base extends ListPath}?${string}`
		? Endpoints[Base]
		: K extends `recovery/replay/${string}`
			? Replay
			: { validation_delta: Metrics; cost_delta_minor: number | null };
export const errors: Record<number, string> = {
	500: "Local server error. Check FastAPI and the Vite proxy.",
	502: "FastAPI unavailable through the proxy (HTTP 502). Check the backend on 127.0.0.1:8000.",
	401: "Session expired or invalid. Reconnect with a fresh token.",
	403: "Your session does not permit this action.",
	404: "No evidence available for this workspace.",
	409: "Conflicting request or incompatible evidence.",
	413: "Request exceeds 64 KiB.",
	422: "Check field values and time order.",
	429: "Request limit reached. Wait a minute before refreshing.",
	503: "Service or model unavailable.",
	504: "Request timed out. Check the service before retrying.",
};
export class ApiError extends Error {
	constructor(
		public status: number,
		public correlation?: string,
		public problem?: string,
		endpoint?: string,
	) {
		const request = endpoint
			? endpoint.split("?")[0].split("/").slice(0, 2).join("/") + " · "
			: "";
		super(
			request +
				(problem ??
					errors[status] ??
					(status
						? "Request failed (HTTP " + status + ")."
						: "Backend disconnected. Check the loopback server.")) +
				(correlation && /^[a-f0-9]{32}$/i.test(correlation)
					? " · " + correlation.slice(0, 8)
					: ""),
		);
	}
}
const object = (x: unknown): x is Record<string, unknown> =>
	!!x && typeof x === "object" && !Array.isArray(x);
function valid(path: string, x: unknown, write: boolean): boolean {
	const key = path.split("?")[0];
	if (write && key === "predictions/batch")
		return Array.isArray(x) && x.every((y) => valid("predictions", y, true));
	if (!object(x)) return false;
	if (write)
		return key === "feedback"
			? typeof x.revision === "number"
			: typeof x.score === "number" && typeof x.prediction_id === "string";
	if (key.startsWith("health/"))
		return x.status === key.split("/")[1] && x.demo === true;
	if (key === "system/status")
		return (
			typeof x.demo === "boolean" &&
			(x.storage === "Memory" ||
				(x.storage === "PostgresDemo" &&
					x.schema_revision === "p6_backend" &&
					typeof x.persistence_checked_at === "string" &&
					Number.isFinite(Date.parse(x.persistence_checked_at)))) &&
			Number.isSafeInteger(x.events) &&
			(x.champion === null || typeof x.champion === "string") &&
			Array.isArray(x.scopes) &&
			x.scopes.includes("read") &&
			x.scopes.every((v) =>
				["read", "monitor", "predict", "feedback"].includes(v),
			) &&
			typeof x.expires === "string" &&
			Number.isFinite(Date.parse(x.expires))
		);
	if (key.startsWith("recovery/replay/"))
		return Array.isArray(x.events) && Array.isArray(x.cohorts);
	if (key === "monitoring/summary")
		return object(x.features) && object(x.current) && object(x.reference);
	if (key === "recovery/status") return "simulation" in x;
	if (key === "metrics/summary")
		return (
			typeof x.total === "number" &&
			typeof x.mature === "number" &&
			(x.metrics === null || object(x.metrics))
		);
	if (key === "feedback")
		return (
			Array.isArray(x.records) &&
			x.records.every(
				(r) =>
					object(r) &&
					typeof r.prediction_id === "string" &&
					/^[a-f0-9]{64}$/.test(r.prediction_id) &&
					typeof r.revision === "number" &&
					Number.isSafeInteger(r.revision) &&
					r.revision > 0 &&
					(r.source === "review" || r.source === "synthetic") &&
					typeof r.fraud === "boolean" &&
					typeof r.available_at === "string" &&
					Number.isFinite(Date.parse(r.available_at)),
			) &&
			(x.next_cursor === null ||
				(typeof x.next_cursor === "number" &&
					Number.isSafeInteger(x.next_cursor) &&
					x.next_cursor > 0 &&
					x.next_cursor <= 4096))
		);
	if (key === "data-quality") return typeof x.accepted === "number";
	if (key === "experiments/compare") return object(x.validation_delta);
	return (
		Array.isArray(x.records) &&
		x.records.every(object) &&
		(x.next_cursor === null || typeof x.next_cursor === "number")
	);
}

export class Client {
	private queue = Promise.resolve();
	private pending = new Map<string, Promise<unknown>>();
	private cancel = new AbortController();
	constructor(
		private token: string,
		private expire: () => void,
		private base: string = import.meta.env.VITE_API_BASE || "/api/v1",
	) {
		if (!/^\/(?!\/)[\w/-]+$/.test(base))
			throw new Error("Use a same-origin API path");
	}
	close() {
		this.cancel.abort();
		this.token = "";
		this.pending.clear();
	}
	get<K extends Path>(path: K): Promise<Result<K>> {
		const pending = this.pending.get(path);
		if (pending) return pending as Promise<Result<K>>;
		const work = this.enqueue(path).finally(() => this.pending.delete(path));
		this.pending.set(path, work);
		return work as Promise<Result<K>>;
	}
	post<K extends "predictions" | "predictions/batch" | "feedback">(
		path: K,
		body: unknown,
	) {
		return this.enqueue(path, JSON.stringify(body)) as Promise<
			K extends "feedback"
				? { revision: number }
				: K extends "predictions"
					? Prediction
					: Prediction[]
		>;
	}
	private enqueue(path: string, body?: string) {
		const request = this.queue.then(async () => {
			if (body && new TextEncoder().encode(body).length > 65536)
				throw new ApiError(413);
			const url = path.startsWith("health/")
				? "/" + path
				: this.base + "/" + path;
			for (let i = 0; i < 2; i++) {
				this.cancel.signal.throwIfAborted();
				const timeout = AbortSignal.timeout(5500);
				try {
					const res = await fetch(url, {
						method: body ? "POST" : "GET",
						body,
						headers: {
							...(path.startsWith("health/")
								? {}
								: { Authorization: "Bearer " + this.token }),
							...(body ? { "Content-Type": "application/json" } : {}),
						},
						redirect: "error",
						credentials: "omit",
						cache: "no-store",
						signal: AbortSignal.any([this.cancel.signal, timeout]),
					});
					if (!res.ok) {
						if (
							!body &&
							!i &&
							res.status === 429 &&
							!res.headers.has("retry-after")
						) {
							await new Promise((resolve) => setTimeout(resolve, 450));
							continue;
						}
						if (res.status === 401) {
							this.close();
							this.expire();
						}
						throw new ApiError(
							res.status,
							res.headers.get("x-request-id") || undefined,
							undefined,
							path,
						);
					}
					const fail = (why: string) =>
						new ApiError(
							res.status,
							res.headers.get("x-request-id") ?? undefined,
							why,
							path,
						);
					const type = res.headers
						.get("content-type")
						?.split(";")[0]
						.trim()
						.toLowerCase();
					if (type !== "application/json")
						throw fail(
							type === "text/html"
								? "Received HTML instead of JSON. Check the Vite proxy and API base."
								: "Expected a JSON response. Check the API endpoint.",
						);
					let result: unknown;
					try {
						result = await res.json();
					} catch (e) {
						if (e instanceof SyntaxError)
							throw fail("Malformed JSON from FastAPI.");
						throw e;
					}
					if (!valid(path, result, !!body))
						throw fail(
							"JSON does not match the API contract. Check the backend version.",
						);
					return result;
				} catch (e) {
					if (e instanceof ApiError) throw e;
					throw new ApiError(
						timeout.aborted ? 504 : 0,
						undefined,
						undefined,
						path,
					);
				}
			}
			throw new ApiError(429);
		});
		this.queue = request.then(
			() => {},
			() => {},
		);
		return request;
	}
}
export function useData<K extends Path>(client: Client | null, path: K) {
	const [state, set] = useState<{
		key: string;
		data?: Result<K>;
		error?: string;
		checked?: string;
		code?: number;
	}>({ key: "" });
	useEffect(() => {
		if (!client) return;
		let on = true;
		client.get(path).then(
			(data) => {
				if (on) set({ key: path, data, checked: new Date().toISOString() });
			},
			(e) => {
				if (on)
					set({
						key: path,
						error: e.message,
						code: e.status,
						checked: new Date().toISOString(),
					});
			},
		);
		return () => {
			on = false;
		};
	}, [client, path]);
	return !client
		? {
				error:
					"Connect to FastAPI and select the backend workspace to view this evidence.",
				data: undefined,
				code: undefined,
				checked: undefined,
			}
		: state.key === path
			? state
			: {
					data: undefined,
					error: undefined,
					code: undefined,
					checked: undefined,
				};
}
