export const pages = {
  dashboard: { title: "Search overview", description: "Catalog health, search activity and the latest held-out evidence." },
  inspector: { title: "Search inspector", description: "Compare both rankers on identical candidates. Paired inspection stays outside the native A/B test." },
  replay: { title: "Traffic replay", description: "Run historical ESCI queries through genuine Flagsmith assignments and measure every planned session." },
  experiments: { title: "Native experiments", description: "Flagsmith allocation, metrics, and results for the two isolated INTENT environments." },
  regressions: { title: "Regression radar", description: "Find the query cohorts that gain or lose relevance and inspect the products that moved." },
  release: { title: "Release control", description: "Review evidence and guardrails before approving any change in Flagsmith." },
  catalog: { title: "Merchant catalog", description: "Inspect US product records and track local merchant catalog imports." },
  architecture: { title: "Methodology", description: "Dataset provenance, ranking design and how a search becomes evidence." },
  settings: { title: "Workspace settings", description: "Check provider configuration, dataset availability and local export options." },
} as const;
export type Section = keyof typeof pages;
