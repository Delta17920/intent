"use client";

import Link from "next/link";
import { Activity, ArrowDownRight, ArrowRight, ArrowUpRight, Box, Database, FlaskConical, Gauge, GitPullRequest, ListFilter, Menu, Radar, Search, Settings, X } from "lucide-react";
import { useState } from "react";
import { Inspector } from "./inspector";
import { pages, type Section } from "./sections";
import { count, delta, Empty, engine, External, Mark, ms, Panel, percent, Pending, type Product, useResource } from "./ui";

type Dataset = { source: string; license: string; locale: string; version: string; catalog_products: number; judgments: number; split_counts: Record<string, {queries: number; eligible_exact: number}> };
type NativeMetric = { metric_id: number; variants: Record<string, { n: number; sum: number }>; inference: Record<string, Record<string, unknown> | null> };
type NativeEnvelope = { results?: { as_of: string; last_error_at?: string; payload?: { metrics: NativeMetric[]; srm_p_value?: number } } };
type Environment = { environment: string; configured: boolean; warehouse?: string; id?: number; name?: string; status?: string; hypothesis?: string; url?: string; fetched_at?: string; metrics?: {metric: number; metric_name: string; aggregation: string}[]; allocation?: { rollout_percentage: number }; native_results?: { fetched_at: string; experiment_id: number; results: NativeEnvelope } };
type Health = { status: string; storage: string; dataset: Dataset; activity: {searches: number; mean_latency_ms?: number}; engine_version: string; flagsmith_project?: number; remote_storage: string; flagsmith: Environment[] };
type Run = { id: string; environment: string; split: string; status: string; sessions: number; seed: number; processed: number; completed: number; assigned: number; experiment_id: number; delivery: Record<string, number> };
type CoverageGroup = { locale: string; split: string; query_cases: number; exact_eligible_cases: number;
  lexical_v1_exact_top3_eligible?: number; hybrid_v2_exact_top3_eligible?: number; lexical_v1_ndcg?: number; hybrid_v2_ndcg?: number };
type CoverageSummary = { unique_query_ids: number; query_cases: number; published_judgments: number; ranker_executions: number;
  ids_in_both_published_splits: number; groups: CoverageGroup[] };
type Arm = { sessions: number; completed: number; exact_top3?: number; p95_latency_ms?: number; ndcg?: number; irrelevant_top1?: number };
type Cohort = { cohort: string; control: Arm; treatment: Arm; difference?: number; interval?: [number, number]; status: string };
type Guard = { name: string; passed: boolean; observed: number; unit: string };
type Finding = { id: number; query: string; direction: string; lexical_rank?: number; hybrid_rank?: number };
type RadarData = { run?: Run; overall?: Cohort; cohorts: Cohort[]; guardrails: Guard[]; examples: Finding[] };
type ReleasePrimary = { win_probability: number; relative_lift: number; credible_interval: [number, number]; rollout_win_probability: number };
type ReleaseData = { policy?: {variant: string; environment: string; enabled: boolean; segment?: string; beta_percentage?: number}; recommendation: string; reason: string; guardrails: Guard[]; reconciled: boolean; native: Environment; primary_evidence?: ReleasePrimary | null; history: {timestamp: string; action: string; reason: string; status: string}[] };

const groups = [
  {label: "Workspace", entries: [["dashboard", Gauge], ["inspector", Search], ["catalog", Box]]},
  {label: "Experimentation", entries: [["replay", Activity], ["experiments", FlaskConical], ["regressions", Radar], ["release", GitPullRequest]]},
  {label: "Resources", entries: [["architecture", ListFilter], ["settings", Settings]]},
] as const;

