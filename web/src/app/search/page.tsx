"use client";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { PaperList, TraceBox, useCorpus } from "@/components/search";
import { Card, Doi, Loading, PageHead, Paged, STATUS, StatusPill, paperHref } from "@/components/ui";
import Link from "next/link";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import { normalizeDoi, normalizeTitle } from "@/lib/normalize";
import type { RwIndex } from "@/lib/types";

export default function SearchPage() {
  const { t } = useT();
  const params = useSearchParams();
  const corpus = useCorpus();
  const [q, setQ] = useState("");
  const [domain, setDomain] = useState(params.get("domain") ?? "");
  const [status, setStatus] = useState("");
  const [wide, setWide] = useState(false);
  const index = useData<RwIndex>(wide ? "rw_index.json" : null);
  useEffect(() => { setDomain(params.get("domain") ?? ""); }, [params]);

  const key = normalizeTitle(q), doi = normalizeDoi(q);
  const found = useMemo(() => (corpus.data ?? []).filter((p) => (!domain || p.domain === domain) && (!status || p.status === status) &&
    (!q || (doi ? p.doi === doi : [p.title, p.journal, ...p.authors].some((v) => normalizeTitle(v).includes(key))))), [corpus.data, domain, status, q, doi, key]);
  const rwHits = useMemo(() => {
    const ix = index.data;
    if (!ix || (key.length < 4 && !doi)) return [];
    return ix.records.filter((r) => (!status || ix.statuses[r[2]] === status) && (doi ? r[0] === doi || r[4] === doi : normalizeTitle(r[1]).includes(key) || normalizeTitle(r[6]) === key)).slice(0, 500);
  }, [index.data, key, doi, status]);
  const domains = [...new Set((corpus.data ?? []).map((p) => p.domain).filter(Boolean) as string[])].sort();

  return (
    <>
      <PageHead title={t("Publication Search")} lead={t("Search the collected corpus, the full Retraction Watch index, or any DOI through live lookup.")} />
      <TraceBox />
      <Card title={t("Collected corpus")}>
        <div className="row wrap end">
          <label>{t("Title, author, journal or DOI")}<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
          <label>{t("Discipline")}<select value={domain} onChange={(e) => setDomain(e.target.value)}><option value="">{t("All")}</option>{domains.map((d) => <option key={d}>{d}</option>)}</select></label>
          <label>{t("Status")}<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">{t("All")}</option>{Object.entries(STATUS).map(([k, [l]]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
        </div>
        <p className="note">{t("{n} papers match.", { n: found.length })}</p>
        {corpus.data ? <PaperList key={`${q}|${domain}|${status}`} items={found} /> : <Loading error={corpus.error} />}
      </Card>
      <Card title={t("All Retraction Watch records")} note={t("About 72,000 notice records with a DOI. Loaded only when you ask (about 14 MB). Type at least four characters above.")}>
        {!wide ? <button onClick={() => setWide(true)}>{t("Load the full index")}</button> : !index.data ? <Loading error={index.error} /> : (
          <Paged key={`${q}|${status}`} items={rwHits} render={(page) => (
            <div className="table-wrap"><table><thead><tr><th>{t("Title")}</th><th>{t("Status")}</th><th>{t("Notice date")}</th><th>DOI</th><th /></tr></thead>
              <tbody>{page.map((r, i) => (
                <tr key={r[0] + i}><td>{r[1]}</td><td><StatusPill status={index.data!.statuses[r[2]]} /></td><td className="mono">{r[3] ?? "—"}</td><td><Doi doi={r[0] || null} /></td>
                  <td>{r[0] && <Link className="link" href={paperHref("publication", { id: "", doi: r[0], live: true })}>{t("Trace")}</Link>}</td></tr>))}</tbody></table></div>
          )} />
        )}
      </Card>
    </>
  );
}
