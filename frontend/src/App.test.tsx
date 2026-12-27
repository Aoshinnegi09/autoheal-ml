import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import { Client } from "./api";
import { archive, cohorts, fmt, inr, pct } from "./domain";
import { ReplayView } from "./Evidence";
import { minor } from "./Live";

beforeEach(() => {
	HTMLDialogElement.prototype.showModal = function () {
		this.open = true;
	};
	HTMLDialogElement.prototype.close = function () {
		this.open = false;
		this.dispatchEvent(new Event("close"));
	};
	vi.stubGlobal(
		"ResizeObserver",
		class {
			observe() {}
			disconnect() {}
			unobserve() {}
		},
	);
});
afterEach(() => {
	cleanup();
	vi.unstubAllGlobals();
});
function mount(path = "/") {
	render(
		<MemoryRouter initialEntries={[path]}>
			<App />
		</MemoryRouter>,
	);
}
function click(name: string) {
	fireEvent.click(screen.getByRole("button", { name }));
}
test("distinguishes zero, missing and integer paise", () => {
	expect(fmt(null)).toBe("—");
	expect(pct(0)).toBe("0%");
	expect(inr(12345678)).toContain("1,23,456.78");
	expect(minor("1.01")).toBe(101);
	for (const v of ["0", "0.001", "1e4", "-1", "90071992547409.92"])
		expect(() => minor(v)).toThrow();
});
test("render and change recorded cases without API calls", () => {
	mount();
	expect(screen.getAllByText("Rollback verified")[0]).toBeTruthy();
	fireEvent.change(screen.getByLabelText("Scenario"), {
		target: { value: "A" },
	});
	expect(screen.getByText("Observe")).toBeTruthy();
	fireEvent.click(screen.getByRole("link", { name: "Drift monitoring" }));
	expect(screen.getByText("Score PSI")).toBeTruthy();
});
test("mobile menu opens and closes from navigation", () => {
	vi.stubGlobal("innerWidth", 390);
	mount();
	click("Toggle navigation");
	const dialog = screen.getByRole("dialog");
	expect(dialog.hasAttribute("open")).toBe(true);
	fireEvent(dialog, new Event("cancel"));
	expect(screen.queryByRole("dialog")).toBeNull();
});
test("same-time rollback does not reveal verification early", () => {
	render(<ReplayView s={archive[8]} client={null} />);
	expect(screen.queryByText("Rollback verified")).toBeNull();
	click("Failure");
	expect(screen.queryByText("Rolled back")).toBeNull();
	click("Rollback");
	expect(screen.queryByText("Rollback verified")).toBeNull();
	click("Verification");
	expect(screen.getAllByText("Rollback verified").length).toBeGreaterThan(0);
	click("Restart");
	expect(screen.queryByText("Rollback verified")).toBeNull();
});
test("actual canary allocation and mature outcome comparison", () => {
	mount("/deployments");
	expect(screen.getByText("28.33%").title).toBe(
		String(archive[8].stages?.[1].observed_pct),
	);
	expect(cohorts(archive[8]).at(-1)?.metrics.average_precision).toBeGreaterThan(
		cohorts(archive[8])[3].metrics.average_precision ?? 1,
	);
});
test("no history invented for stable operation", () => {
	render(<ReplayView s={archive[0]} client={null} />);
	expect(screen.getByText("No historical events retained.")).toBeTruthy();
});
test("deduplicates in-flight reads and clears expired sessions", async () => {
	const expire = vi.fn(),
		fetcher = vi.fn(async () => new Response(null, { status: 401 }));
	vi.stubGlobal("fetch", fetcher);
	const c = new Client(crypto.randomUUID(), expire);
	const a = c.get("system/status");
	expect(c.get("system/status")).toBe(a);
	await expect(a).rejects.toMatchObject({ status: 401 });
	expect(expire).toHaveBeenCalledOnce();
	await expect(c.get("models")).rejects.toThrow();
	expect(fetcher).toHaveBeenCalledOnce();
});
test("write failures never retry or expose server messages", async () => {
	const fn = vi.fn(async () => new Response("internal", { status: 429 }));
	vi.stubGlobal("fetch", fn);
	await expect(
		new Client(crypto.randomUUID(), vi.fn()).post("feedback", {}),
	).rejects.toMatchObject({ status: 429 });
	expect(fn).toHaveBeenCalledOnce();
});
test("bad shapes and oversized requests fail closed", async () => {
	const fn = vi.fn(async () => Response.json({}));
	vi.stubGlobal("fetch", fn);
	const c = new Client(crypto.randomUUID(), vi.fn());
	await expect(c.get("models")).rejects.toMatchObject({
		status: 200,
		problem: expect.stringContaining("contract"),
	});
	await expect(c.post("predictions", "x".repeat(65537))).rejects.toMatchObject({
		status: 413,
	});
	expect(fn).toHaveBeenCalledOnce();
});
test("connect shows pending state then empty demo and permission restrictions", async () => {
	vi.stubGlobal(
		"fetch",
		vi.fn(async (url: string) =>
			Response.json(
				url.endsWith("status")
					? {
							demo: true,
							storage: "Memory",
							events: 2,
							champion: null,
							expires: new Date(Date.now() + 60000).toISOString(),
							scopes: ["read"],
						}
					: { records: [], next_cursor: null },
			),
		),
	);
	mount("/predictions");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	expect(screen.getByText("Loading evidence…")).toBeTruthy();
	expect(await screen.findByText("No matching records.")).toBeTruthy();
	expect(screen.queryByText("Predict 1")).toBeNull();
	click("Sign out");
	expect(screen.getByText(/Connect to FastAPI or choose/)).toBeTruthy();
});