export function Console({ section, initialExample, initialRun }: { section: Section; initialExample: string; initialRun: string }) {
  const [menu, setMenu] = useState(false);
  return <div className="console">
    <aside className={`sidebar ${menu ? "expanded" : ""}`}>
      <div className="sidebar-head"><Mark light /><button className="icon-button" aria-label={menu ? "Close navigation" : "Open navigation"} aria-expanded={menu} onClick={() => setMenu(!menu)}>{menu ? <X /> : <Menu />}</button></div>
      <div className="workspace"><span className="workspace-icon"><Radar size={19} /></span><span><strong>Search workspace</strong><small>Amazon ESCI</small></span></div>
      <nav aria-label="Merchant console">{groups.map(group => <div key={group.label} className="nav-group"><p>{group.label}</p>{group.entries.map(([key, Icon]) => <Link key={key} href={`/${key}`} aria-current={section === key ? "page" : undefined}><Icon size={17} />{pages[key].title}</Link>)}</div>)}</nav>
      <Link className="sidebar-store" href="/store">Open storefront <ArrowUpRight size={16} /></Link>
    </aside>
    <div className="console-body"><header className="console-top"><div><span>INTENT</span><span>/</span><strong>{pages[section].title}</strong></div><span className="local"><span className="signal" /> Local workspace</span></header>
      <main className="console-main" id="main"><div className="section-heading"><h1>{pages[section].title}</h1><p>{pages[section].description}</p></div>
        {section === "dashboard" && <Dashboard />}
        {section === "inspector" && <Inspector initialExample={initialExample} initialRun={initialRun} />}
        {section === "replay" && <Replay />}
        {section === "experiments" && <Experiments />}
        {section === "regressions" && <RadarView />}
        {section === "release" && <Release />}
        {section === "catalog" && <MerchantCatalog />}
        {section === "architecture" && <Architecture />}
        {section === "settings" && <SettingsView />}
      </main>
    </div>
  </div>;
}

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="stat"><p>{label}</p><strong>{value}</strong><small>{note}</small></div>;
}

function Dashboard() {
  const h = useResource<Health>("health", 10000);
  const b = useResource<{runs: Run[]}>("replays", 5000);
  const radar = useResource<RadarData>("regressions", 10000);
  const release = useResource<ReleaseData>("release", 10000);
  const d = h?.data;
  if (!d) return <Pending error={h?.error} />;
  const final = d.flagsmith.find(item => item.environment === "experiment");
  const evidence = radar?.data?.overall;
  return <div className="stack">
    <div className="stat-grid"><Stat label="Catalog products" value={count(d.dataset.catalog_products)} note="Amazon ESCI · US catalog" /><Stat label="Store searches" value={count(d.activity.searches)} note={d.activity.searches ? `Mean ranking ${ms(d.activity.mean_latency_ms)}` : "Live storefront activity"} /><Stat label="Replay runs" value={count(b?.data?.runs.length)} note="Development and held-out history" /><Stat label="Flagsmith top-three lift" value={delta(evidence?.difference)} note={radar?.data?.run ? `${count(radar.data.run.sessions)} randomized sessions` : "Held-out experiment"} /></div>
    <FullDatasetCoverage overview />
    <div className="columns"><Panel title="Experiment state" action={<Link className="text-link" href="/experiments">Native results <ArrowRight size={16} /></Link>}><dl className="facts"><div><dt>Final experiment</dt><dd>{final?.name ?? "Awaiting configuration"}</dd></div><div><dt>Native status</dt><dd>{final?.status ?? "Unavailable"}</dd></div><div><dt>Assignment scope</dt><dd>INTENT Experiment</dd></div><div><dt>Supabase benchmark mirror</dt><dd>{d.remote_storage === "verified" ? <span className="positive">Verified</span> : "Unverified"}</dd></div><div><dt>Application</dt><dd>{d.status}</dd></div></dl></Panel>
    <Panel title="Release evidence" action={<Link className="text-link" href="/release">Review release <ArrowRight size={16} /></Link>}><dl className="facts"><div><dt>Stable policy</dt><dd>{release?.data?.policy ? engine(release.data.policy.variant) : "Flagsmith policy verification pending"}</dd></div><div><dt>Recommendation</dt><dd>{release?.data?.recommendation ?? "Awaiting evidence"}</dd></div><div><dt>Latest decision</dt><dd>{release?.data?.history[0]?.action ?? "No rollout recorded"}</dd></div><div><dt>Cohorts flagged</dt><dd>{radar?.data?.run ? radar.data.cohorts.filter(item => item.status === "Potential regression").length : "Awaiting held-out run"}</dd></div></dl></Panel></div>
    <Panel title="Recent replay runs" action={<Link className="text-link" href="/replay">Replay studio <ArrowRight size={16} /></Link>}>{b?.data?.runs.length ? <RunTable runs={b.data.runs.slice(0, 5)} /> : <Empty title="No replay history yet">A completed replay records assignments, ranking outcomes, and delivery receipts.</Empty>}</Panel>
  </div>;
}

