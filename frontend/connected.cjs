// Accept only a disposable grant from the parent runner via an anonymous pipe.
const assert = require("node:assert/strict");
const { capturePath } = require("./capture.cjs");
const { chromium } = require("playwright-core");
const demo = process.argv[2];
const origin = "http://127.0.0.1:15173";
let phase = "startup";
async function check() {
	let secret = "";
	for await (const chunk of process.stdin) secret += chunk;
	assert.ok(/^[\w-]{43}$/.test(secret));
	const browser = await chromium.launch({
		headless: true,
		chromiumSandbox: true,
		executablePath:
			"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
	});
	try {
		const page = await browser.newPage({
			viewport: { width: 1440, height: 950 },
			reducedMotion: "reduce",
		});
		page.setDefaultTimeout(16000);
		const failures = [];
		const seen = [];
		page.on("pageerror", () => failures.push("render"));
		page.on("console", (m) => {
			if (m.type() === "error" && !m.text().includes("Failed to load resource"))
				failures.push("console");
		});
		page.on("request", (r) => {
			const u = new URL(r.url());
			if (u.pathname.startsWith("/api/") || u.pathname.startsWith("/health/"))
				seen.push(u.pathname);
		});
		await page.route("**/*", (r) =>
			new URL(r.request().url()).origin === origin ? r.continue() : r.abort(),
		);
		const click = (name) => {
			phase = name;
			return page.getByRole("button", { name, exact: true }).click();
		};
		const navigate = async (name) => {
			phase = name;
			await page.getByRole("link", { name, exact: true }).click();
			await page
				.getByRole("heading", {
					level: 1,
					name: name === "Overview" ? "AutoHeal ML" : name,
					exact: true,
				})
				.waitFor();
		};
		const settle = async () => {
			await page.locator("main .loading").first().waitFor({ state: "hidden" });
			await page.waitForLoadState("networkidle");
			assert.equal(
				await page.getByText(/Unexpected evidence shape/).count(),
				0,
			);
			assert.equal(await page.locator("input[type=password]").inputValue(), "");
			assert.equal(
				await page.evaluate(() => localStorage.length + sessionStorage.length),
				0,
			);
			assert.ok(
				await page.evaluate(
					() => document.documentElement.scrollWidth <= innerWidth + 1,
				),
			);
		};
		const capture = async (name) => {
			await settle();
			const path = capturePath(demo + "-" + name);
			if (!path) return;
			await page.evaluate(() => window.scrollTo(0, 0));
			await page.screenshot({ path });
		};
		const login = async () => {
			phase = "connect";
			await click("Connect");
			await page.getByLabel("Bearer token").fill(secret);
			await click("Start session");
			await page.getByText(/● Connected/).waitFor();
			await settle();
		};
		await page.goto(origin);
		await login();
		if (demo === "write") {
			await navigate("Predictions");
			await click("Predict 1");
			await page
				.getByText(/score .*threshold/)
				.first()
				.waitFor();
			await click("Record outcome revision");
			await page.getByText(/Feedback recorded · revision 1/).waitFor();
			await page.getByLabel("Revision").fill("2");
			await page.getByLabel("Outcome").selectOption("yes");
			await click("Record outcome revision");
			await page.getByText(/Feedback recorded · revision 2/).waitFor();
			await click("Queue & add");
			await click("Predict 2");
			await page
				.getByText(/score .*threshold/)
				.nth(1)
				.waitFor();
			await navigate("Model registry");
			await page
				.getByText(/Demo incumbent/)
				.first()
				.click();
			await page
				.getByText(/Artifact digest only/)
				.first()
				.waitFor();
			await navigate("Experiments");
			await page
				.getByText(/demo-amount-v1/)
				.first()
				.click();
			await navigate("Audit logs");
			await page.getByText("Feedback", { exact: true }).first().waitFor();
			await page.getByLabel("Search records").fill("Feedback");
			await capture("audit");
			await navigate("System status");
			await page.getByText("Ready", { exact: true }).waitFor();
			await capture("status");
			await navigate("Overview");
			await page.getByLabel("Scenario", { exact: true }).selectOption("I");
			await settle();
			const count = seen.length;
			await navigate("Audit logs");
			await page
				.getByRole("button", { name: "Open backend workspace" })
				.waitFor();
			assert.equal(count, seen.length);
			await click("Open backend workspace");
			await settle();
			await click("Sign out");
			assert.equal(
				await page.getByText("Feedback", { exact: true }).count(),
				0,
			);
			await login();
		} else {
			assert.equal(
				await page.getByLabel("Scenario", { exact: true }).inputValue(),
				"live",
			);
			await capture("overview");
			for (const [name, slug] of [
				["Performance", "performance"],
				["Drift monitoring", "drift"],
				["Data quality", "quality"],
				["Incidents", "incidents"],
				["Self-healing", "healing"],
				["Deployments", "deployments"],
				["Business impact", "impact"],
			]) {
				await navigate(name);
				await capture(slug);
				assert.equal(await page.locator("main [role=alert]").count(), 0);
			}
			await navigate("Rollback & replay");
			for (const step of ["Failure", "Rollback", "Verification"]) {
				await click(step);
				await settle();
				assert.equal(
					await page
						.locator(".badge")
						.filter({ hasText: "Rollback verified" })
						.count(),
					Number(step === "Verification"),
				);
			}
			await capture("rollback");
			await navigate("Predictions");
			await page.getByText(/Prediction unavailable/).waitFor();
			assert.equal(
				await page.getByRole("button", { name: "Predict 1" }).count(),
				0,
			);
			await navigate("Simulation lab");
			assert.equal(await page.getByText("Recorded evidence").count(), 1);
			await navigate("System status");
			await capture("status");
		}
		await click("Sign out");
		assert.ok(!failures.length);
		console.log("verified", demo, JSON.stringify([...new Set(seen)]));
	} finally {
		await browser.close();
	}
}
check().catch((e) => {
	console.error("Failed at", phase, e.name);
	console.error(e.stack?.match(/connected\.cjs:\d+:\d+/g));
	process.exitCode = 1;
});