test("Vite gateway failure identifies the first request and clears on archive selection", async () => {
	const fetcher = vi.fn(
		async () =>
			new Response("untrusted detail", {
				status: 502,
				headers: { "Content-Type": "text/plain" },
			}),
	);
	vi.stubGlobal("fetch", fetcher);
	mount();
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	const alert = await screen.findByRole("alert");
	expect(alert.textContent).toContain("system/status · FastAPI unavailable");
	expect(alert.textContent).not.toContain("untrusted");
	expect(fetcher).toHaveBeenCalledWith(
		"/api/v1/system/status",
		expect.anything(),
	);
	expect(fetcher).toHaveBeenCalledOnce();
	fireEvent.change(screen.getByLabelText("Scenario"), {
		target: { value: "I" },
	});
	expect(screen.queryByRole("alert")).toBeNull();
	expect(screen.getByText("Recorded evidence")).toBeTruthy();
});
test("HTML fallback, invalid JSON and missing grant fields are distinct", async () => {
	const client = new Client(crypto.randomUUID(), vi.fn());
	vi.stubGlobal(
		"fetch",
		vi
			.fn()
			.mockResolvedValueOnce(
				new Response("<html/>", { headers: { "Content-Type": "text/html" } }),
			)
			.mockResolvedValueOnce(
				new Response("{", { headers: { "Content-Type": "application/json" } }),
			)
			.mockResolvedValueOnce(
				Response.json({
					demo: true,
					storage: "Memory",
					events: 1,
					champion: null,
				}),
			),
	);
	for (const reason of ["HTML", "Malformed", "contract"])
		await expect(client.get("system/status")).rejects.toThrow(reason);
});

test("failed refresh drops the connected workspace and cannot reuse the old grant", async () => {
	const request = vi
		.fn()
		.mockResolvedValueOnce(
			Response.json({
				demo: true,
				storage: "Memory",
				events: 1,
				champion: null,
				scopes: ["read"],
				expires: new Date(Date.now() + 60000).toISOString(),
			}),
		)
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }))
		.mockResolvedValueOnce(new Response(null, { status: 502 }));
	vi.stubGlobal("fetch", request);
	mount("/lab");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	await screen.findByText(/● Connected/);
	click("Refresh backend");
	await screen.findByRole("alert");
	expect(screen.queryByText(/● Connected/)).toBeNull();
	expect(screen.queryByText(/Backend · Prediction demo/)).toBeNull();
});