function RunTable({ runs }: { runs: Run[] }) {
  return <div className="table-wrap"><table><thead><tr><th>Run / experiment</th><th>Status</th><th>Processed</th><th>Assigned</th><th>Completed</th><th>Delivered</th><th>Export</th></tr></thead><tbody>{runs.map(run => <tr key={run.id}>
    <td><strong>{run.split === "test" ? "Held-out replay" : "Development replay"}</strong><small>#{run.experiment_id} · {run.id.slice(0, 8)}</small></td><td>{run.status}</td><td>{count(run.processed)} / {count(run.sessions)}</td><td>{count(run.assigned)}</td><td>{count(run.completed)}</td><td>{count(run.delivery.delivered)}</td><td><div className="inline"><a className="text-link" href={`/api/intent/replays/${run.id}/export?format=csv`}>CSV</a><a className="text-link" href={`/api/intent/replays/${run.id}/export`}>JSON</a></div></td>
  </tr>)}</tbody></table></div>;
}

function Replay() {
  const h = useResource<Health>("health");
  const r = useResource<{runs: Run[]}>("replays", 3000);
  const run = r?.data?.runs[0];
  const a = useResource<{overall: Cohort}>(run ? `replays/${run.id}/analytics` : null, 6000);
  return <div className="stack"><div className="stat-grid"><Stat label="Eligible training queries" value={count(h?.data?.dataset.split_counts.train.eligible_exact)} note="Tuning and development smoke" /><Stat label="Eligible held-out queries" value={count(h?.data?.dataset.split_counts.test.eligible_exact)} note="Unique US exact-eligible queries" /><Stat label="Frozen run plan" value={count(8000)} note="Requested sessions · seed 42" /><Stat label="Latest run processed" value={count(run?.processed)} note={run ? `${run.completed} completed · ${run.processed - run.completed} failures` : "No sessions yet"} /></div>
    <Panel title="Replay checkpoints">{r?.data ? r.data.runs.length ? <RunTable runs={r.data.runs} /> : <Empty title="No replay submitted">Start with the development smoke, then reconcile the native exposure and conversion counts.</Empty> : <Pending error={r?.error} />}</Panel>
    <div id="full-esci-audit"><FullDatasetCoverage /></div>
    {run && <div className="columns"><Panel title="Measured primary outcomes"><dl className="facts"><div><dt>Lexical V1</dt><dd>{percent(a?.data?.overall.control.exact_top3)} · {count(a?.data?.overall.control.sessions)} assigned</dd></div><div><dt>Hybrid V2</dt><dd>{percent(a?.data?.overall.treatment.exact_top3)} · {count(a?.data?.overall.treatment.sessions)} assigned</dd></div></dl></Panel><Panel title="Event delivery"><dl className="facts">{Object.entries(run.delivery).map(([state, number]) => <div key={state}><dt>{state}</dt><dd>{count(number)}</dd></div>)}</dl></Panel></div>}
    <Panel title="PowerShell runner"><div className="panel-content"><p>Use the authorized local runner from the INTENT project directory. A held-out run requires verified native Development results.</p><pre>{".\\.venv\\Scripts\\python.exe -m backend.benchmark.run --environment development --sessions 24\n.\\.venv\\Scripts\\python.exe -m backend.benchmark.run --environment experiment --sessions 8000 --seed 42"}</pre></div></Panel>
  </div>;
}

