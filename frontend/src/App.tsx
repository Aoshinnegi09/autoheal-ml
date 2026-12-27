import {
	Activity,
	Boxes,
	ChartNetwork,
	ChartNoAxesCombined,
	FlaskConical,
	GitBranch,
	History,
	IndianRupee,
	LayoutDashboard,
	LogOut,
	Microscope,
	Moon,
	PanelLeft,
	Plug,
	RefreshCw,
	ScanLine,
	ScrollText,
	Server,
	ShieldCheck,
	Sun,
	TriangleAlert,
	Workflow,
	X,
} from "lucide-react";
import {
	Component,
	lazy,
	type ReactNode,
	Suspense,
	useCallback,
	useEffect,
	useRef,
	useState,
} from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { ApiError, Client } from "./api";
import {
	archive,
	descriptions,
	duration,
	type Scenario,
	type Status,
	utc,
} from "./domain";
import {
	Deployments,
	Impact,
	Overview,
	Performance,
	Workflow as Recovery,
	ReplayView,
} from "./Evidence";
import { Inventory, Monitoring, Predictions, System } from "./Live";
import { Badge, Loading } from "./ui";

const pages = [
	["Workspace", "overview", "Overview", LayoutDashboard],
	["", "predictions", "Predictions", ScanLine],
	["Machine learning", "models", "Model registry", Boxes],
	["", "experiments", "Experiments", FlaskConical],
	["", "performance", "Performance", ChartNoAxesCombined],
	["Observability", "drift", "Drift monitoring", ChartNetwork],
	["", "quality", "Data quality", ShieldCheck],
	["", "incidents", "Incidents", TriangleAlert],
	["Automation", "healing", "Self-healing", Workflow],
	["", "deployments", "Deployments", GitBranch],
	["", "replay", "Rollback & replay", History],
	["Research", "lab", "Simulation lab", Microscope],
	["", "impact", "Business impact", IndianRupee],
	["System", "audit", "Audit logs", ScrollText],
	["", "status", "System status", Server],
] as const;
class Boundary extends Component<{ children: ReactNode }> {
	state = { failed: false };
	static getDerivedStateFromError() {
		return { failed: true };
	}
	render() {
		return this.state.failed ? (
			<p role="alert">
				Unexpected evidence shape. Refresh or reconnect to the current backend.
			</p>
		) : (
			this.props.children
		);
	}
}
type Session = {
	client: Client;
	status: Status;
	scenario?: Scenario;
	at: string;
};
const purpose: Record<string, string> = {
	overview:
		"Monitor model health, operational performance and recovery activity.",
	predictions: "Score synthetic transactions and review delayed feedback.",
	models: "Inspect model versions, lineage and selection decisions.",
	experiments: "Compare validation results from compatible training runs.",
	performance: "Evaluate ranking, detection and errors across mature outcomes.",
	drift: "Investigate shifts in input features and model scores.",
	quality: "Review data checks, label coverage and training restrictions.",
	incidents: "Trace degradation signals and investigate suspected causes.",
	healing: "Follow retraining decisions, evaluation gates and verification.",
	deployments: "Inspect staged releases, traffic allocation and safety checks.",
	replay: "Reconstruct historical routing decisions at a read-only cutoff.",
	lab: "Explore controlled failure scenarios and protective responses.",
	impact: "Compare simulated costs across strategies and recovery cohorts.",
	audit: "Trace authorized operations and lifecycle changes.",
	status: "Check demo availability, model readiness and monitoring evidence.",
};
const protectedPages = [
	"audit",
	"predictions",
	"models",
	"experiments",
	"status",
];
const groups = [
	"Normal operation",
	"Drift & degradation",
	"Quality & delayed labels",
	"Candidate evaluation",
	"Deployment & rollback",
	"Resilience",
];
const Research = lazy(() => import("./Research"));
function Lab({ choose }: { choose: (v: string) => void }) {
	const [filter, set] = useState("All scenarios");
	const [research, show] = useState(false);
	return (
		<>
			<section className="feature">
				<History size={32} />
				<div>
					<h2>I · Automatic rollback</h2>
					<p>
						Trace a failed activation, restoration and delayed verification.
						These are retained runs. Selecting a case does not retrain a model.
					</p>
					<button type="button" className="primary" onClick={() => choose("I")}>
						Explore automatic rollback
					</button>
				</div>
			</section>
			<div className="row">
				<select
					aria-label="Filter scenarios"
					value={filter}
					onChange={(e) => set(e.target.value)}
				>
					{["All scenarios", ...groups].map((g) => (
						<option key={g}>{g}</option>
					))}
				</select>
				<details>
					<summary>Developer instructions</summary>For an authorized fresh run,
					follow docs/local-demo.md and supply a scenario letter to the guarded
					backend launcher. Rejection can be the intended protection.
				</details>
			</div>
			<button
				type="button"
				aria-expanded={research}
				onClick={() => show(!research)}
			>
				{research ? "Hide research comparison" : "Open research comparison"}
			</button>
			{research && (
				<Suspense fallback={<Loading />}>
					<Research />
				</Suspense>
			)}
			<div className="lab">
				{archive.map((x, i) => {
					const group = groups[[0, 1, 1, 2, 2, 3, 4, 4, 4, 5, 5, 5, 5][i]];
					if (filter !== "All scenarios" && group !== filter) return null;
					const Icon = i < 6 ? ChartNetwork : i < 9 ? GitBranch : ShieldCheck;
					return (
						<section key={x.scenario}>
							<small>
								<Icon size={16} /> {group}
							</small>
							<h2>
								{x.scenario} · {descriptions[x.scenario][0]}
							</h2>
							<p>{descriptions[x.scenario][1]}</p>
							<div className="row">
								<Badge value={x.state ?? x.action} />
								<small>{duration(x.elapsed_s)}</small>
							</div>
							<button type="button" onClick={() => choose(x.scenario)}>
								Inspect evidence →
							</button>
						</section>
					);
				})}
			</div>
		</>
	);
}
function Guidance({
	name,
	connected,
	act,
}: {
	name: string;
	connected: boolean;
	act: () => void;
}) {
	return (
		<section className="feature">
			<Plug size={30} />
			<div>
				<h2>{name} requires the backend workspace</h2>
				<p>
					{connected
						? "Your session is connected. Switch from recorded evidence to inspect this demo."
						: "Connect to FastAPI or choose a recorded scenario on Overview. This page needs a temporary demo token."}
				</p>
				<button className="primary" type="button" onClick={act}>
					{connected ? "Open backend workspace" : "Connect backend"}
				</button>
			</div>
		</section>
	);
}
function View({
	page,
	s,
	session,
	choose,
}: {
	page: string;
	s?: Scenario;
	session?: Session;
	choose: (v: string) => void;
}) {
	const client = session?.client ?? null,
		status = session?.status;
	if (page === "lab") return <Lab choose={choose} />;
	if (page === "status") return <System client={client} status={status} />;
	if (page === "predictions")
		return <Predictions client={client} status={status} />;
	if (["models", "experiments", "audit"].includes(page))
		return <Inventory client={client} page={page} />;
	if (page === "quality" || page === "drift")
		return <Monitoring client={client} s={s} quality={page === "quality"} />;
	if (!s)
		return (
			<>
				<p>
					No loaded simulation. Use Predictions to score synthetic transactions
					or choose a recorded case.
				</p>
				<System client={client} status={status} />
			</>
		);
	switch (page) {
		case "replay":
			return <ReplayView s={s} client={client} />;
		case "incidents":
		case "healing":
			return <Recovery s={s} client={client} healing={page === "healing"} />;
		case "performance":
			return <Performance s={s} />;
		case "deployments":
			return <Deployments s={s} />;
		case "impact":
			return <Impact s={s} />;
		default:
			return <Overview s={s} />;
	}
}
export function App() {
	const path = useLocation().pathname.slice(1),
		navigate = useNavigate();
	const [, page, title] = pages.find((x) => x[1] === path) ?? pages[0];
	const [light, theme] = useState(false),
		[collapsed, collapse] = useState(false),
		[open, drawer] = useState(false);
	const [source, select] = useState("I"),
		[session, save] = useState<Session>(),
		[busy, wait] = useState(false),
		[error, tell] = useState("");
	const dialog = useRef<HTMLDialogElement>(null),
		current = useRef<Client | null>(null);
	const restricted = protectedPages.includes(page);
	const live = source === "live" ? session : undefined;
	const s = live ? live.scenario : archive.find((x) => x.scenario === source);
	const clear = useCallback((reason = "") => {
		current.current?.close();
		current.current = null;
		save(undefined);
		select("");
		tell(reason);
		wait(false);
	}, []);
	useEffect(() => {
		if (!session) return;
		const timer = setTimeout(
			() => clear("Session expired. Connect with a new token."),
			Math.max(0, Date.parse(session.status.expires ?? "") - Date.now()),
		);
		return () => clearTimeout(timer);
	}, [session, clear]);
	useEffect(() => () => current.current?.close(), []);
	async function connect(client: Client) {
		current.current = client;
		wait(true);
		tell("");
		try {
			const status = await client.get("system/status");
			if (!status.demo) throw new ApiError(403);
			let scenario = (await client.get("simulations")).records.at(-1);
			if (scenario && !descriptions[scenario.scenario]) throw new ApiError(502);
			if (scenario && !scenario.timeline)
				scenario = {
					...scenario,
					timeline: (await client.get("recovery/history?limit=20")).records,
				};
			if (current.current !== client) return;
			save({ client, status, scenario, at: new Date().toISOString() });
			select("live");
		} catch (e) {
			if (current.current === client) {
				const msg = e instanceof ApiError ? e.message : "Connection failed.";
				clear(msg);
			}
		} finally {
			if (current.current === client) wait(false);
		}
	}
	const toggleRef = useRef<HTMLButtonElement>(null);
	function closeDrawer() {
		drawer(false);
		toggleRef.current?.focus();
	}
	const links = (
		<>
			<div className="brand">
				<Activity size={30} />
				<b>AutoHeal ML</b>
			</div>
			{pages.map(([group, id, name, Icon]) => (
				<div key={id}>
					{group && <div className="navgroup">{group}</div>}
					<NavLink
						aria-label={name}
						title={name}
						className={id === page ? "selected" : ""}
						to={"/" + id}
						onClick={() => {
							if (open) closeDrawer();
						}}
					>
						<Icon size={17} />
						<span>{name}</span>
					</NavLink>
				</div>
			))}
		</>
	);
	return (
		<div
			className={"shell " + (light ? "light " : "") + (collapsed ? "mini" : "")}
		>
			<aside>
				<nav aria-label="Console">{links}</nav>
			</aside>
			{open && (
				<dialog
					ref={(el) => {
						if (el && !el.open) el.showModal();
					}}
					aria-label="Navigation"
					className="drawer"
					onCancel={closeDrawer}
				>
					<button
						type="button"
						aria-label="Close menu"
						onClick={() => {
							if (open) closeDrawer();
						}}
					>
						<X />
					</button>
					{links}
				</dialog>
			)}
			<div className="content">
				<header>
					<button
						type="button"
						ref={toggleRef}
						aria-label="Toggle navigation"
						onClick={() =>
							window.innerWidth <= 980 ? drawer(true) : collapse(!collapsed)
						}
					>
						<PanelLeft size={18} />
					</button>
					<span className="crumb">Console　/　{title}</span>
					<div className="spacer" />
					<small className={session ? "good" : ""}>
						{session ? "● Connected · " + utc(session.at) : "○ Disconnected"}
					</small>
					{session && (
						<button
							type="button"
							disabled={busy}
							aria-label="Refresh backend"
							onClick={() => connect(session.client)}
						>
							<RefreshCw size={16} />
						</button>
					)}
					<button
						type="button"
						aria-pressed={light}
						aria-label="Switch theme"
						onClick={() => theme(!light)}
					>
						{light ? <Moon size={17} /> : <Sun size={17} />}
					</button>
					{session ? (
						<button type="button" onClick={() => clear()}>
							<LogOut size={15} /> Sign out
						</button>
					) : (
						<button
							type="button"
							className="primary"
							disabled={busy}
							onClick={() => dialog.current?.showModal()}
						>
							<Plug size={16} /> Connect
						</button>
					)}
				</header>
				<main>
					<div className="heading">
						<div>
							<h1>{page === "overview" ? "AutoHeal ML" : title}</h1>
							<small>{purpose[page]}</small>
						</div>
						<div className="row">
							<Badge
								value={
									page === "lab"
										? "Recorded evidence"
										: live
											? "Isolated demo"
											: source
												? "Recorded evidence"
												: "Offline"
								}
							/>
							{!restricted && page !== "lab" ? (
								<select
									aria-label="Scenario"
									value={source}
									disabled={busy}
									onChange={(e) => {
										tell("");
										select(e.target.value);
									}}
								>
									{!source && <option value="">Choose a workspace</option>}
									{session && (
										<option value="live">
											Backend ·{" "}
											{session.scenario?.scenario ?? "Prediction demo"}
										</option>
									)}
									{archive.map((x) => (
										<option key={x.scenario} value={x.scenario}>
											{x.scenario} ·{" "}
											{page === "replay"
												? "Recorded scenario"
												: descriptions[x.scenario][0]}
										</option>
									))}
								</select>
							) : page !== "lab" && live ? (
								<button
									type="button"
									onClick={() => {
										select("I");
										navigate("/overview");
									}}
								>
									View archive
								</button>
							) : null}
						</div>
					</div>
					{s && !restricted && page !== "lab" && page !== "replay" && (
						<div className="context">
							<span>{s.scenario}</span>
							<b>{descriptions[s.scenario][0]}</b>
							<small>{descriptions[s.scenario][1]}</small>
						</div>
					)}
					{error && <p role="alert">{error}</p>}
					{busy ? (
						<Loading />
					) : restricted && !live ? (
						<>
							<Guidance
								name={title}
								connected={!!session}
								act={() => {
									tell("");
									if (session) select("live");
									else dialog.current?.showModal();
								}}
							/>
							{page === "status" && <System client={null} />}
						</>
					) : !source && page !== "lab" ? (
						<p>Connect to FastAPI or choose a recorded simulation.</p>
					) : (
						<Boundary key={page + source + live?.at}>
							<View
								s={s}
								session={live}
								page={page}
								choose={(v) => {
									tell("");
									select(v);
									navigate("/overview");
								}}
							/>
						</Boundary>
					)}
					<footer>
						Isolated demonstration · Production unavailable · All costs are
						simulated INR
					</footer>
				</main>
			</div>
			<dialog
				onClose={(e) => e.currentTarget.querySelector("form")?.reset()}
				ref={dialog}
				aria-label="Local demonstration"
			>
				<form
					onSubmit={(e) => {
						e.preventDefault();
						const field = e.currentTarget.elements.namedItem(
							"token",
						) as HTMLInputElement;
						const token = field.value.trim();
						field.value = "";
						const client = new Client(token, () =>
							clear("Session expired or invalid. Reconnect."),
						);
						dialog.current?.close();
						connect(client);
					}}
				>
					<h2>Connect to FastAPI</h2>
					<p>
						Local demo only. The token stays in memory and clears on sign out or
						reload.
					</p>
					<label>
						Bearer token
						<input
							type="password"
							name="token"
							autoComplete="off"
							required
							maxLength={512}
						/>
					</label>
					<div className="row">
						<button className="primary" type="submit">
							Start session
						</button>
						<button type="button" onClick={() => dialog.current?.close()}>
							Cancel
						</button>
					</div>
				</form>
			</dialog>
		</div>
	);
}
