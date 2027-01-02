"use client";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { m, useT } from "@/lib/i18n";

export const STATUS: Record<string, [string, string]> = {
  retracted: [m("Retracted"), "#F87171"], retracted_republished: [m("Retracted and republished"), "#F87171"],
  partially_retracted: [m("Partially retracted"), "#FB923C"], expression_of_concern: [m("Expression of concern"), "#FBBF24"],
  corrected: [m("Corrected"), "#94A3B8"], withdrawn: [m("Withdrawn"), "#FB923C"], removed: [m("Removed"), "#FB923C"],
  reinstated: [m("Reinstated"), "#34D399"], unknown: [m("Uncertain or conflicting status"), "#94A3B8"],
  no_notice: [m("No notice found in checked sources"), "#94A3B8"],
};
export const EVIDENCE = {
  metadata: [m("Verified publication metadata"), m("Taken from a named bibliographic source.")],
  notice: [m("Verified retraction notice"), m("A dated notice record from Retraction Watch or Crossref.")],
  citation: [m("Documented citation relationship"), m("A reference link recorded by OpenAlex.")],
  manual: [m("Manually verified citation context"), m("Confirmed by a human annotator.")],
  model: [m("Model-classified citation context"), m("Labelled by transparent text rules; not expert-checked.")],
  indirect: [m("Indirect graph relationship"), m("Network proximity only. It says nothing about reuse of findings.")],
  prediction: [m("Computational prediction"), m("Model output with measured error; not an observation.")],
  insufficient: [m("Insufficient evidence"), m("The data needed for a judgement is not available.")],
} as const;

export function Evidence({ kind }: { kind: keyof typeof EVIDENCE }) {
  const { t } = useT();
  const [label, hint] = EVIDENCE[kind];
  return <span title={t(hint)} className={`chip ${kind === "insufficient" ? "chip-dim" : ""}`}>{t(label)}</span>;
}
export function StatusPill({ status }: { status: string }) {
  const { t } = useT();
  const [label, color] = STATUS[status] ?? STATUS.unknown;
  return <span className="pill" style={{ borderColor: color, color }}><i style={{ background: color }} />{t(label)}</span>;
}
export function Card({ title, note, children, className = "" }: { title?: ReactNode; note?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{title && <h2>{title}</h2>}{note && <p className="note">{note}</p>}{children}</section>;
}
export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return <div className="stat"><div className="stat-label">{label}</div><div className="stat-value">{value}</div>{sub && <div className="stat-sub">{sub}</div>}</div>;
}
export const fmt = (v: number | null | undefined, d = 1) => (v == null || Number.isNaN(v) ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: d }));
export const pct = (v: number | null | undefined, d = 1) => (v == null ? "—" : `${(v * 100).toFixed(d)}%`);
export const paperHref = (route: string, p: { id: string; doi?: string | null; live?: boolean }) =>
  p.live && p.doi ? `/${route}/?doi=${encodeURIComponent(p.doi)}` : `/${route}/?id=${p.id}`;
export const Doi = ({ doi }: { doi: string | null }) => (doi ? <a className="mono link" href={`https://doi.org/${encodeURI(doi)}`} target="_blank" rel="noreferrer">{doi}</a> : <span className="mono dim">—</span>);
export const PageHead = ({ title, lead, children }: { title: string; lead: string; children?: ReactNode }) => (
  <header className="page-head"><h1>{title}</h1><p>{lead}</p>{children}</header>
);
export const Loading = ({ error }: { error?: string }) => { const { t } = useT(); return <p className="note" role="status">{error ? t("Could not load data: {error}", { error }) : t("Loading…")}</p>; };
export const Home = () => { const { t } = useT(); return <Link href="/" className="link">{t("Home")}</Link>; };
/** Client-side pagination. */
export function Paged<T>({ items, size = 20, render }: { items: T[]; size?: number; render: (page: T[]) => ReactNode }) {
  const { t } = useT();
  const [page, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(items.length / size)), p = Math.min(page, pages - 1);
  return <>{render(items.slice(p * size, (p + 1) * size))}
    <div className="row pager"><button disabled={p === 0} onClick={() => setPage(p - 1)}>{t("Previous")}</button>
      <span className="mono dim">{p + 1} / {pages} · {items.length.toLocaleString("en-US")}</span>
      <button disabled={p >= pages - 1} onClick={() => setPage(p + 1)}>{t("Next")}</button></div></>;
}
