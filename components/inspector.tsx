"use client";

import { useState } from "react";
import { ArrowDown, ArrowUp, Search } from "lucide-react";
import { Empty, engine, ms, Panel, Pending, useResource, type Pair } from "./ui";

const labels: Record<string, string> = { E: "Exact", S: "Substitute", C: "Complement", I: "Irrelevant" };
const variants = ["lexical_v1", "hybrid_v2"] as const;

export function Inspector({ initialExample = "", initialRun = "" }: { initialExample?: string; initialRun?: string }) {
  const [query, setQuery] = useState("");
  const [path, setPath] = useState(initialExample ? `inspect?example=${encodeURIComponent(initialExample)}&run=${encodeURIComponent(initialRun)}`.replace(/&run=$/, "") : "inspect");
  const result = useResource<Pair & { examples?: {id: number; query: string}[] }>(path);
  const pair = result?.data;
  return <div className="stack">
    <form className="query-form" onSubmit={e => { e.preventDefault(); if (query.trim()) setPath("inspect?q=" + encodeURIComponent(query.trim())); }}>
      <Search size={20} /><input aria-label="Query to compare" placeholder="Try a product, model number, or misspelling" value={query} onChange={e => setQuery(e.target.value)} maxLength={180} /><button className="button primary">Compare engines</button>
    </form>
    {!pair ? <Pending error={result?.error} /> : pair.examples ? <Panel title="Judged training queries">
      <div className="example-list">{pair.examples.map(item => <button key={item.id} onClick={() => { setQuery(item.query); setPath(`inspect?example=${item.id}`); }}>{item.query}</button>)}</div>
    </Panel> : <>
      <div className="result-caption"><strong>{pair.query}</strong><span>{pair.judged ? "Judged query · ESCI relevance labels" : "Catalog query · relevance labels unavailable"}</span></div>
      <div className="columns">{variants.map((variant, side) => {
        const data = pair.arms[variant];
        const other = pair.arms[variants[side === 0 ? 1 : 0]];
        return <Panel key={variant} title={engine(variant)} action={<span className="mono">{ms(data.latency_ms)}</span>}>
          {data.items.length === 0 ? <Empty title="No products found">Try a broader product query.</Empty> : <ol className="ranking">{data.items.map((hit, index) => {
            const otherRank = other.items.findIndex(item => item.product.product_id === hit.product.product_id);
            const movement = otherRank < 0 ? null : otherRank - index;
            return <li key={hit.product.product_id}><details><summary><span className="rank">{String(index + 1).padStart(2, "0")}</span><span className="rank-title">{hit.product.title}<small>{hit.product.brand || hit.product.product_id}</small></span>{hit.label && <span className={`label label-${hit.label}`}>{labels[hit.label]}</span>}</summary>
              <div className="rank-details"><p>{movement ? <>{movement > 0 ? <ArrowUp size={14} /> : <ArrowDown size={14} />}{Math.abs(movement)} positions</> : movement === null ? "Outside other engine’s top ten" : "Same rank"} <span className="mono">Score {hit.score.toFixed(3)}</span></p><p>Matched terms · {(hit.matched_terms ?? (hit.signals.matched_terms as string[]))?.join(", ") || "None"}</p><dl>{Object.entries(hit.signals ?? {}).filter(([key]) => key !== "matched_terms").map(([key, value]) => <div key={key}><dt>{key.replaceAll("_", " ")}</dt><dd>{typeof value === "number" ? value.toFixed(3) : String(value)}</dd></div>)}</dl></div>
            </details></li>;
          })}</ol>}
        </Panel>;
      })}</div>
    </>}
  </div>;
}