function FullDatasetCoverage({ overview = false }: { overview?: boolean }) {
  const result = useResource<{summary: CoverageSummary | null}>("coverage");
  const summary = result?.data?.summary;
  const locales: Record<string, string> = { us: "US", es: "Spain", jp: "Japan", all: "All locales" };
  const test = summary?.groups.find(group => group.locale === "all" && group.split === "test");
  const topThree = [percent(test?.lexical_v1_exact_top3_eligible, 2), percent(test?.hybrid_v2_exact_top3_eligible, 2)];
  return <Panel title="Full ESCI offline audit" action={overview ? <Link className="text-link" href="/replay#full-esci-audit">Breakdown and exports <ArrowRight size={16} /></Link> : summary && <div className="inline">
    <Link className="text-link" href="/api/intent/coverage/export?format=csv" prefetch={false} download>Query CSV</Link>
    <Link className="text-link" href="/api/intent/coverage/export" prefetch={false} download>Summary JSON</Link>
  </div>}>
    {!result?.data ? <Pending error={result?.error} /> : !summary ? <Empty title="Full audit results pending">Run the paired audit to evaluate both frozen rankers on the published ESCI release.</Empty> : overview ? <>
      <div className="stat-grid coverage-stats">
        <Stat label="Distinct query IDs" value={count(summary.unique_query_ids)} note="US, Spain and Japan" />
        <Stat label="Published test cases" value={count(test?.query_cases)} note="Across all three locales" />
        <Stat label="Ranking executions" value={count(summary.ranker_executions)} note="Both rankers ran on each case" />
        <Stat label="Product judgments" value={count(summary.published_judgments)} note="Published ESCI ground truth" />
      </div>
      {test && <div className="panel-content coverage-summary"><p><strong>Exact in top three on the test split</strong> · Lexical V1 {topThree[0]} → Hybrid V2 {topThree[1]}</p><p>Paired offline results are served from the local audit files.</p></div>}
    </> : <>
      <div className="panel-content"><p><strong>{count(summary.unique_query_ids)} query IDs</strong> across {count(summary.published_judgments)} published judgments. Both rankers scored each case, for {count(summary.ranker_executions)} ranking executions.</p><p>This is a paired offline audit. The replay table above shows the randomized Flagsmith runs.</p></div>
      <div className="table-wrap"><table><thead><tr><th>Locale</th><th>Published split</th><th>Queries</th><th>Exact in top three</th><th>nDCG at ten</th></tr></thead>
        <tbody>{summary.groups.filter(group => group.split !== "all").map(group => <tr key={`${group.locale}-${group.split}`}>
          <td>{locales[group.locale] ?? group.locale}</td><td>{group.split === "test" ? "Test" : "Train"}</td><td>{count(group.query_cases)}</td>
          <td>{percent(group.lexical_v1_exact_top3_eligible, 2)} → {percent(group.hybrid_v2_exact_top3_eligible, 2)}</td>
          <td>{group.lexical_v1_ndcg?.toFixed(4)} → {group.hybrid_v2_ndcg?.toFixed(4)}</td>
        </tr>)}</tbody>
      </table></div>
      <div className="panel-content"><p>Scores are shown as Lexical V1 → Hybrid V2. Top-three rates use queries with an exact candidate. The publisher lists {count(summary.ids_in_both_published_splits)} query ID in both splits, so the audit records {count(summary.query_cases)} split-level cases.</p></div>
    </>}
  </Panel>;
}

function Experiments() {
  const r = useResource<{environments: Environment[]}>("experiments", 6000);
  const review = useResource<ReleaseData>("release", 8000);
  if (!r?.data) return <Pending error={r?.error} />;
  return <div className="stack">
    {review?.data?.primary_evidence && <ReleaseEvidence data={review.data} />}
    {[...r.data.environments].reverse().map(env => <Panel key={env.environment} title={env.name || `INTENT ${env.environment}`} action={env.url ? <External href={env.url}>Open in Flagsmith</External> : undefined}>
    <div className="panel-content"><p>{env.environment === "development" ? "Training queries verify Flagsmith assignment, event delivery and metric reconciliation." : env.hypothesis ?? "The native setup snapshot is unavailable."}</p></div><dl className="facts"><div><dt>Status</dt><dd>{env.status ?? "Awaiting verification"}</dd></div><div><dt>Managed warehouse</dt><dd>{env.warehouse ?? "Awaiting snapshot"}</dd></div><div><dt>Planned allocation</dt><dd>{env.allocation ? `${env.allocation.rollout_percentage}% enrolled · 50/50 split` : "Awaiting snapshot"}</dd></div><div><dt>Variants</dt><dd>Lexical V1 · Hybrid V2</dd></div></dl>
    {env.native_results?.results.results?.payload ? <NativeResults result={env.native_results} metrics={env.metrics ?? []} showInference={env.environment === "development" || !review?.data?.primary_evidence} /> : <Empty title="Native results pending">Flagsmith needs processed exposure and outcome events before it can calculate native results.</Empty>}
  </Panel>)}</div>;
}

