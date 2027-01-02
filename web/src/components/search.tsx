"use client";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import { liveTitleSearch } from "@/lib/live";
import { normalizeDoi, normalizeTitle } from "@/lib/normalize";
import type { Summary } from "@/lib/types";
import { Paged, StatusPill, paperHref } from "./ui";

export function useCorpus() { return useData<Summary[]>("corpus.json"); }

export function TraceBox({ route = "publication", cta }: { route?: string; cta?: string }) {
  const { t } = useT();
  const router = useRouter();
  const corpus = useCorpus().data;
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState<{ doi: string | null; title: string; year: number; retracted: boolean }[] | null>(null);
  const [msg, setMsg] = useState("");
  const local = useMemo(() => {
    const key = normalizeTitle(q);
    if (!corpus || key.length < 3) return [];
    return corpus.filter((p) => normalizeTitle(p.title).includes(key) || p.authors.some((a) => normalizeTitle(a).includes(key))).slice(0, 6);
  }, [q, corpus]);

  async function go() {
    const doi = normalizeDoi(q);
    if (doi) {
      const hit = corpus?.find((p) => p.doi === doi);
      router.push(hit ? `/${route}/?id=${hit.id}` : `/${route}/?doi=${encodeURIComponent(doi)}`);
      return;
    }
    if (q.trim().length < 6) return setMsg(t("Enter a DOI, a longer title or an author name."));
    setMsg(t("Searching OpenAlex…"));
    try { setRemote(await liveTitleSearch(q)); setMsg(t("Matches from OpenAlex. Please confirm which publication you mean.")); }
    catch { setMsg(t("Live search is unavailable right now.")); }
  }
  return (
    <div className="trace">
      <form className="row" onSubmit={(e) => { e.preventDefault(); void go(); }}>
        <input aria-label={t("DOI, title or author")} placeholder={t("DOI, title or author")} value={q} onChange={(e) => { setQ(e.target.value); setRemote(null); setMsg(""); }} />
        <button className="primary" type="submit">{cta ?? t("TRACE A PAPER")}</button>
      </form>
      {msg && <p className="note" role="status">{msg}</p>}
      <ul className="results">
        {local.map((p) => <li key={p.id}><button onClick={() => router.push(paperHref(route, p))}><StatusPill status={p.status} /> {p.title} <span className="dim mono">{p.published?.slice(0, 4)}</span></button></li>)}
        {remote?.map((p) => <li key={p.doi}><button onClick={() => router.push(`/${route}/?doi=${encodeURIComponent(p.doi!)}`)}>{p.title} <span className="dim mono">{p.year} · {p.doi}{p.retracted ? " · " + t("flagged as retracted by OpenAlex") : ""}</span></button></li>)}
      </ul>
    </div>
  );
}

export function PaperList({ items, route = "publication" }: { items: Summary[]; route?: string }) {
  const { t } = useT();
  const router = useRouter();
  return <Paged items={items} render={(page) => (
    <ul className="results">{page.map((p) => (
      <li key={p.id}><button onClick={() => router.push(paperHref(route, p))}>
        <span className="strong">{p.title}</span>
        <span className="dim">{p.journal} · {p.published?.slice(0, 4)} · {t("retracted")} {p.retraction ?? "—"} · {t("{n} citations after notice", { n: p.metrics.post })}{p.showcase ? " · " + t("documented case") : ""}</span>
      </button></li>))}
    </ul>)} />;
}
