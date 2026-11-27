import { copyFile, mkdir, readFile, writeFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const dist = new URL("./dist/", import.meta.url);
const evidence = ["native-results.json", "full-esci-summary.json", "release-review.json"];
const [native, offline, review] = await Promise.all(evidence.map(async (file) =>
  JSON.parse(await readFile(new URL(`docs/evidence/${file}`, root), "utf8"))
));
const heldOut = native.experiments.find((experiment) => experiment.experiment_id === review.experiment_id);
const smoke = native.experiments.find((experiment) => experiment.environment === "development");
const primary = heldOut?.metrics.find((metric) => metric.name === native.primary_metric);
const inference = primary?.inference.hybrid_v2;
if (!inference || heldOut.as_of !== review.native_as_of) {
  throw new Error("The release review must match the reconciled native snapshot.");
}

const repository = "https://github.com/Delta17920/intent";
const docs = `${repository}/blob/main/docs`;
const lexical = heldOut.reconciled_primary_counts.lexical_v1;
const hybrid = heldOut.reconciled_primary_counts.hybrid_v2;
const lexicalRate = lexical.conversions / lexical.exposures;
const hybridRate = hybrid.conversions / hybrid.exposures;
const sessions = lexical.exposures + hybrid.exposures;
const date = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "long", timeZone: "Asia/Kolkata",
}).format(new Date(heldOut.as_of));
const metricNotes = {
  "Exact product in top three": "An Exact product in the first three results.",
  "nDCG at ten": "Graded relevance in the first ten positions, weighted toward earlier results.",
  "Irrelevant first result": "An Irrelevant product at rank one.",
  "Exact first result": "An Exact product at rank one.",
  "Ranking latency": "Mean elapsed time inside the ranker.",
  "Exact reciprocal rank": "Average inverse position of the first Exact result.",
  "Search failure": "An exposed query that did not complete ranking and evaluation.",
};
const count = (value) => value.toLocaleString("en-US");
const percent = (value, digits = 2) => `${(100 * value).toFixed(digits)}%`;
const signed = (value) => `${value < 0 ? "−" : "+"}${Math.abs(value).toFixed(2)}`;
const points = (value) => `${signed(value * 100)} pp`;
const escape = (value) => String(value).replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[character]));
const lift = `${inference.lift >= 0 ? "+" : "−"}${percent(Math.abs(inference.lift), 3)}`;
const interval = `${signed(inference.ci_low * 100)}% to ${signed(inference.ci_high * 100)}%`;

