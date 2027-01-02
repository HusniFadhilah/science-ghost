"use client";
import Link from "next/link";
import { LineSeries } from "@/components/charts";
import { PaperList, TraceBox, useCorpus } from "@/components/search";
import { Universe } from "@/components/universe";
import { Card, Loading, Stat, fmt, pct } from "@/components/ui";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import type { Aggregate } from "@/lib/aggregate";

export default function HomePage() {
  const { t } = useT();
  const corpus = useCorpus();
  const agg = useData<Aggregate>("aggregate.json").data;
  const domains = corpus.data ? [...new Set(corpus.data.map((p) => p.domain).filter(Boolean) as string[])].sort() : [];
  const all = agg?.groups.All;
  return (
    <>
      <header className="page-head">
        <h1>{t("Retracted papers. Persistent citations.")}</h1>
        <p>{t("Follow how publications keep being cited after a retraction notice. A citation shows a bibliographic link; it does not show that the citing authors accepted or relied on the findings.")}</p>
      </header>
      <TraceBox />
      <div className="row wrap" style={{ marginBottom: "1rem" }}>
        <Link className="button" href="/network/">{t("Explore Citation Networks")}</Link>
        <Link className="button" href="/reference-shield/">{t("Check References")}</Link>
        <Link className="button" href="/publication/">{t("Investigate Retraction History")}</Link>
        <Link className="button" href="/forecast/">{t("Predict Citation Persistence")}</Link>
      </div>
      {corpus.data ? <Universe corpus={corpus.data} /> : <Loading error={corpus.error} />}
      {all && (
        <Card title={t("Aggregate trends")} note={t("Random sample of {n} retracted papers (retraction years 2008–2021, 10–300 citations). Not representative of all retractions. Hand-picked cases are excluded.", { n: all.n })}>
          <div className="stats">
            <Stat label={t("Cited again after the notice")} value={`${all.with_post} / ${all.n}`} />
            <Stat label={t("Median share of citations dated after notice")} value={pct(all.post_share.median)} sub={`95% CI ${pct(all.post_share.ci95?.[0])}–${pct(all.post_share.ci95?.[1])}`} />
            <Stat label={t("Median post-notice citations per year")} value={fmt(all.post_rate.median, 2)} />
            <Stat label={t("Citing passages that mention retraction")} value={pct(all.ack.rate)} sub={`${all.ack.acknowledged} / ${all.ack.articles} ${t("articles with passages")}`} />
          </div>
          <h3>{t("Mean citations per paper by year relative to the notice")}</h3>
          <LineSeries data={agg!.relative_years} x="offset" xLabel={t("Years from notice")} lines={[{ key: "mean", name: t("Mean citations"), color: "#F87171" }]} />
        </Card>
      )}
      <div className="grid2">
        <Card title={t("Start from a discipline")}>
          <ul className="results">{domains.map((d) => <li key={d}><Link className="link" href={`/search/?domain=${encodeURIComponent(d)}`}>{d}</Link> <span className="dim mono">{corpus.data!.filter((p) => p.domain === d).length}</span></li>)}</ul>
          <p><Link className="link" href="/reference-shield/">{t("Or upload a reference list")}</Link></p>
        </Card>
        <Card title={t("Documented retraction cases")}>{corpus.data ? <PaperList items={corpus.data.filter((p) => p.showcase)} /> : <Loading />}</Card>
      </div>
    </>
  );
}