function NativeResults({ result, metrics, showInference }: { result: NonNullable<Environment["native_results"]>; metrics: NonNullable<Environment["metrics"]>; showInference: boolean }) {
  const analysis = result.results.results;
  if (!analysis?.payload) return null;
  const primary = analysis.payload.metrics.find(row => metrics.find(metric => metric.metric === row.metric_id)?.metric_name === "Exact product in top three");
  const keys = ["control", "hybrid_v2"];
  const inference = primary?.inference.hybrid_v2;
  return <>
    <div className="table-wrap"><table><thead><tr><th>Native metric</th><th>Lexical V1</th><th>Hybrid V2</th></tr></thead><tbody>{analysis.payload.metrics.map(row => {
      const label = metrics.find(metric => metric.metric === row.metric_id);
      return <tr key={row.metric_id}><td><strong>{label?.metric_name ?? `Metric ${row.metric_id}`}</strong></td>{keys.map(key => {
        const cell = row.variants[key];
        const average = cell?.n ? cell.sum / cell.n : null;
        return <td key={key}>{label?.aggregation === "occurrence" ? percent(average, 2) : label?.metric_name === "Ranking latency" ? ms(average) : average?.toFixed(3) ?? "—"}<small>{count(cell?.n)} exposures</small></td>;
      })}</tr>;
    })}</tbody></table></div>
    {showInference && (inference ? <dl className="facts"><div><dt>Hybrid chance to beat control</dt><dd>{percent(Number(inference.chance_to_win))}</dd></div><div><dt>Relative lift</dt><dd>{percent(Number(inference.lift), 2)}</dd></div><div><dt>95% credible interval on relative lift</dt><dd>{percent(Number(inference.ci_low), 2)} to {percent(Number(inference.ci_high), 2)}</dd></div></dl> : <div className="panel-content"><p>Flagsmith has too few observations to estimate uncertainty for this sample.</p></div>)}
    <details className="native-details"><summary>Native analysis response <time dateTime={analysis.as_of}>{new Date(analysis.as_of).toLocaleString()}</time></summary><pre>{JSON.stringify(result.results, null, 2)}</pre></details>
  </>;
}

function Guardrails({ items }: { items: Guard[] }) {
  return items.length ? <dl className="facts">{items.map(item => <div key={item.name}><dt>{item.name}</dt><dd><span className={item.passed ? "positive" : "negative"}>{item.passed ? "Pass" : "Breach"}</span> · {item.unit === "pp" ? delta(item.observed) : ms(item.observed)}</dd></div>)}</dl> : <Empty title="Guardrails awaiting data">Ranking latency and irrelevant first results require complete observations in both arms.</Empty>;
}

