"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowUpRight, Search } from "lucide-react";
import { Pending, useResource, type Pair } from "./ui";

const examples = ["wireless mouse", "usb c hub", "mechanical keyboard"];
const labels: Record<string, string> = { E: "Exact", S: "Substitute", C: "Complement", I: "Irrelevant" };

export function LandingComparison() {
  const [selected, setSelected] = useState(0);
  const available = useResource<{ examples: {id: number; query: string}[] }>("inspect?examples=" + encodeURIComponent(examples[selected]));
  const example = available?.data?.examples[0];
  const data = useResource<Pair>(example ? `inspect?example=${example.id}` : available?.data ? `inspect?q=${encodeURIComponent(examples[selected])}` : null);
  return <div className="lab">
    <div className="lab-top"><span><span className="signal" /> Ranking comparison</span><span className="mono">PAIRED INSPECTION</span></div>
    <div className="lab-main">
      <div className="lab-query"><Search size={18} /><strong>{data?.data?.query ?? examples[selected]}</strong><Link href={example ? `/inspector?example=${example.id}` : "/inspector"} aria-label="Open in search inspector"><ArrowUpRight size={19} /></Link></div>
      <div className="lab-tabs" aria-label="Example queries">{examples.map((example, index) => <button key={example} aria-pressed={selected === index} onClick={() => setSelected(index)}>{example}</button>)}</div>
      {data?.data ? <div className="lab-compare">{(["lexical_v1", "hybrid_v2"] as const).map((name, index) => <div key={name}>
        <h2><span className={index ? "treatment-dot" : "control-dot"} />{index ? "Hybrid V2" : "Lexical V1"}</h2>
        <ol>{data.data!.arms[name].items.slice(0, 3).map((hit, position) => <li key={hit.product.product_id}><span className="mono">{String(position + 1).padStart(2, "0")}</span><span className="mini-title">{hit.product.title}</span>{hit.label && <span className={`label label-${hit.label}`}>{labels[hit.label]}</span>}</li>)}</ol>
      </div>)}</div> : <Pending error={data?.error ?? available?.error} />}
    </div>
    <div className="lab-foot"><span>{data?.data?.judged ? "Real ESCI products and relevance judgments" : "Amazon ESCI product catalog"}</span><Link href="/inspector">Inspect scores <ArrowUpRight size={14} /></Link></div>
  </div>;
}