function intervalChart() {
  const limit = Math.max(2, Math.ceil(Math.max(Math.abs(inference.ci_low), Math.abs(inference.ci_high)) * 100));
  const x = (value) => 240 + value / limit * 190;
  const low = x(inference.ci_low * 100);
  const high = x(inference.ci_high * 100);
  const mid = x(inference.lift * 100);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 146" role="img" aria-labelledby="title desc" font-family="system-ui, sans-serif">
  <title id="title">Flagsmith estimate of Hybrid V2 relative lift</title>
  <desc id="desc">Relative lift ${lift}. The 95% credible interval runs from ${interval}.</desc>
  <rect width="480" height="146" rx="8" fill="#edf3ef"/>
  <line x1="50" y1="95" x2="430" y2="95" stroke="#a7b6b1"/>
  <line x1="240" y1="29" x2="240" y2="100" stroke="#5f736d" stroke-dasharray="4 5"/>
  <line x1="${low}" y1="60" x2="${high}" y2="60" stroke="#14735f" stroke-width="5" stroke-linecap="round"/>
  <path d="M${low} 51v18 M${high} 51v18" fill="none" stroke="#14735f" stroke-width="2"/>
  <circle cx="${mid}" cy="60" r="7" fill="#14735f" stroke="#fff" stroke-width="2"/>
  <g fill="#3e554e" font-size="15" text-anchor="middle">
    <text x="50" y="121">−${limit}%</text><text x="240" y="121">0%</text><text x="430" y="121">+${limit}%</text>
  </g>
</svg>`;
}

function metricValue(metric, arm) {
  const { n, sum } = metric.arms[arm];
  if (!n) return "—";
  if (metric.aggregation === "occurrence") return percent(sum / n);
  if (metric.name === "Ranking latency") return `${(sum / n).toFixed(2)} ms`;
  return (sum / n).toFixed(4);
}

function table(caption, rows, finalColumn) {
  return `<table><caption>${caption}</caption>
    <thead><tr><th scope="col">Measure</th><th scope="col">Lexical V1</th><th scope="col">Hybrid V2</th><th scope="col">${finalColumn}</th></tr></thead>
    <tbody>${rows.map(([label, a, b, detail]) => `<tr><th scope="row">${label}</th><td>${a}</td><td>${b}</td><td>${detail}</td></tr>`).join("")}</tbody></table>`;
}

const metricRows = heldOut.metrics.map((metric) => [
  `${escape(metric.name)}<small>${metricNotes[metric.name] ?? ""}</small>`,
  metricValue(metric, "control"),
  metricValue(metric, "hybrid_v2"),
  metric.desired_direction === "increase" ? "Higher" : "Lower",
]);
metricRows.push([
  "p95 ranking latency<small>95th percentile from the local replay ledger.</small>",
  `${review.p95_ranking_ms.lexical_v1.toFixed(2)} ms`,
  `${review.p95_ranking_ms.hybrid_v2.toFixed(2)} ms`,
  "Lower",
]);
const locales = { all: "All locales", us: "United States", es: "Spain", jp: "Japan" };
const auditRows = Object.entries(locales).map(([locale, name]) => {
  const group = offline.groups.find((row) => row.locale === locale && row.split === "test");
  return [
    `${name}<small>${count(group.query_cases)} published test cases</small>`,
    percent(group.lexical_v1_exact_top3_eligible),
    percent(group.hybrid_v2_exact_top3_eligible),
    points(group.hybrid_v2_exact_top3_eligible - group.lexical_v1_exact_top3_eligible),
  ];
});
const testAudit = offline.groups.find((row) => row.locale === "all" && row.split === "test");
const cohortRows = review.cohorts.map((cohort) => [
  `${escape(cohort.name)}<small>${escape(cohort.status)}</small>`,
  `${cohort.lexical_top3 === null ? "—" : percent(cohort.lexical_top3)}<small>n = ${count(cohort.lexical_n)}</small>`,
  `${cohort.hybrid_top3 === null ? "—" : percent(cohort.hybrid_top3)}<small>n = ${count(cohort.hybrid_n)}</small>`,
  cohort.interval
    ? `${points(cohort.hybrid_top3 - cohort.lexical_top3)}<small>95% CI ${signed(cohort.interval[0] * 100)} to ${signed(cohort.interval[1] * 100)} pp</small>`
    : "—",
]);
const smokeSessions = Object.values(smoke.reconciled_primary_counts).reduce((total, arm) => total + arm.exposures, 0);
const guardrails = review.guardrails.map(({ name, passed, observed, unit }) => {
  const change = unit === "pp" ? points(observed) : `${signed(observed)} ms`;
  return `<li>${escape(name)} <strong>${passed ? "Passed" : "Failed"}</strong><small>Hybrid change ${change}</small></li>`;
}).join("");
const examples = review.examples.map((item) => `<article>
  <p class="label">${escape(item.cohort)} · Paired diagnostic</p><h3>“${escape(item.query)}”</h3>
  <p>First Exact result: rank ${item.lexical_rank} with Lexical V1, rank ${item.hybrid_rank} with Hybrid V2.</p>
</article>`).join("");

const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="INTENT’s held-out Flagsmith search experiment, cohort results and full Amazon ESCI audit.">
  <title>INTENT · Search experiment results</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <a class="skip" href="#main">Skip to results</a>
  <header class="top"><div class="wrap top-inner">
    <a href="./" class="brand">INTENT <span>Search release intelligence</span></a>
    <nav aria-label="Results navigation"><a href="#flagsmith">Flagsmith</a><a href="#radar">Regression radar</a><a href="#audit">ESCI audit</a><a href="${repository}">GitHub ↗</a></nav>
  </div></header>
  <main id="main" class="wrap">
    <section class="intro" aria-labelledby="page-title">
      <p class="label">Toggle Wars · Track 1 · Test Something Real</p>
      <h1 id="page-title">Search experiment results</h1>
      <p>Two rankers were tested on historical Amazon shopping queries with independent relevance judgments.</p>
      <p class="snapshot">Recorded <time datetime="${heldOut.as_of}">${date}</time> · Read-only snapshot</p>
    </section>
    <section class="decision" aria-labelledby="decision-title">
      <div>
        <p class="label">INTENT release decision</p>
        <h2 id="decision-title">${escape(review.recommendation)}</h2>
        <p>Hybrid V2 led by ${points(hybridRate - lexicalRate)} on the primary metric. Its ${percent(inference.chance_to_win, 1)} win probability fell below INTENT’s ${percent(review.rollout_win_probability, 0)} threshold, and the credible interval crossed zero.</p>
        <a href="${docs}/RELEASE_POLICY.md">Release policy ↗</a>
      </div>
      <figure>
        <img src="native-lift.svg" width="480" height="146" alt="A point estimate near zero and a horizontal interval spanning both sides of zero.">
        <figcaption>Flagsmith relative lift ${lift} · 95% credible interval ${interval}</figcaption>
      </figure>
    </section>
    <section id="flagsmith" aria-labelledby="flagsmith-title">
      <div class="section-heading">
        <div><p class="label">Flagsmith · Experiment #${heldOut.experiment_id}</p><h2 id="flagsmith-title">Held-out search ranking</h2></div>
        <a href="flagsmith-held-out.png">Original Flagsmith screenshot ↗</a>
      </div>
      <p>Flagsmith enrolled all ${count(sessions)} replay identities with a planned 50/50 split. Each identity ranked a US test query with at least one Exact candidate. The replay completed and reconciled while Flagsmith recorded the experiment as ${escape(heldOut.status)}.</p>
      <dl class="stats">
        <div><dt>Historical queries</dt><dd>${count(sessions)} <small>Assigned and reconciled</small></dd></div>
        <div><dt>Lexical V1 · Control</dt><dd>${percent(lexicalRate)} <small>${count(lexical.conversions)} / ${count(lexical.exposures)} exact in top three</small></dd></div>
        <div><dt>Hybrid V2 · Treatment</dt><dd>${percent(hybridRate)} <small>${count(hybrid.conversions)} / ${count(hybrid.exposures)} exact in top three</small></dd></div>
      </dl>
      ${table("Native Flagsmith metrics and local p95 latency", metricRows, "Desired direction")}
      <h3 class="guard-title">Local release guardrails</h3>
      <ul class="guards">${guardrails}</ul>
      <p class="note">The screenshot shows Flagsmith’s rollout banner for Hybrid V2 with a 55% chance to win. INTENT’s release decision above uses the recorded estimates and its rollout policy.</p>
      <div class="links"><a href="evidence/native-results.json">Native results JSON</a><a href="https://app.flagsmith.com/">Open Flagsmith ↗</a></div>
      <p class="note">Flagsmith members can sign in and open INTENT → INTENT Experiment → Experiments → INTENT ESCI Held-out Search Ranking. Development smoke #${smoke.experiment_id} also reconciled all ${count(smokeSessions)} identities.</p>
    </section>
    <section id="radar" aria-labelledby="radar-title">
      <div class="section-heading"><div><p class="label">Held-out replay · Exploratory analysis</p><h2 id="radar-title">Search Regression Radar</h2></div><a href="evidence/release-review.json">Release review JSON</a></div>
      <p>Model-number and accessory queries lost about 4.5 percentage points, while potential misspellings gained about 4.6 points. The intervals for all three cohorts cross zero.</p>
      ${table("Exact product in the first three results by query cohort", cohortRows, "Hybrid change")}
      <div class="examples">${examples}</div>
      <p class="note">Paired examples rerank identical candidate lists with both engines. The randomized cohort analysis uses assigned variants and reports Newcombe intervals when both arms have at least 50 identities.</p>
    </section>
    <section id="audit" aria-labelledby="audit-title">
      <div class="section-heading"><div><p class="label">Offline · All published locales and splits</p><h2 id="audit-title">Full Amazon ESCI audit</h2></div><a href="evidence/full-esci-summary.json">Full audit JSON</a></div>
      <p>Both engines reranked the published candidate lists for ${count(offline.unique_query_ids)} distinct query IDs. The ${count(offline.query_cases)} published split cases yielded ${count(offline.ranker_executions)} ranking executions against ${count(offline.published_judgments)} judgments.</p>
      ${table("Exact product in the first three results on published test cases", auditRows, "Hybrid change")}
      <p class="note">Across the test split, mean nDCG@10 moved from ${testAudit.lexical_v1_ndcg.toFixed(4)} to ${testAudit.hybrid_v2_ndcg.toFixed(4)}. Top-three rates use test cases with an Exact candidate. One query ID appears in both published splits. This audit generated zero Flagsmith events.</p>
    </section>
  </main>
  <footer class="wrap"><span>INTENT · Historical search relevance</span><div class="links"><a href="${docs}/EXPERIMENT_RESULTS.md">Results and methodology ↗</a><a href="https://github.com/amazon-science/esci-data">Amazon Science ESCI ↗</a></div></footer>
</body>
</html>
`;

await mkdir(new URL("evidence/", dist), { recursive: true });
await Promise.all([
  writeFile(new URL("index.html", dist), html),
  writeFile(new URL("native-lift.svg", dist), intervalChart()),
  copyFile(new URL("showcase/styles.css", root), new URL("styles.css", dist)),
  copyFile(new URL("docs/images/flagsmith-held-out.png", root), new URL("flagsmith-held-out.png", dist)),
  ...evidence.map((file) => copyFile(new URL(`docs/evidence/${file}`, root), new URL(`evidence/${file}`, dist))),
]);
console.log("Built the static INTENT results dashboard in showcase/dist.");