function RadarView() {
  const r = useResource<RadarData>("regressions", 8000);
  const data = r?.data;
  if (!data) return <Pending error={r?.error} />;
  const scale = Math.max(.04, ...data.cohorts.flatMap(item => item.interval?.map(Math.abs) ?? []));
  return <div className="stack">
    <div className="stat-grid"><Stat label="Exact in top three" value={delta(data.overall?.difference)} note="Hybrid V2 minus Lexical V1" /><Stat label="Lexical V1" value={percent(data.overall?.control.exact_top3)} note={`${count(data.overall?.control.sessions)} assigned`} /><Stat label="Hybrid V2" value={percent(data.overall?.treatment.exact_top3)} note={`${count(data.overall?.treatment.sessions)} assigned`} /><Stat label="Cohort alerts" value={data.run ? count(data.cohorts.filter(item => item.status === "Potential regression").length) : "—"} note="Exploratory 95% intervals" /></div>
    <Panel title="Exact-match change by query cohort">{data.cohorts.length ? <div className="table-wrap"><table className="radar-table"><thead><tr><th>Cohort</th><th>Control / hybrid</th><th>Difference and 95% interval</th><th>Signal</th></tr></thead><tbody>{data.cohorts.map(item => <tr key={item.cohort}><td><strong>{item.cohort}</strong></td><td>{count(item.control.sessions)} / {count(item.treatment.sessions)}</td><td><div className="cohort-effect"><div className="effect-chart" aria-label={item.interval ? `${delta(item.interval[0])} to ${delta(item.interval[1])}` : "Interval unavailable"}>{item.interval && item.difference != null && <><span className="interval" style={{left: `${50 + item.interval[0] * 45 / scale}%`, width: `${(item.interval[1] - item.interval[0]) * 45 / scale}%`}} /><span className={`effect-dot ${item.difference < 0 ? "negative" : "positive"}`} style={{left: `${50 + item.difference * 45 / scale}%`}} /></>}</div><span className="mono">{delta(item.difference)}</span></div></td><td className={item.status === "Improvement" ? "positive" : item.status === "Potential regression" ? "negative" : "muted"}>{item.status}</td></tr>)}</tbody></table></div> : <Empty title="Awaiting held-out evidence">Once the frozen replay completes, the radar shows changes, sample sizes, and uncertainty for each query cohort.</Empty>}</Panel>
    <div className="columns"><Panel title="Paired examples">{data.examples.length ? <ul className="findings">{data.examples.map(item => <li key={item.id}><Link href={`/inspector?example=${item.id}&run=${data.run?.id}`}>{item.direction === "Regression" ? <ArrowDownRight className="negative" size={18} /> : <ArrowUpRight className="positive" size={18} />}<span><strong>{item.query}</strong><small>{item.direction} · Exact rank {item.lexical_rank ?? "—"} → {item.hybrid_rank ?? "—"}</small></span><ArrowRight size={16} /></Link></li>)}</ul> : <Empty title="No paired findings published">Query examples appear after the held-out run finishes and diagnostic extraction completes.</Empty>}</Panel><Panel title="Release guardrails"><Guardrails items={data.guardrails} /></Panel></div>
  </div>;
}

function ReleaseEvidence({ data }: { data: ReleaseData }) {
  const primary = data.primary_evidence;
  return <section className="decision" aria-label="INTENT release recommendation">
    <div className="decision-copy">
      <p className="decision-label">INTENT release recommendation</p>
      <h2>{data.recommendation}</h2>
      <p>{data.reason}</p>
    </div>
    {primary && <div className="decision-analysis">
      <dl className="decision-probability">
        <div><dt>Hybrid chance to beat control</dt><dd>{percent(primary.win_probability)}</dd></div>
        <div><dt>Global rollout threshold</dt><dd>{percent(primary.rollout_win_probability, 0)}</dd></div>
      </dl>
      <LiftInterval primary={primary} />
    </div>}
  </section>;
}

function LiftInterval({ primary }: { primary: ReleasePrimary }) {
  const [low, high] = primary.credible_interval;
  const width = Math.max(.02, Math.abs(low), Math.abs(high), Math.abs(primary.relative_lift)) * 1.12;
  const position = (value: number) => 50 + (value / width) * 50;
  const format = (value: number) => `${value > 0 ? "+" : ""}${percent(value, 2)}`;
  return <figure className="lift-interval">
    <figcaption><strong>95% credible interval on relative lift</strong><span>{format(low)} to {format(high)}</span></figcaption>
    <div className="lift-track" role="img" aria-label={`Hybrid relative lift ${format(primary.relative_lift)}, 95% credible interval ${format(low)} to ${format(high)}`}>
      <span className="lift-range" style={{ left: `${position(low)}%`, width: `${position(high) - position(low)}%` }} />
      <span className="lift-point" style={{ left: `${position(primary.relative_lift)}%` }} />
    </div>
    <div className="lift-ticks" aria-hidden="true"><span>Lower relevance</span><span>0%</span><span>Higher relevance</span></div>
    <p className="lift-point-value">Estimated relative lift {format(primary.relative_lift)}</p>
  </figure>;
}

