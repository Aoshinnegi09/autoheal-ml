const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const { capturePath } = require("./capture.cjs");
const origin = process.argv.includes("--preview")
	? "http://127.0.0.1:15173"
	: "http://127.0.0.1:5173";
async function run() {
	const browser = await chromium.launch({
		executablePath:
			"C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
		chromiumSandbox: true,
		headless: true,
	});
	try {
		const p = await browser.newPage();
		p.setDefaultTimeout(7000);
		const errors = [];
		p.on("console", (m) => {
			if (m.type() === "error") errors.push("console error");
		});
		await p.emulateMedia({ reducedMotion: "reduce" });
		p.on("pageerror", (e) => errors.push(e.name));
		await p.route("**/*", (r) => {
			const u = new URL(r.request().url());
			if (/^\/(api|health)\//.test(u.pathname)) {
				errors.push("API request");
				return r.abort();
			}
			return u.origin === origin ? r.continue() : r.abort();
		});
		if (process.argv.includes("--research")) {
			await p.goto(origin + "/#/lab");
			await p.getByRole("button", { name: "Open research comparison" }).click();
			await p.getByLabel("Research seed").waitFor();
			await p.getByText(/Independent holdout/).click();
			for (const width of [1440, 768, 390]) {
				await p.setViewportSize({ width, height: 920 });
				for (const option of ["0", "1", "2"]) {
					await p.getByLabel("Research seed").selectOption(option);
					await p
						.getByLabel("Holdout seed")
						.selectOption(String(3 + Number(option)));
					await p.getByText("Native XGBoost contributions").click();
					await p.getByText(/Largest reconstruction error/).waitFor();
					await p.getByLabel("Hypothetical inputs").selectOption("8");
					assert.ok(
						await p.evaluate(
							() => document.documentElement.scrollWidth <= innerWidth + 1,
						),
					);
					await p.getByText("Native XGBoost contributions").click();
					await p.getByLabel("Holdout seed").selectOption(option);
					await p.getByLabel("Hypothetical inputs").selectOption("8");
					await p
						.getByText("Contribution change", { exact: true })
						.first()
						.waitFor();
					await p.getByRole("button", { name: "Reset inputs" }).click();
					assert.equal(
						await p.getByLabel("Hypothetical inputs").inputValue(),
						"0",
					);
					await p.getByRole("img", { name: "ROC", exact: true }).waitFor();
					assert.ok(
						await p.evaluate(
							() => document.documentElement.scrollWidth <= innerWidth + 1,
						),
					);
				}
				if (width === 1440) {
					await p
						.getByText("Tuned histogram boosting", { exact: true })
						.evaluate((el) => el.scrollIntoView());
					const path = capturePath("research");
					if (path) await p.screenshot({ path });
					for (const label of [
						"Calibration and review capacity",
						"Feature importance and local explanation",
						"Search ·",
					])
						await p.locator("summary").filter({ hasText: label }).click();
					await p.locator("svg.recharts-surface").first().waitFor();
				}
			}
			assert.deepEqual(errors, []);
			console.log("Research seeds and charts checked at 1440, 768, 390");
			return;
		}
		await p.goto(origin);
		await p.locator("svg.recharts-surface").first().waitFor();
		assert.ok(
			await p.evaluate(
				() => matchMedia("(prefers-reduced-motion: reduce)").matches,
			),
		);
		await p
			.locator("figure")
			.first()
			.locator(".recharts-legend-wrapper")
			.waitFor();
		await p.locator(".recharts-bar-rectangle").first().hover();
		await p.locator(".recharts-tooltip-wrapper").first().waitFor();
		await p.getByLabel("Explain Transactions").focus();
		await p.keyboard.press("Enter");
		assert.ok(await p.locator(".hint details[open]").count());
		await p.keyboard.press("Enter");
		const routes = await p
			.locator("aside a")
			.evaluateAll((nodes) => nodes.map((n) => n.getAttribute("href")));
		assert.equal(routes.length, 15);
		const click = (name) =>
			p.getByRole("button", { name, exact: true }).click();
		for (const [width, height] of [
			[1366, 768],
			[1920, 1080],
			[1536, 864],
			[1440, 900],
			[1280, 720],
			[1024, 768],
			[768, 1024],
			[390, 844],
			[360, 800],
		]) {
			await p.setViewportSize({ width, height });
			for (const route of routes) {
				await p.evaluate((hash) => (location.hash = hash), route);
				await p.waitForFunction(
					(h) =>
						document.querySelector("aside a.selected")?.getAttribute("href") ===
						h,
					route,
				);
				await p.evaluate(
					() =>
						new Promise((done) =>
							requestAnimationFrame(() => requestAnimationFrame(done)),
						),
				);
				const stats = await p.evaluate(() => [
					document.documentElement.scrollWidth - innerWidth,
					...Array.from(document.querySelectorAll(".scroll")).map(
						(x) => x.scrollWidth - x.clientWidth,
					),
				]);
				if (Math.max(...stats) > 1) errors.push([width, route, stats]);
				if (await p.getByText(/Unexpected evidence shape/).count())
					errors.push([width, route, "error"]);
				if (
					[390, 1366, 1440].includes(width) &&
					["#/overview", "#/impact", "#/deployments", "#/status"].includes(
						route,
					)
				) {
					const path = capturePath(width + "-" + route.slice(2));
					if (path) await p.screenshot({ path });
				}
			}
			console.log(width, "checked");
			if (width === 1366) {
				await click("Toggle navigation");
				await click("Toggle navigation");
				await click("Switch theme");
			}
			if (width === 1024) await click("Switch theme");
		}
		await click("Toggle navigation");
		await p.getByRole("link", { name: "Overview", exact: true }).click();
		for (const letter of "ABCDEFGHIJKLM") {
			await p.getByLabel("Scenario", { exact: true }).selectOption(letter);
			await p.waitForFunction(
				(l) => document.querySelector(".context span")?.textContent === l,
				letter,
			);
			assert.equal(await p.getByText(/Unexpected evidence shape/).count(), 0);
		}
		await p.getByLabel("Scenario", { exact: true }).selectOption("I");
		await click("Toggle navigation");
		await p
			.getByRole("link", { name: "Rollback & replay", exact: true })
			.click();
		await click("Failure");
		assert.equal(
			await p.getByText("Rollback verified", { exact: true }).count(),
			0,
		);
		await click("Rollback");
		assert.equal(
			await p.getByText("Rollback verified", { exact: true }).count(),
			0,
		);
		await click("Verification");
		await p
			.locator(".badge")
			.filter({ hasText: "Rollback verified" })
			.waitFor();
		await p.locator("li details summary").first().click();
		assert.ok(await p.locator("li details[open]").count());
		await click("Connect");
		await p.keyboard.press("Escape");
		assert.equal(await p.locator("dialog[open]").count(), 0);
		console.log("findings", JSON.stringify(errors.slice(0, 20)), errors.length);
		assert.equal(errors.length, 0);
	} finally {
		await browser.close();
	}
}
run().catch((e) => {
	console.error(e.message.slice(0, 500));
	process.exitCode = 1;
});
