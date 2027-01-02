"use client";
import { useEffect, useMemo, useState } from "react";
import { useCorpus } from "@/components/search";
import { Card, Doi, Evidence, Loading, PageHead, Paged, Stat } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, exportId } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { normalizeTitle } from "@/lib/normalize";
import { load, save, remove } from "@/lib/store";
import type { FlatContext } from "@/lib/types";
import { LABELS, REL } from "@/lib/labels";

const STOP = new Set("the and for with that this from were was are has have had not but can may into its their our than then also which these those been being more most such other between after before among using used study studies results".split(" "));
const terms = (s: string) => [...new Set(normalizeTitle(s).split(" ").filter((w) => w.length > 2 && !STOP.has(w)))];
const JUDGEMENTS: [string, string][] = [["supported", m("Supports the claim")], ["disputed", m("Disputes the claim")], ["mentioned", m("Mentions it without taking a side")], ["other", m("Not about this claim")]];

export default function Page() {
  const { t } = useT();
  const all = useData<FlatContext[]>("contexts.json");
  const corpus = useCorpus().data;
  const [seed, setSeed] = useState("");
  const [claim, setClaim] = useState("");
  const [judged, setJudged] = useState<Record<string, string>>({});
  useEffect(() => { setJudged(load("claims", {})); }, []);
  const seeds = useMemo(() => {
    const count = new Map<string, number>();
    for (const c of all.data ?? []) count.set(c.seed, (count.get(c.seed) ?? 0) + 1);
    return (corpus ?? []).filter((p) => count.has(p.id)).map((p) => ({ ...p, articles: count.get(p.id)! })).sort((a, b) => b.articles - a.articles);
  }, [all.data, corpus]);
  const wanted = useMemo(() => terms(claim), [claim]);
  const candidates = useMemo(() => !seed || wanted.length < 2 ? [] : (all.data ?? []).filter((c) => c.seed === seed)
    .flatMap((c) => c.passages.map((p) => {
      const have = new Set(terms(p.sentence));
      const shared = wanted.filter((w) => have.has(w));
      return { c, p, shared, missing: wanted.filter((w) => !have.has(w)) };
    })).filter((x) => x.shared.length >= 2).sort((a, b) => b.shared.length - a.shared.length || (a.c.date ?? "").localeCompare(b.c.date ?? "")), [all.data, seed, wanted]);
  const key = (c: FlatContext, s: string) => `${seed}|${claim.trim().toLowerCase()}|${c.pmcid}|${s.slice(0, 60)}`;
  const mine = candidates.map((x) => judged[key(x.c, x.p.sentence)]).filter(Boolean);
  const paper = seeds.find((p) => p.id === seed);

  async function report() {
    const data = candidates.map((x) => ({ claim, seed_doi: paper?.doi, citing_doi: x.c.doi, date: x.c.date, sentence: x.p.sentence, licence: x.c.license, pmcid: x.c.pmcid, shared_words: x.shared, your_judgement: judged[key(x.c, x.p.sentence)] ?? "not reviewed" }));
    const id = await exportId(data);
    download(`claim-trace-${id}.json`, JSON.stringify({ export_id: id, method: "shared content words (candidate retrieval only)", note: "Automated matches are candidates. Judgements are the user's own.", candidates: data }, null, 2), "application/json");
  }

  return (
    <>
      <PageHead title={t("Scientific Claim Trace")} lead={t("Find sentences in later publications whose wording resembles a claim, then judge them yourself.")} />
      <p className="alert">{t("Matches are candidates found by shared words. The software does not decide whether a claim is supported or disputed, and only retrieved open-access passages are searched.")}</p>
      <Card title={t("Claim")}>
        {!all.data ? <Loading error={all.error} /> : (
          <>
            <label>{t("Publication (with retrieved passages)")}<select value={seed} style={{ maxWidth: "100%" }} onChange={(e) => { setSeed(e.target.value); setClaim(seeds.find((p) => p.id === e.target.value)?.title ?? ""); }}><option value="">{t("Choose…")}</option>{seeds.map((p) => <option key={p.id} value={p.id}>{p.title.slice(0, 100)} ({p.articles})</option>)}</select></label>
            <label style={{ display: "flex" }}>{t("Claim wording (edit to the statement you want to trace)")}<textarea rows={2} value={claim} onChange={(e) => setClaim(e.target.value)} /></label>
            {paper && <p className="note">{t("Source")}: {paper.title} · <Doi doi={paper.doi} /> · {paper.retraction}</p>}
          </>
        )}
      </Card>
      {seed && (
        <Card title={t("Candidate passages in later publications")}>
          <div className="stats">
            <Stat label={t("Candidates")} value={candidates.length} />
            {JUDGEMENTS.slice(0, 3).map(([k, l]) => <Stat key={k} label={t(l)} value={mine.filter((x) => x === k).length} sub={t("your judgement")} />)}
          </div>
          <Paged key={seed + claim} size={8} items={candidates} render={(page) => <ul className="results">{page.map((x, i) => (
            <li key={i} style={{ padding: ".6rem 0" }}>
              <blockquote>{x.p.sentence}</blockquote>
              <div className="note">{x.c.title} · <Doi doi={x.c.doi} /> · {x.c.date} · {t(REL[x.c.relation])} · {x.c.pmcid} ({x.c.license}) · {x.p.labels.map((l) => t(LABELS[l])).join(", ")}</div>
              <div className="note">{t("Shared words")}: {x.shared.join(", ")} · {t("Claim words not in this sentence")}: {x.missing.join(", ") || "—"}</div>
              <div className="row wrap"><label>{t("Your judgement")}<select value={judged[key(x.c, x.p.sentence)] ?? ""} onChange={(e) => { const next = { ...judged, [key(x.c, x.p.sentence)]: e.target.value }; setJudged(next); save("claims", next); }}><option value="">{t("Not reviewed")}</option>{JUDGEMENTS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
                <Evidence kind={judged[key(x.c, x.p.sentence)] ? "manual" : "insufficient"} /></div>
            </li>))}</ul>} />
          <div className="row wrap">
            <button disabled={!candidates.length} onClick={() => void report()}>{t("Export candidates and judgements")}</button>
            <button disabled={!Object.keys(judged).length} onClick={() => { setJudged({}); remove("claims"); }}>{t("Delete my judgements")}</button>
          </div>
        </Card>
      )}
    </>
  );
}
