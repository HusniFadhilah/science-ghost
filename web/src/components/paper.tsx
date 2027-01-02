"use client";
import Link from "next/link";
import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useData } from "@/lib/data";
import { m, useT } from "@/lib/i18n";
import { liveLookup } from "@/lib/live";
import { normalizeDoi } from "@/lib/normalize";
import type { Paper } from "@/lib/types";
import { PaperList, TraceBox, useCorpus } from "./search";
import { Card, Doi, Evidence, Loading, PageHead, StatusPill, paperHref } from "./ui";

const TABS: [string, string][] = [["publication", m("Overview")], ["network", m("Network")], ["time-machine", m("Time Machine")], ["propagation", m("Propagation")], ["ghost-path", m("Ghost Path")]];

/** Resolves ?id= (collected corpus) or ?doi= (live lookup), else offers a picker. */
export function PaperGate({ route, title, lead, children }: { route: string; title: string; lead: string; children: (p: Paper) => ReactNode }) {
  const { t } = useT();
  const params = useSearchParams();
  const pathname = usePathname();
  const router = useRouter();
  const corpus = useCorpus().data;
  const id = params.get("id"), doi = normalizeDoi(params.get("doi"));
  const known = doi ? corpus?.find((p) => p.doi === doi) : undefined;
  const staticId = id && /^W\d+$/.test(id) ? id : known?.id;
  const stored = useData<Paper>(staticId ? `papers/${staticId}.json` : null);
  const [live, setLive] = useState<{ doi?: string; paper?: Paper | null; error?: string; progress?: string }>({});
  useEffect(() => { if (known) router.replace(`${pathname}?id=${known.id}`); }, [known, pathname, router]);
  useEffect(() => {
    if (!doi || !corpus || known) return;
    let on = true;
    setLive({ doi });
    liveLookup(doi, (n, total) => on && setLive({ doi, progress: `${n} / ${total}` }))
      .then((paper) => on && setLive({ doi, paper }), (e) => on && setLive({ doi, error: e.message }));
    return () => { on = false; };
  }, [doi, corpus, known]);

  const paper = staticId ? stored.data : live.doi === doi ? live.paper ?? undefined : undefined;
  return (
    <>
      <PageHead title={title} lead={lead} />
      <TraceBox route={route} />
      {!staticId && !doi && <Card title={t("Documented retraction cases")}>{corpus ? <PaperList route={route} items={corpus.filter((p) => p.showcase)} /> : <Loading />}</Card>}
      {staticId && !stored.data && <Loading error={stored.error} />}
      {doi && !known && live.paper === undefined && !live.error && <p className="note" role="status">{t("Retrieving live records from OpenAlex and Crossref…")} {live.progress}</p>}
      {live.error && doi && !known && <p className="alert">{live.error === "rate_limited" ? t("The data provider is rate limiting requests. Try again later.") : t("Live lookup failed: {error}", { error: live.error })}</p>}
      {doi && !known && live.paper === null && <p className="alert">{t("No record for this DOI was found in OpenAlex.")}</p>}
      {paper && (
        <>
          <Card>
            <div className="row wrap"><StatusPill status={paper.status} /><Evidence kind={paper.events.length ? "notice" : "insufficient"} />{paper.live && <span className="chip">{t("Live lookup")}</span>}</div>
            <h2 className="paper-title">{paper.title}</h2>
            <p className="dim">{paper.authors.join(", ")}{paper.n_authors > paper.authors.length ? " …" : ""}</p>
            <p><span className="dim">{paper.journal} · {paper.published ?? "—"} · </span><Doi doi={paper.doi} /></p>
            <div className="tabs">{TABS.map(([r, label]) => <Link key={r} href={paperHref(r, paper)} aria-current={r === route ? "page" : undefined}>{t(label)}</Link>)}</div>
          </Card>
          <div key={paper.id}>{children(paper)}</div>
        </>
      )}
    </>
  );
}
