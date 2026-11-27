"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, Box, ChevronLeft, ChevronRight, Search, ShoppingBag, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { count, Empty, engine, Mark, ms, Pending, type Hit, type Product, useResource } from "./ui";

type SearchResults = { items: Hit[]; total: number; brands: string[]; provider: string; variant: string; latency_ms: number };
type CatalogResults = { items: Product[] };
const starters = ["headphones", "desk lamp", "mechanical keyboard", "usb c hub"];

export function Store() {
  const [draft, setDraft] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [brand, setBrand] = useState("");
  const [suggest, setSuggest] = useState(false);
  const [developer, setDeveloper] = useState(false);
  const [merchant, setMerchant] = useState<"stable" | "beta">("stable");
  const [selected, setSelected] = useState("");
  const [cart, setCart] = useState<Product[]>([]);
  const [mode, setMode] = useState<"cart" | "product" | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const search = useResource<SearchResults>(query ? `search?${new URLSearchParams({ q: query, page: String(page), brand, merchant })}` : null);
  const browse = useResource<CatalogResults>(!query ? `catalog?offset=${(page - 1) * 12}` : null);
  const autocompletion = useResource<{ suggestions: string[] }>(suggest && draft.trim().length >= 2 ? "suggestions?q=" + encodeURIComponent(draft.trim()) : null);
  const details = useResource<Product>(selected && mode === "product" ? "products/" + encodeURIComponent(selected) : null);
  const products = search?.data?.items.map(hit => hit.product) ?? browse?.data?.items;

  useEffect(() => {
    const current = dialog.current;
    if (mode && current && !current.open) current.showModal();
    if (!mode && current?.open) current.close();
  }, [mode]);

  function submit(value: string) {
    setDraft(value);
    setQuery(value.trim());
    setBrand("");
    setPage(1);
    setSuggest(false);
  }

  return <div className="store">
    <header className="store-header outer"><Mark /><span className="store-divider" /><span className="store-nav-label">Storefront</span><nav aria-label="Storefront navigation"><Link href="/dashboard"><ArrowLeft size={16} /> Merchant console</Link><button className="button outline bag" onClick={() => setMode("cart")}><ShoppingBag size={17} /><span>Demo bag</span> <b>{cart.length}</b></button></nav></header>
    <main id="main" className="outer">
      <section className="store-intro">
        <p className="eyebrow"><span /> The ESCI product catalog</p><h1>Find the right thing.</h1>
        <p>Search historical product listings from the Amazon Shopping Queries Dataset.</p>
        <div className="store-search">
          <form className="query-form" onSubmit={event => { event.preventDefault(); submit(draft); }}>
            <Search size={22} /><input aria-label="Search products" value={draft} onChange={event => { setDraft(event.target.value); setSuggest(true); }} onKeyDown={event => { if (event.key === "Escape") setSuggest(false); }} onFocus={() => setSuggest(true)} placeholder="Search by product, brand or model" maxLength={180} /><button className="button primary">Search <ArrowRight size={16} /></button>
          </form>
          {!!autocompletion?.data?.suggestions.length && <ul className="suggestions" aria-label="Search suggestions">{autocompletion.data.suggestions.map(item => <li key={item}><button onClick={() => submit(item)}><Search size={15} /> {item}</button></li>)}</ul>}
        </div>
        <div className="store-starters">{starters.map(item => <button key={item} onClick={() => submit(item)}>{item}</button>)}</div>
      </section>
      <section className="store-results" aria-label="Product results">
        <div className="store-results-head"><div><h2>{query ? `Results for “${query}”` : "Browse the catalog"}</h2>{search?.data && <p>{count(search.data.total)} products in the retrieved candidate set</p>}</div><div>
          {query && <label>Brand <select aria-label="Filter by brand" value={brand} onChange={e => { setBrand(e.target.value); setPage(1); }}>
            <option value="">All brands</option>{Array.from(new Set([brand, ...(search?.data?.brands ?? [])].filter(Boolean))).map(value => <option key={value}>{value}</option>)}</select></label>}
          <label className="developer-toggle"><input type="checkbox" checked={developer} onChange={e => setDeveloper(e.target.checked)} /> Developer view</label>
        </div></div>
        {developer && <div className="store-dev"><label>Demo merchant <select value={merchant} onChange={event => { setMerchant(event.target.value === "beta" ? "beta" : "stable"); setPage(1); }}><option value="stable">Stable merchant</option><option value="beta">Beta merchant</option></select></label>{search?.data && <p><strong>{engine(search.data.variant)}</strong> · {search.data.provider} · {ms(search.data.latency_ms)} ranking latency · excluded from benchmark events</p>}</div>}
        {!products ? <Pending error={search?.error ?? browse?.error} /> : products.length ? <ul className="product-grid">{products.map((item, index) => <li key={item.product_id}><button onClick={() => { setSelected(item.product_id); setMode("product"); }}>
          <div className={`product-art art-${index % 4}`}><Box size={45} strokeWidth={1} /><span>{item.source === "merchant_csv" ? "MERCHANT" : "ESCI / US"}</span></div>
          <div className="product-text"><small>{item.brand || "Catalog listing"}</small><h3>{item.title}</h3><span>View listing <ArrowRight size={15} /></span></div>
        </button></li>)}</ul> : <Empty title="No matching products">Try a shorter query or clear the brand filter.</Empty>}
        <nav aria-label="Product pages" className="pagination"><button className="button outline" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={17} /> Previous</button><span>Page {page}</span><button className="button outline" disabled={!products || products.length < 12 || page >= 25 || Boolean(search?.data && page * 12 >= search.data.total)} onClick={() => setPage(page + 1)}>Next <ChevronRight size={17} /></button></nav>
      </section>
    </main>
    <footer className="store-footer outer"><Mark /><span>Historical catalog listings · Demo bag has no checkout</span></footer>
    <dialog ref={dialog} onClose={() => setMode(null)} aria-labelledby="dialog-title"><div className="dialog-head"><h2 id="dialog-title">{mode === "cart" ? "Demo bag" : "Product details"}</h2><button className="icon-button" aria-label="Close dialog" onClick={() => setMode(null)}><X size={23} /></button></div>
      {mode === "cart" ? cart.length ? <ul className="cart-list">{cart.map(item => <li key={item.product_id}>{item.title}<button className="button outline" onClick={() => setCart(cart.filter(product => product.product_id !== item.product_id))}>Remove</button></li>)}</ul> : <Empty title="Your bag is empty">Open a product to add it to this demo bag.</Empty> : details?.data ? <div className="product-detail"><p className="eyebrow">{details.data.brand || "Catalog listing"}</p><h3>{details.data.title}</h3><p>{details.data.description || details.data.bullets || "This listing includes its title and catalog metadata."}</p><dl><div><dt>Product ID</dt><dd>{details.data.product_id}</dd></div>{details.data.color && <div><dt>Color</dt><dd>{details.data.color}</dd></div>}</dl><button className="button primary" disabled={cart.some(item => item.product_id === selected)} onClick={() => { if (details.data) setCart([...cart, details.data]); }}>{cart.some(item => item.product_id === selected) ? "Added to bag" : "Add to demo bag"} <ShoppingBag size={16} /></button></div> : <Pending error={details?.error} />}
    </dialog>
  </div>;
}