test("all routes render without backend traffic in recorded mode", () => {
	const fetcher = vi.fn();
	vi.stubGlobal("fetch", fetcher);
	mount();
	const links = screen
		.getAllByRole("link")
		.filter((x) => !x.getAttribute("aria-label")?.startsWith("Explore"));
	expect(links).toHaveLength(15);
	for (const link of links) {
		fireEvent.click(link);
		expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
			link.textContent === "Overview" ? "AutoHeal ML" : link.textContent,
		);
		expect(screen.queryByRole("alert")).toBeNull();
	}
	expect(fetcher).not.toHaveBeenCalled();
});
test("audit history needs a session and supports a keyboard-accessible connection dialog", () => {
	mount("/audit");
	expect(screen.queryByLabelText("Scenario")).toBeNull();
	click("Connect backend");
	const d = screen.getByRole("dialog") as HTMLDialogElement;
	expect(d.open).toBe(true);
	click("Cancel");
	expect(d.open).toBe(false);
});
test("disconnected status is unchecked and has one action", () => {
	mount("/status");
	expect(screen.getAllByText("Not checked")).toHaveLength(4);
	expect(screen.queryByText("Healthy")).toBeNull();
	expect(
		screen.getAllByRole("button", { name: "Connect backend" }),
	).toHaveLength(1);
});
test("theme and collapse state do not change the selected scenario", () => {
	mount();
	click("Switch theme");
	expect(
		screen
			.getByRole("button", { name: "Switch theme" })
			.getAttribute("aria-pressed"),
	).toBe("true");
	click("Toggle navigation");
	expect((screen.getByLabelText("Scenario") as HTMLSelectElement).value).toBe(
		"I",
	);
});
test("the lab filters all thirteen cases and opens recorded evidence", () => {
	mount("/lab");
	expect(screen.getAllByText("Inspect evidence →")).toHaveLength(13);
	fireEvent.change(screen.getByLabelText("Filter scenarios"), {
		target: { value: "Normal operation" },
	});
	click("Inspect evidence →");
	expect(screen.getByText("Observe")).toBeTruthy();
});
test("cost comparisons preserve separate populations", () => {
	mount("/impact");
	expect(screen.getAllByText("₹4,089").length).toBeGreaterThan(0);
	expect(
		screen.getByText(/Scheduled and intelligent strategies tie/),
	).toBeTruthy();
	expect(screen.getByText(/89.85% reduction/).textContent).toContain("₹394");
});
test("status checks report health only after direct evidence", async () => {
	const data: Record<string, object> = {
		"/api/v1/system/status": {
			events: 2,
			champion: null,
			demo: true,
			storage: "Memory",
			scopes: ["read"],
			expires: new Date(Date.now() + 30000).toISOString(),
		},
		"/api/v1/simulations": { records: [], next_cursor: null },
		"/health/live": { status: "live", demo: true },
		"/api/v1/metrics/summary": { total: 0, mature: 0, metrics: null },
	};
	vi.stubGlobal(
		"fetch",
		vi.fn(async (url: string) =>
			data[url]
				? Response.json(data[url])
				: new Response(null, { status: url.endsWith("ready") ? 503 : 404 }),
		),
	);
	mount("/status");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	expect(await screen.findByText("Healthy")).toBeTruthy();
	expect(await screen.findByText("Unavailable")).toBeTruthy();
	expect(await screen.findAllByText("Insufficient evidence")).toHaveLength(2);
});
test("a connected session can view recorded history without reading protected audit data", async () => {
	const fetcher = vi
		.fn()
		.mockResolvedValueOnce(
			Response.json({
				demo: true,
				storage: "Memory",
				events: 1,
				champion: null,
				scopes: ["read"],
				expires: new Date(Date.now() + 60000).toISOString(),
			}),
		)
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }))
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }));
	vi.stubGlobal("fetch", fetcher);
	mount("/lab");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	await screen.findByText(/● Connected/);
	click("Explore automatic rollback");
	fireEvent.click(screen.getByRole("link", { name: "Audit logs" }));
	expect(screen.getByText("Recorded evidence")).toBeTruthy();
	expect(fetcher).toHaveBeenCalledTimes(2);
	click("Open backend workspace");
	expect(await screen.findByText("No matching records.")).toBeTruthy();
	expect(fetcher).toHaveBeenLastCalledWith(
		"/api/v1/audit-events?limit=10&cursor=0",
		expect.anything(),
	);
});
test("elapsed grant time clears the connected workspace without another request", async () => {
	const fetcher = vi
		.fn()
		.mockResolvedValueOnce(
			Response.json({
				demo: true,
				storage: "Memory",
				events: 1,
				champion: null,
				scopes: ["read"],
				expires: new Date(Date.now() - 10).toISOString(),
			}),
		)
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }));
	vi.stubGlobal("fetch", fetcher);
	mount("/lab");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	expect(await screen.findByText(/Session expired\. Connect/)).toBeTruthy();
	expect(screen.queryByText(/● Connected/)).toBeNull();
	expect(fetcher).toHaveBeenCalledTimes(2);
});

