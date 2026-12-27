import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { archive, duration, fmt, ms, pct, points, short } from "./domain";
import { Gates, Identifier, Matrix, tone } from "./ui";

afterEach(() => {
	cleanup();
	vi.unstubAllGlobals();
});
test("formatting preserves the measurement scale", () => {
	expect(pct(0.8490566)).toBe("84.91%");
	expect(points(28.333333)).toBe("28.33%");
	expect(duration(4500)).toBe("1 h 15 min");
	expect(ms(0.44048)).toBe("0.44 ms");
	expect(fmt(0.00000051518)).toBe("5.15e-7");
	expect(fmt(1.9056368)).toBe("1.906");
	expect(pct(null)).toBe("—");
});
test("status matching cannot classify negated or unknown states as healthy", () => {
	for (const v of [
		"unhealthy",
		"not_verified",
		null,
		"",
		"unavailable",
		"not checked",
		"unverified",
		"pending",
	])
		expect(tone(v)).not.toBe("good");
	expect(tone("ROLLBACK_VERIFIED")).toBe("good");
	expect(tone("CANARY_FAILED")).toBe("bad");
});
test("copy uses the full identifier", async () => {
	const id = archive[8].simulation_id;
	const writeText = vi.fn().mockResolvedValue(undefined);
	vi.stubGlobal("navigator", { clipboard: { writeText } });
	render(<Identifier id={id} />);
	expect(short(id)).toBe(id.slice(0, 8) + "…" + id.slice(-8));
	fireEvent.click(screen.getByRole("button"));
	expect(await screen.findByText("Copied")).toBeTruthy();
	expect(writeText).toHaveBeenCalledWith(id);
});
test("gate states and matrix orientation remain explicit", () => {
	render(
		<>
			<Matrix
				values={[
					[3, 4],
					[5, 6],
				]}
			/>
			<Gates gates={{ ap: true, recall: false, precision: undefined }} />
		</>,
	);
	for (const t of ["FP · 4", "FN · 5", "Passed", "Failed", "Hold"])
		expect(screen.getByText(t)).toBeTruthy();
});
