"use client";
import { useState } from "react";
import { useCorpus } from "@/components/search";
import { Card, Loading, PageHead, Stat, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, exportId, toCsv } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { bootstrapMedian, mannWhitney, median } from "@/lib/stats";
import type { Aggregate } from "@/lib/aggregate";
import type { Summary } from "@/lib/types";

const METRICS: [string, string, (p: Summary) => number | null][] = [
  ["post_rate", m("Post-notice citations per year"), (p) => p.metrics.post_rate],
  ["post_share", m("Share of citations after notice"), (p) => p.metrics.post_share],
  ["five_year", m("Citations within 5 years of notice"), (p) => p.metrics.windows["5y"]],
  ["days_first", m("Days to first citation after notice"), (p) => p.metrics.days_to_first_post],
  ["counted", m("Total citing works"), (p) => p.metrics.counted],
];
interface Group { domain: string; from: number; to: number; oa: string; reason: string; }
const inGroup = (g: Group) => (p: Summary) => {
  const year = Number(p.retraction?.slice(0, 4));
  return !p.showcase && (!g.domain || p.domain === g.domain) && year >= g.from && year <= g.to && (!g.oa || String(p.oa) === g.oa) && (!g.reason || p.reasons.includes(g.reason));
};

export default function Page() {
  const { t } = useT();
  const agg = useData<Aggregate>("aggregate.json");
  const corpus = useCorpus().data;
  const [a, setA] = useState<Group>({ domain: "", from: 2008, to: 2014, oa: "", reason: "" });
  const [b, setB] = useState<Group>({ domain: "", from: 2015, to: 2021, oa: "", reason: "" });
  const [metric, setMetric] = useState("post_rate");
  const [tried, setTried] = useState<string[]>([]);
  const mx = agg.data?.matched;
  const get = METRICS.find((x) => x[0] === metric)![2];
  const values = (g: Group) => (corpus ?? []).filter(inGroup(g)).map(get).filter((v): v is number => v != null);
  const va = values(a), vb = values(b), test = mannWhitney(va, vb);
  const signature = JSON.stringify([a, b, metric]);
  const comparisons = new Set([...tried, signature]).size;
  const domains = [...new Set((corpus ?? []).map((p) => p.domain).filter(Boolean) as string[])].sort();
  const reasonCounts = new Map<string, number>();
  for (const p of corpus ?? []) if (!p.showcase) for (const r of p.reasons) reasonCounts.set(r, (reasonCounts.get(r) ?? 0) + 1);
  const reasons = [...reasonCounts].filter(([, n]) => n >= 10).sort((x, y) => y[1] - x[1]);

  const editor = (name: string, g: Group, set: (g: Group) => void) => {
    const change = (p: Partial<Group>) => { setTried((x) => [...x, signature]); set({ ...g, ...p }); };
    return (
      <fieldset className="card"><legend className="note">{name}</legend><div className="row wrap">
        <label>{t("Discipline")}<select value={g.domain} onChange={(e) => change({ domain: e.target.value })}><option value="">{t("All")}</option>{domains.map((d) => <option key={d}>{d}</option>)}</select></label>
        <label>{t("Retracted from")}<input type="number" min={2008} max={2021} value={g.from} onChange={(e) => change({ from: Number(e.target.value) })} style={{ width: 90 }} /></label>
        <label>{t("to")}<input type="number" min={2008} max={2021} value={g.to} onChange={(e) => change({ to: Number(e.target.value) })} style={{ width: 90 }} /></label>
        <label>{t("Open access")}<select value={g.oa} onChange={(e) => change({ oa: e.target.value })}><option value="">{t("All")}</option><option value="true">{t("Yes")}</option><option value="false">{t("No")}</option></select></label>
        <label>{t("Recorded reason")}<select value={g.reason} onChange={(e) => change({ reason: e.target.value })} style={{ maxWidth: 260 }}><option value="">{t("All")}</option>{reasons.map(([r, n]) => <option key={r} value={r}>{r} ({n})</option>)}</select></label>
      </div></fieldset>
    );
  };
  const summary = (v: number[]) => { const ci = bootstrapMedian(v); return <><Stat label={t("Median")} value={fmt(median(v), 3)} sub={ci ? `95% CI ${fmt(ci[0], 3)}–${fmt(ci[1], 3)}` : t("too few for an interval")} /><Stat label="n" value={v.length} /></>; };

  return (
    <>
      <PageHead title={t("Comparative Intelligence")} lead={t("Compare retracted publications with matched controls, or compare groups. Differences are associations, not effects of retraction.")} />
      {!mx ? <Loading error={agg.error} /> : (
        <Card title={t("Retracted versus matched non-retracted articles")} note={t("Matched on journal (OpenAlex source), publication year, type and pre-notice citation count (within {c} on a log scale). Citations are counted from the retraction date of the matched retracted paper. Retrieved {d}.", { c: mx.caliper, d: mx.retrieved })}>
          <div className="stats">
            <Stat label={t("Matched pairs")} value={mx.n} />
            <Stat label={t("Median citations after date: retracted / control")} value={`${mx.median_case_post} / ${mx.median_control_post}`} />
            <Stat label={t("Median citations before date: retracted / control")} value={`${mx.median_case_pre} / ${mx.median_control_pre}`} />
            <Stat label={t("Geometric mean ratio (count + 1)")} value={fmt(mx.geometric_mean_ratio, 3)} sub={`95% CI ${fmt(mx.ratio_ci95[0], 3)}–${fmt(mx.ratio_ci95[1], 3)}`} />
            <Stat label={t("Wilcoxon signed-rank p")} value={fmt(mx.wilcoxon_p, 3)} sub={`${t("rank-biserial")} ${fmt(mx.rank_biserial, 3)}`} />
            <Stat label={t("Adjusted rate ratio")} value={fmt(mx.count_regression.rate_ratio_retracted, 3)} sub={`95% CI ${fmt(mx.count_regression.ci95[0], 3)}–${fmt(mx.count_regression.ci95[1], 3)}, p ${fmt(mx.count_regression.p, 3)}`} />
          </div>
          <p className="alert">{t("Read together: the ratio and the adjusted count model have intervals that include 1, while the rank test is marginal. This sample does not show a clear difference in how often retracted and matched articles are cited after the date.")}</p>
          <p className="note">{mx.count_regression.model}: <span className="mono">{mx.count_regression.formula}</span></p>
          <h3>{t("By discipline, with Holm correction")}</h3>
          <p className="note">{t("Ratio intervals are bootstrap estimates and p values are Wilcoxon signed-rank tests, so the two can disagree.")}</p>
          <div className="table-wrap"><table><thead><tr><th>{t("Discipline")}</th><th className="num">n</th><th className="num">{t("Ratio")}</th><th className="num">95% CI</th><th className="num">p</th><th className="num">p (Holm)</th></tr></thead><tbody>
            {mx.by_domain.map((r) => <tr key={r.domain}><td>{r.domain}</td><td className="num">{r.n}</td><td className="num">{fmt(r.ratio, 3)}</td><td className="num">{r.ci95 ? `${fmt(r.ci95[0], 2)}–${fmt(r.ci95[1], 2)}` : "—"}</td><td className="num">{fmt(r.p, 3)}</td><td className="num">{fmt(r.p_holm, 3)}</td></tr>)}
          </tbody></table></div>
          <button onClick={async () => { const id = await exportId(mx.pairs); download(`matched-pairs-${id}.csv`, toCsv(mx.pairs.map((p) => ({ ...p, export_id: id, retrieved: mx.retrieved, source: "OpenAlex, Retraction Watch" }))), "text/csv"); }}>{t("Download matched pairs (CSV)")}</button>
        </Card>
      )}
      <Card title={t("Compare two groups of retracted papers")} note={t("Random sample only. Mann–Whitney test, two-sided normal approximation.")}>
        <label>{t("Measure")}<select value={metric} onChange={(e) => { setTried((x) => [...x, signature]); setMetric(e.target.value); }}>{METRICS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
        <div className="grid2">{editor(t("Group A"), a, setA)}{editor(t("Group B"), b, setB)}</div>
        <div className="grid2"><div className="stats">{summary(va)}</div><div className="stats">{summary(vb)}</div></div>
        <div className="stats">
          <Stat label={t("p value")} value={test ? fmt(test.p, 4) : "—"} sub={test ? t("Threshold after {n} comparisons this visit: {a}", { n: comparisons, a: (0.05 / comparisons).toPrecision(2) }) : t("needs at least 5 per group")} />
          <Stat label={t("Cliff's delta (A vs B)")} value={test ? fmt(test.delta, 3) : "—"} />
        </div>
      </Card>
    </>
  );
}