test("request deadline reports timeout and releases the sequential queue", async () => {
	const timeout = new AbortController();
	const spy = vi
		.spyOn(AbortSignal, "timeout")
		.mockReturnValueOnce(timeout.signal);
	try {
		const fetcher = vi
			.fn()
			.mockImplementationOnce(async () => {
				timeout.abort();
				throw new Error("internal");
			})
			.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }));
		vi.stubGlobal("fetch", fetcher);
		const client = new Client(crypto.randomUUID(), vi.fn());
		await expect(client.get("models")).rejects.toMatchObject({ status: 504 });
		await expect(client.get("experiments")).resolves.toMatchObject({
			records: [],
		});
		expect(fetcher).toHaveBeenCalledTimes(2);
	} finally {
		spy.mockRestore();
	}
});

test("duplicate event IDs are rejected before batch submission", async () => {
	const fetcher = vi
		.fn()
		.mockResolvedValueOnce(
			Response.json({
				demo: true,
				storage: "Memory",
				events: 1,
				champion: null,
				scopes: ["read", "predict"],
				expires: new Date(Date.now() + 60000).toISOString(),
			}),
		)
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }))
		.mockResolvedValueOnce(Response.json({ records: [], next_cursor: null }));
	vi.stubGlobal("fetch", fetcher);
	mount("/predictions");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	await screen.findByText("No matching records.");
	const event = screen.getByLabelText(/Event id/) as HTMLInputElement;
	const original = event.value;
	click("Queue & add");
	fireEvent.change(event, { target: { value: original } });
	click("Predict 2");
	expect(await screen.findByText(/different event ID/)).toBeTruthy();
	expect(fetcher).toHaveBeenCalledTimes(3);
});

test("PostgreSQL session requires verified schema and dated persistence evidence", async () => {
	const status = {
		demo: true,
		storage: "PostgresDemo",
		events: 4,
		champion: null,
		scopes: ["read"],
		expires: new Date(Date.now() + 60000).toISOString(),
	};
	const checked = {
		...status,
		schema_revision: "p6_backend",
		persistence_checked_at: new Date().toISOString(),
	};
	vi.stubGlobal(
		"fetch",
		vi
			.fn()
			.mockResolvedValueOnce(Response.json(status))
			.mockResolvedValueOnce(
				Response.json({ ...checked, schema_revision: "p2_initial" }),
			)
			.mockResolvedValueOnce(Response.json(checked)),
	);
	const client = new Client(crypto.randomUUID(), vi.fn());
	await expect(client.get("system/status")).rejects.toThrow();
	await expect(client.get("system/status")).rejects.toThrow();
	await expect(client.get("system/status")).resolves.toEqual(checked);
});
test("feedback history presents revisions with explicit outcomes", async () => {
	vi.stubGlobal(
		"fetch",
		vi.fn(async (url: string) =>
			Response.json(
				url.endsWith("status")
					? {
							demo: true,
							storage: "Memory",
							events: 4,
							champion: null,
							scopes: ["read"],
							expires: new Date(Date.now() + 60000).toISOString(),
						}
					: {
							records: url.includes("/feedback?")
								? [
										{
											prediction_id: "a".repeat(64),
											revision: 2,
											source: "review",
											fraud: false,
											available_at: new Date().toISOString(),
										},
									]
								: [],
							next_cursor: null,
						},
			),
		),
	);
	mount("/predictions");
	click("Connect");
	fireEvent.change(screen.getByLabelText("Bearer token"), {
		target: { value: crypto.randomUUID() },
	});
	click("Start session");
	await screen.findByText("Show feedback history");
	click("Show feedback history");
	expect(await screen.findByText("Legitimate")).toBeTruthy();
	click("Hide feedback history");
	expect(screen.queryByText("Legitimate")).toBeNull();
});

