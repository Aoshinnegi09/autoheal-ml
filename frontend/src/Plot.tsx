import {
	Bar,
	BarChart,
	CartesianGrid,
	Legend,
	ResponsiveContainer,
	Tooltip,
	XAxis,
	YAxis,
} from "recharts";
import { fmt } from "./domain";
import type { PlotProps } from "./ui";
export default function Plot({ rows, keys, percent, unit }: PlotProps) {
	const compact = percent && rows.length <= 5;
	const suffix = percent ? "%" : (unit ?? "");
	return (
		<ResponsiveContainer width="100%" height={220} minWidth={0}>
			<BarChart data={rows} margin={{ left: 0, right: 10, top: 12, bottom: 0 }}>
				<CartesianGrid vertical={false} stroke="var(--line)" />
				<XAxis
					dataKey="name"
					tickLine={false}
					axisLine={false}
					interval={compact ? 0 : "preserveStartEnd"}
					minTickGap={12}
					tick={{ fill: "var(--muted)", fontSize: 11 }}
					tickFormatter={(v) =>
						compact
							? String(v).replace(" canary", "").replace("Restored", "Back")
							: String(v).length > 14
								? String(v).slice(0, 12) + "…"
								: v
					}
				/>
				<YAxis
					width={55}
					tickFormatter={(v) => fmt(v, 2) + (percent ? "%" : "")}
					domain={percent ? [0, 100] : [0, "auto"]}
					tick={{ fill: "var(--muted)", fontSize: 11 }}
					axisLine={false}
					tickLine={false}
				/>
				<Tooltip
					formatter={(v) => fmt(Number(v), 5) + " " + suffix}
					cursor={{ fill: "var(--line)" }}
					contentStyle={{
						background: "var(--panel)",
						border: "1px solid var(--line)",
					}}
				/>
				<Legend iconType="circle" iconSize={8} />
				{keys.map((k, i) => (
					<Bar
						key={k}
						dataKey={k}
						isAnimationActive={false}
						maxBarSize={38}
						radius={[4, 4, 0, 0]}
						fill={["var(--accent)", "var(--green)", "var(--orange)"][i]}
					/>
				))}
			</BarChart>
		</ResponsiveContainer>
	);
}
