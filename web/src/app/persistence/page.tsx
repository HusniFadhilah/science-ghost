"use client";
import { Suspense, useMemo } from "react";
import { useSearchParams } from "next/navigation";
import { LineSeries } from "@/components/charts";
import { PaperGate } from "@/components/paper";
import { Card, Loading, PageHead, Stat, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { m, useT } from "@/lib/i18n";
import { HORIZONS } from "@/lib/metrics";
import type { Aggregate } from "@/lib/aggregate";
import type { Paper } from "@/lib/types";

const NAMES: Record<string, string> = { "6m": m("6 months"), "1y": m("1 year"), "2y": m("2 years"), "5y": m("5 years"), "10y": m("10 years") };

function One({ paper }: { paper: Paper }) {
  const { t } = useT();
  const curve = useMemo(() => {
    if (!paper.retraction) return [];
    const e = Date.parse(paper.retraction);
    const days = paper.nodes.filter((n) => !n[8] && n[9] === "post").map((n) => (Date.parse(n[3]!) - e) / 86_400_000).sort((a, b) => a - b);
    return [{ years: 0, n: 0 }, ...days.map((d, i) => ({ years: +(d / 365.25).toFixed(2), n: i + 1 }))];
  }, [paper]);
  if (!paper.retraction) return <Card><p>{t("This publication has no retraction date, so persistence after retraction is not defined.")}</p></Card>;
  const followed = (Date.parse(paper.observed) - Date.parse(paper.retraction)) / 86_400_000;
  return (
    <Card title={t("Persistence of this publication")} note={t("Followed for {y} years since the notice. Longer horizons are right-censored: not yet observed, which is different from zero.", { y: fmt(followed / 365.25, 1) })}>
      <div className="stats">{Object.entries(HORIZONS).map(([k, days]) => <Stat key={k} label={t(NAMES[k])} value={paper.metrics.windows[k] ?? "—"} sub={days > followed ? t("censored") : t("citing works")} />)}</div>
      <h3>{t("Cumulative citing works after the notice")}</h3>
      <LineSeries data={curve} x="years" xLabel={t("Years from notice")} lines={[{ key: "n", name: t("Citing works"), color: "#F87171", step: true }]} />
    </Card>
  );
}

function Overall() {
  const { t } = useT();
  const agg = useData<Aggregate>("aggregate.json");
  if (!agg.data) return <Loading error={agg.error} />;
  const km = agg.data.first_post_km.map((p) => ({ years: +(p.t / 365.25).toFixed(3), survival: p.survival }));
  return (
    <>
      <Card title={t("Time to first citation after the notice (Kaplan–Meier)")} note={t("Share of sampled retracted papers not yet cited again. Papers still uncited at the observation date are censored.")}>
        <LineSeries data={km} x="years" xLabel={t("Years from notice")} domain={[0, 1]} lines={[{ key: "survival", name: t("Share not yet cited"), color: "#60A5FA", step: true }]} />
      </Card>
      <Card title={t("By discipline")} note={t("Medians with bootstrap 95% intervals. The five-year column uses only papers followed for five full years.")}>
        <div className="table-wrap"><table><thead><tr><th>{t("Discipline")}</th><th className="num">n</th><th className="num">{t("Cited after notice")}</th><th className="num">{t("Median per year")}</th><th className="num">{t("Median in 5 years")}</th><th className="num">{t("95% CI")}</th></tr></thead><tbody>
          {Object.entries(agg.data.groups).map(([name, g]) => <tr key={name}><td>{name === "All" ? t("All") : name}</td><td className="num">{g.n}</td><td className="num">{g.with_post}</td><td className="num">{fmt(g.post_rate.median, 2)}</td><td className="num">{fmt(g.five_year.median, 0)} <span className="dim">(n={g.five_year.n})</span></td><td className="num">{g.five_year.ci95?.map((v) => fmt(v, 0)).join("–") ?? "—"}</td></tr>)}
        </tbody></table></div>
      </Card>
    </>
  );
}

function Body() {
  const { t } = useT();
  const params = useSearchParams();
  const has = params.get("id") || params.get("doi");
  return (
    <>
      <PaperGate route="persistence" title={t("Persistence Monitor")} lead={t("Citations after retraction at fixed horizons, shown only where the data can support them.")}>{(p) => <One paper={p} />}</PaperGate>
      {!has && <Overall />}
    </>
  );
}
export default function Page() { return <Suspense fallback={<PageHead title="Persistence Monitor" lead="" />}><Body /></Suspense>; }