test("recorded research switches cohorts without backend access", async () => {
	const fetcher = vi.fn();
	vi.stubGlobal("fetch", fetcher);
	mount("/lab");
	click("Open research comparison");
	const selector = await screen.findByLabelText("Research seed");
	expect(screen.getByText(/67 positives among 746/)).toBeTruthy();
	fireEvent.change(selector, { target: { value: "1" } });
	expect(screen.getByText(/80 positives among 745/)).toBeTruthy();
	expect(screen.getByRole("img", { name: "ROC" })).toBeTruthy();
	expect(fetcher).not.toHaveBeenCalled();
	click("Hide research comparison");
	expect(screen.queryByLabelText("Research seed")).toBeNull();
});

test("hypotheticals reset on cohort change and never write", async () => {
	const fetcher = vi.fn();
	vi.stubGlobal("fetch", fetcher);
	mount("/lab");
	click("Open research comparison");
	fireEvent.click(await screen.findByText(/Independent holdout/));
	const variant = screen.getByLabelText(
		"Hypothetical inputs",
	) as HTMLSelectElement;
	const original = screen.getByText(/Decision unchanged/).textContent;
	fireEvent.change(variant, { target: { value: "8" } });
	expect(screen.getByText(/Contribution change/)).toBeTruthy();
	expect(screen.getByText(/Original .*hypothetical/).textContent).not.toBe(
		original,
	);
	click("Reset inputs");
	expect(variant.value).toBe("0");
	fireEvent.change(variant, { target: { value: "2" } });
	fireEvent.change(screen.getByLabelText("Holdout seed"), {
		target: { value: "2" },
	});
	expect(variant.value).toBe("0");
	expect(fetcher).not.toHaveBeenCalled();
});

test("CPU cohort separates native margins and logistic boundary cases", async () => {
	const fetcher = vi.fn();
	vi.stubGlobal("fetch", fetcher);
	mount("/lab");
	click("Open research comparison");
	fireEvent.click(await screen.findByText(/Independent holdout/));
	const selector = screen.getByLabelText("Holdout seed");
	fireEvent.change(selector, { target: { value: "3" } });
	expect(screen.getByText(/External evaluation deferred/)).toBeTruthy();
	expect(screen.getByText(/Boundary examples/)).toBeTruthy();
	fireEvent.click(screen.getByText("Native XGBoost contributions"));
	expect(screen.getByText(/Largest reconstruction error/)).toBeTruthy();
	fireEvent.change(screen.getByLabelText("Hypothetical inputs"), {
		target: { value: "2" },
	});
	expect(screen.getByText(/Decision changed/)).toBeTruthy();
	fireEvent.change(selector, { target: { value: "1" } });
	expect(screen.queryByText(/Native XGBoost/)).toBeNull();
	expect(fetcher).not.toHaveBeenCalled();
});

test("public probes omit bearer and server cooldown prevents immediate retry", async () => {
	const fetchMock = vi
		.fn()
		.mockResolvedValueOnce(Response.json({ status: "live", demo: true }))
		.mockResolvedValueOnce(
			new Response(null, { status: 429, headers: { "Retry-After": "20" } }),
		);
	vi.stubGlobal("fetch", fetchMock);
	const client = new Client(crypto.randomUUID(), vi.fn());
	await client.get("health/live");
	expect(
		new Headers(fetchMock.mock.calls[0][1].headers).has("Authorization"),
	).toBe(false);
	await expect(client.get("models")).rejects.toMatchObject({ status: 429 });
	expect(fetchMock).toHaveBeenCalledTimes(2);
	client.close();
});
