import Link from "next/link";
import { ArrowDown, ArrowRight, Database, GitCompareArrows, Radar, Workflow } from "lucide-react";
import { Mark } from "../components/ui";
import { LandingComparison } from "../components/landing-comparison";

export default function Home() {
  return <div className="landing">
    <header className="home-nav outer"><Mark light /><nav aria-label="Main navigation"><Link href="/store">Storefront</Link><Link href="/architecture">Methodology</Link><Link className="button outline" href="/dashboard">Open console <ArrowRight size={16} /></Link></nav></header>
    <main id="main">
      <section className="hero outer">
        <div className="hero-copy">
          <p className="eyebrow"><span /> Search release intelligence</p>
          <h1>Know what moves<br />when ranking <em>changes.</em></h1>
          <p className="lede">Replay real shopping queries, compare two search engines, and see which queries get worse before you change what customers see.</p>
          <div className="actions"><Link href="/inspector" className="button primary">Compare search engines <ArrowRight size={18} /></Link><a href="#workflow" className="button ghost">How it works <ArrowDown size={15} /></a></div>
        </div>
        <LandingComparison />
      </section>
      <div className="source-strip"><div className="outer"><span><Database size={17} /> Amazon Shopping Queries ESCI</span><span><GitCompareArrows size={17} /> Lexical V1 / Hybrid V2</span><span><Workflow size={17} /> Flagsmith native experiments</span><span><Radar size={17} /> Cohort-level regression radar</span></div></div>
      <section className="workflow outer" id="workflow">
        <div><p className="eyebrow">The release workflow</p><h2>From a query<br />to a decision.</h2><p>Trace a ranking change back to the products it moved and the kinds of searches it affected.</p></div>
        <ol><li><span>01</span><div><h3>Compare rankings</h3><p>Open any judged training query to inspect movement, matched terms and ESCI relevance labels.</p></div><Link href="/inspector" aria-label="Open search inspector"><ArrowRight /></Link></li>
          <li><span>02</span><div><h3>Replay and measure</h3><p>Flagsmith assigns historical queries to consistent arms. Exact products in the top three count as successful outcomes.</p></div><Link href="/replay" aria-label="Open replay studio"><ArrowRight /></Link></li>
          <li><span>03</span><div><h3>Investigate regressions</h3><p>Review cohort effects and latency guardrails before approving a release.</p></div><Link href="/regressions" aria-label="Open regression radar"><ArrowRight /></Link></li></ol>
      </section>
    </main>
    <footer className="home-footer outer"><Mark light /><span>Historical dataset · local research workspace</span><Link href="/architecture">Data and methodology <ArrowRight size={16} /></Link></footer>
  </div>;
}