function Release() {
  const r = useResource<ReleaseData>("release", 8000);
  const data = r?.data;
  if (!data) return <Pending error={r?.error} />;
  return <div className="stack"><ReleaseEvidence data={data} />
    <div className="columns"><Panel title="Stable and targeted policy"><dl className="facts"><div><dt>Stable baseline</dt><dd>{data.policy ? engine(data.policy.variant) : "Awaiting Flagsmith policy verification"}</dd></div><div><dt>Live Development storefront</dt><dd>{data.policy?.enabled ? "Scoped storefront policy" : "Development experiment assignment"}</dd></div><div><dt>Targeted merchant pilot</dt><dd>{data.policy?.enabled && data.policy.beta_percentage ? `${data.policy.beta_percentage}% beta allocation` : "Requires explicit approval"}</dd></div><div><dt>Native evidence</dt><dd>{data.native.url ? <External href={data.native.url}>Flagsmith analysis</External> : "Awaiting setup"}</dd></div></dl></Panel><Panel title="Guardrails"><Guardrails items={data.guardrails} /></Panel></div>
    <Panel title="Approval and rollback"><div className="panel-content"><p>Preview the existing and proposed policy. Apply, conclude or roll back from the local Flagsmith CLI after reviewing the evidence.</p><pre>{".\\scripts\\rollout_flagsmith.ps1 -Action Preview\n.\\scripts\\rollout_flagsmith.ps1 -Action Pilot -Percentage 10 -Approve -Reason 'Approved Development-only pilot'\n.\\scripts\\rollout_flagsmith.ps1 -Action Rollback -Approve -Reason 'Return to the previous Development policy'"}</pre></div></Panel>
    <Panel title="Rollout history">{data.history.length ? <dl className="facts">{data.history.map(item => <div key={item.timestamp}><dt>{item.action} · {item.status}</dt><dd>{item.reason}</dd></div>)}</dl> : <Empty title="No rollout decisions recorded">Approval and rollback actions are recorded when Flagsmith confirms them.</Empty>}</Panel>
  </div>;
}

function MerchantCatalog() {
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState("");
  const [uploading, setUploading] = useState(false);
  const r = useResource<{items: Product[]; imports: {id: string; records: number; created_at: string}[]}>(`catalog?q=${encodeURIComponent(query)}&offset=${offset}&revision=${revision}`);
  return <div className="stack"><form className="query-form" onSubmit={event => {event.preventDefault(); setOffset(0); setQuery(draft);}}><Search size={20} /><input value={draft} onChange={event => setDraft(event.target.value)} placeholder="Search titles, brands and product terms" maxLength={180} aria-label="Search merchant catalog" /><button className="button primary">Search catalog</button></form>
    <Panel title="Products">{!r?.data ? <Pending error={r?.error} /> : !r.data.items.length ? <Empty title="No matching products">Try a shorter title or product term.</Empty> : <div className="table-wrap"><table><thead><tr><th>Product</th><th>Brand</th><th>Source</th><th>Color</th></tr></thead><tbody>{r.data.items.map(item => <tr key={item.product_id}><td><strong>{item.title}</strong><small>{item.product_id}</small></td><td>{item.brand || "—"}</td><td>{item.source}</td><td>{item.color || "—"}</td></tr>)}</tbody></table></div>}{!query && <div className="pagination"><button className="button outline" disabled={offset === 0} onClick={() => setOffset(offset - 12)}>Previous</button><span>Page {offset / 12 + 1}</span><button className="button outline" disabled={!r?.data?.items.length || offset >= 99984} onClick={() => setOffset(offset + 12)}>Next</button></div>}</Panel>
    <div className="columns"><Panel title="Import merchant products"><div className="panel-content"><p>Use a UTF-8 CSV with <code>product_id</code> and <code>title</code>. Optional fields include brand, description, bullets and color.</p>
      <form className="import-form" onSubmit={async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = new FormData(form);
        const file = values.get("file");
        if (!(file instanceof File) || !file.size || file.size > 1048576) { setNotice("Choose a CSV file of at most 1 MB."); return; }
        setUploading(true);
        setNotice("");
        try {
          const response = await fetch("/api/intent/catalog/import", { method: "POST", body: file, headers: { authorization: `Bearer ${values.get("token")}` } });
          const data = await response.json();
          if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Import failed.");
          setNotice(`Imported ${count(data.records)} products. The merchant index is up to date.`);
          setRevision(revision + 1);
          form.reset();
        } catch (error) { setNotice(error instanceof Error ? error.message : "Import failed."); }
        finally { setUploading(false); }
      }}><label>Catalog CSV <input name="file" type="file" accept=".csv,text/csv" required /></label><label>Local administrator token <input name="token" type="password" autoComplete="off" required /></label><button className="button primary" disabled={uploading}>{uploading ? "Importing…" : "Import products"}</button><p role="status">{notice}</p></form>
      <pre>{".\\scripts\\import_catalog.ps1 -Path .\\products.csv"}</pre></div></Panel><Panel title="Import history">{r?.data?.imports.length ? <dl className="facts">{r.data.imports.map(item => <div key={item.id}><dt>{item.created_at}</dt><dd>{count(item.records)} products</dd></div>)}</dl> : <Empty title="No merchant imports yet">The workspace currently uses the source ESCI catalog.</Empty>}</Panel></div>
  </div>;
}

