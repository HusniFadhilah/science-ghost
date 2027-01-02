"use client";
import Link from "next/link";
import { useState } from "react";
import { useCorpus } from "@/components/search";
import { Card, Doi, Loading, PageHead, Paged, Stat, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, envelope, toBibtex, toCsv, type Manifest } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { normalizeTitle } from "@/lib/normalize";

const DICTIONARY: [string, string][] = [
  ["doi / openalex_id", m("Persistent identifiers.")], ["published", m("Publication date as recorded by OpenAlex.")], ["retraction", m("Date of the retraction notice.")],
  ["pre / post / ambiguous / undated", m("Citing works by date relative to the notice.")], ["post_share", "C_post / (C_pre + C_post)"], ["post_rate", "C_post / T_post"],
  ["days_to_first_post", m("Days from notice to the first later citing work.")], ["documented_case", m("Hand-picked case; excluded from aggregates and models.")],
];

export default function Page() {
  const { t } = useT();
  const corpus = useCorpus();
  const manifest = useData<Manifest>("manifest.json").data;
  const [q, setQ] = useState("");
  const rows = (corpus.data ?? []).filter((p) => !q || normalizeTitle(`${p.title} ${p.journal} ${p.domain} ${p.doi}`).includes(normalizeTitle(q)));
  const flat = () => rows.map((p) => ({ openalex_id: p.id, doi: p.doi, title: p.title, journal: p.journal, domain: p.domain, published: p.published, retraction: p.retraction, status: p.status, documented_case: p.showcase, counted: p.metrics.counted, pre: p.metrics.pre, post: p.metrics.post, ambiguous: p.metrics.ambiguous, undated: p.metrics.undated, post_share: p.metrics.post_share, post_rate: p.metrics.post_rate, days_to_first_post: p.metrics.days_to_first_post }));
  async function get(kind: string) {
    const env = await envelope(manifest!, manifest!.observed, { query: q }, flat());
    if (kind === "csv") download(`corpus-${env.export_id}.csv`, toCsv(env.data.map((r) => ({ ...r, export_id: env.export_id, data_observed: env.observed }))), "text/csv");
    if (kind === "json") download(`corpus-${env.export_id}.json`, JSON.stringify(env, null, 2), "application/json");
    if (kind === "bib") download(`corpus-${env.export_id}.bib`, `% export ${env.export_id}; observed ${env.observed}; OpenAlex (CC0), Retraction Watch via Crossref\n\n` + toBibtex(rows));
  }
  return (
    <>
      <PageHead title={t("Dataset Explorer")} lead={t("The collected corpus, its counts and its download formats.")} />
      {manifest && <Card title={t("Version {v}, built {d}", { v: manifest.version, d: manifest.built })}>
        <div className="stats">{Object.entries(manifest.counts).filter(([, v]) => typeof v === "number").map(([k, v]) => <Stat key={k} label={k.replaceAll("_", " ")} value={fmt(v as number, 0)} />)}</div>
        <p className="note">{t("The full database, Parquet tables and the whole citation graph (GraphML, GEXF) are produced by the pipeline in data/processed; they are too large to ship in the web app.")}</p>
      </Card>}
      <Card title={t("Seed publications")}>
        <label>{t("Filter")}<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <div className="row wrap"><span className="note">{t("Download {n} rows", { n: rows.length })}:</span>{["csv", "json", "bib"].map((k) => <button key={k} disabled={!manifest || !rows.length} onClick={() => void get(k)}>{k === "bib" ? "BibTeX" : k.toUpperCase()}</button>)}</div>
        {!corpus.data ? <Loading error={corpus.error} /> : <Paged key={q} items={rows} size={15} render={(page) => (
          <div className="table-wrap"><table><thead><tr><th>{t("Title")}</th><th>DOI</th><th>{t("Discipline")}</th><th>{t("Retraction")}</th><th className="num">C_pre</th><th className="num">C_post</th></tr></thead><tbody>
            {page.map((p) => <tr key={p.id}><td><Link className="link" href={`/publication/?id=${p.id}`}>{p.title}</Link></td><td><Doi doi={p.doi} /></td><td>{p.domain}</td><td className="mono">{p.retraction}</td><td className="num">{p.metrics.pre}</td><td className="num">{p.metrics.post}</td></tr>)}
          </tbody></table></div>)} />}
      </Card>
      <Card title={t("Data dictionary")}><div className="table-wrap"><table><tbody>{DICTIONARY.map(([k, v]) => <tr key={k}><td className="mono">{k}</td><td>{t(v)}</td></tr>)}</tbody></table></div></Card>
    </>
  );
}
