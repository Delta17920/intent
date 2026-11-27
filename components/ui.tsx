"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { ArrowUpRight, CircleAlert, Focus, LoaderCircle } from "lucide-react";

export function Mark({ light = false }: { light?: boolean }) {
  return <Link className={`wordmark ${light ? "light" : ""}`} href="/" aria-label="INTENT home"><span><Focus size={23} strokeWidth={2.2} /></span>INTENT<span className="wordmark-dot">.</span></Link>;
}

export function useResource<T>(path: string | null, interval = 0) {
  const [value, setValue] = useState<{path: string; data?: T; error?: string}>();
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    async function update() {
      try {
        const result = await fetch(`/api/intent/${path}`, { signal: controller.signal, cache: "no-store" });
        const data = await result.json();
        if (!result.ok) throw new Error(typeof data.detail === "string" ? data.detail : "This request could not be completed.");
        if (!controller.signal.aborted) setValue({ path: path!, data });
      } catch (error) {
        if (!controller.signal.aborted) setValue({ path: path!, error: error instanceof Error ? error.message : "Unable to load." });
      }
    }
    void update();
    const timer = interval ? window.setInterval(update, interval) : undefined;
    return () => { controller.abort(); if (timer) window.clearInterval(timer); };
  }, [path, interval]);
  return value?.path === path ? value : undefined;
}

export const percent = (v?: number | null, precision = 1) => typeof v === "number" && Number.isFinite(v) ? `${(v * 100).toFixed(precision)}%` : "—";
export const delta = (v?: number | null) => {
  if (typeof v !== "number") return "—";
  if (Math.abs(v) < .0005) return "0.0 pp";
  return `${v > 0 ? "+" : ""}${(v * 100).toFixed(1)} pp`;
};
export const count = (v?: number) => v?.toLocaleString("en-US") ?? "—";
export const ms = (v?: number | null) => typeof v === "number" ? `${v.toFixed(1)} ms` : "—";
export const engine = (v?: string) => v === "hybrid_v2" ? "Hybrid V2" : v === "lexical_v1" ? "Lexical V1" : "—";

export function Pending({ error }: { error?: string }) {
  return <div className="state" role={error ? "alert" : "status"}>{error ? <CircleAlert size={20} /> : <LoaderCircle className="spin" size={20} />}{error ?? "Reading local evidence…"}</div>;
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="state empty"><Focus size={24} /><strong>{title}</strong><p>{children}</p></div>;
}

export function External({ href, children }: { href: string; children: ReactNode }) {
  return <a className="text-link" href={href} target="_blank" rel="noreferrer">{children}<ArrowUpRight size={15} /></a>;
}

export function Panel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return <section className="panel"><div className="panel-head"><h2>{title}</h2>{action}</div>{children}</section>;
}

export type Product = { product_id: string; title: string; brand: string; description: string; bullets: string; color: string; source: string };
export type Hit = { product: Product; score: number; signals: Record<string, number | boolean | string[]>; matched_terms: string[]; label?: string };
export type Pair = { query: string; judged: boolean; arms: Record<"lexical_v1" | "hybrid_v2", { items: Hit[]; latency_ms: number; metrics?: { exact_top3: number; ndcg: number } }> };