function Architecture() {
  return <div className="stack"><Panel title="From input to evidence"><ol className="architecture-flow"><li><Search /><strong>Shopping query</strong><span>US ESCI query</span></li><li><FlaskConical /><strong>Flagsmith</strong><span>Authoritative assignment</span></li><li><ListFilter /><strong>Ranker</strong><span>Identical candidate inputs</span></li><li><Database /><strong>Judgment + ledger</strong><span>Ground truth and receipts</span></li><li><Radar /><strong>Radar</strong><span>Guardrails and review</span></li></ol></Panel>
    <div className="columns"><Panel title="Data and rankers"><div className="panel-content prose"><p>Amazon ESCI supplies query–product pairs labeled Exact, Substitute, Complement, or Irrelevant. INTENT deduplicates the official ranking split within the US locale and uses its training partition to choose ranker weights.</p><p>Lexical V1 uses a field-weighted BM25 score with a phrase boost. Hybrid V2 adds character trigrams, token similarity and interpretable brand, model, specification, and accessory signals.</p><External href="https://github.com/amazon-science/esci-data">Amazon ESCI repository</External></div></Panel><Panel title="Metrics and uncertainty"><div className="panel-content prose"><p>Primary success is an Exact product in the top three. nDCG@10, exact top one, reciprocal rank, irrelevant first result, and ranking latency explain trade-offs.</p><p>Flagsmith supplies native experiment estimates. INTENT uses exploratory 95% Newcombe intervals for comparisons by query cohort. Small samples and the multiple-cohort analysis limit conclusions.</p><External href="https://docs.flagsmith.com/experimentation/statistics-glossary">Flagsmith statistics</External></div></Panel></div>
    <Panel title="Privacy and interpretation"><div className="panel-content prose"><p>Replay identities and query fingerprints are derived from a run. Flagsmith receives exposure and measured event data. Catalog listing fields, query text, and detailed diagnostics stay in the local workspace. Live store activity is recorded independently.</p><p>Historical candidate-set ranking measures product relevance. It does not measure actual shopper conversion, broad catalog retrieval recall, or future traffic mix.</p></div></Panel>
  </div>;
}

function SettingsView() {
  const r = useResource<Health>("health", 10000);
  const h = r?.data;
  return h ? <div className="stack"><div className="columns"><Panel title="Providers"><dl className="facts"><div><dt>Local ledger</dt><dd>{h.storage}</dd></div><div><dt>Supabase Cloud</dt><dd>{h.remote_storage}</dd></div><div><dt>Flagsmith project</dt><dd>{h.flagsmith_project ?? "Missing"}</dd></div>{h.flagsmith.map(item => <div key={item.environment}><dt>INTENT {item.environment}</dt><dd>{item.configured ? "SDK configuration present" : "SDK configuration missing"}</dd></div>)}</dl></Panel><Panel title="Dataset"><dl className="facts"><div><dt>Source</dt><dd>{h.dataset.source}</dd></div><div><dt>License</dt><dd>{h.dataset.license}</dd></div><div><dt>Judgments indexed</dt><dd>{count(h.dataset.judgments)}</dd></div><div><dt>Dataset fingerprint</dt><dd className="mono">{h.dataset.version.slice(0, 16)}…</dd></div><div><dt>Ranker version</dt><dd className="mono">{h.engine_version}</dd></div></dl></Panel></div><Panel title="Data export"><div className="panel-content"><Link href="/replay" className="text-link">Download replay JSON and CSV <ArrowRight size={16} /></Link></div></Panel></div> : <Pending error={r?.error} />;
}
