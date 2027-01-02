"use client";
import { useMemo, useState } from "react";
import { LineSeries } from "@/components/charts";
import { ackSet } from "@/components/graph";
import { PaperGate } from "@/components/paper";
import { Card, Evidence, Stat, pct } from "@/components/ui";
import { allNodes, edgeIds } from "@/lib/export";
import { useT } from "@/lib/i18n";
import { reachable } from "@/lib/metrics";
import type { Paper } from "@/lib/types";

function Trace({ paper }: { paper: Paper }) {
  const { t } = useT();
  const [max, setMax] = useState(3);
  const data = useMemo(() => {
    const edges = edgeIds(paper), depth = reachable(paper.id, edges, max), nodes = new Map(allNodes(paper).map((n) => [n[0], n]));
    const byDepth = new Map<number, number>();
    for (const d of depth.values()) byDepth.set(d, (byDepth.get(d) ?? 0) + 1);
    const parents = new Map<string, number>();
    for (const [a, b] of edges) if (depth.get(b) === (depth.get(a) ?? 0) - 1) parents.set(a, (parents.get(a) ?? 0) + 1);
    const multi = [...depth].filter(([id, d]) => d > 1 && (parents.get(id) ?? 0) > 1).length;
    const withField = [...depth.keys()].map((id) => nodes.get(id)?.[5]).filter(Boolean);
    const cross = withField.filter((f) => f !== paper.field).length;
    const years = new Map<number, { year: number; direct: number; indirect: number }>();
    for (const [id, d] of depth) {
      const date = nodes.get(id)?.[3];
      if (!date) continue;
      const y = Number(date.slice(0, 4)), row = years.get(y) ?? { year: y, direct: 0, indirect: 0 };
      row[d === 1 ? "direct" : "indirect"]++; years.set(y, row);
    }
    let a = 0, b = 0;
    const series = [...years.values()].sort((x, y) => x.year - y.year).map((r) => ({ year: r.year, direct: (a += r.direct), indirect: (b += r.indirect) }));
    const reliance = new Set(paper.contexts.filter((c) => c.passages.some((p) => p.labels.includes("supportive") || p.labels.includes("method"))).map((c) => c.citing_id));
    return { depth, byDepth, multi, cross, withField: withField.length, series, reliance: reliance.size, deepest: Math.max(0, ...depth.values()) };
  }, [paper, max]);
  const direct = data.byDepth.get(1) ?? 0;
  return (
    <>
      <Card title={t("Propagation Trace")} note={t("Each work is counted once, at its shortest citation distance. Indirect links are network proximity only: they do not show that findings were reused.")}>
        <label>{t("Maximum depth")}<select value={max} onChange={(e) => setMax(Number(e.target.value))}><option value={1}>1</option><option value={2}>2</option><option value={3}>3</option></select></label>
        {!paper.second.length && <p className="alert">{t("Second-hop links were not collected for this publication, so depth beyond 1 reflects only links among direct citers.")}</p>}
        {paper.metrics.second_hop && <p className="alert">{t("Second hop is partial: {a} of {b} direct citers were expanded (earliest first), capped at {c} works.", { a: paper.metrics.second_hop.parents_expanded, b: paper.metrics.second_hop.parents_total, c: paper.metrics.second_hop.cap })}</p>}
        <div className="stats" style={{ marginTop: ".6rem" }}>
          <Stat label={t("Direct (1 hop)")} value={direct} />
          <Stat label={t("Second order (2 hops)")} value={data.byDepth.get(2) ?? 0} />
          <Stat label={t("Higher order (3+ hops)")} value={[...data.byDepth].filter(([d]) => d > 2).reduce((s, [, n]) => s + n, 0)} />
          <Stat label={t("Unique downstream works")} value={data.depth.size} />
          <Stat label={t("Maximum depth observed")} value={data.deepest} />
          <Stat label={t("Reached by more than one shortest path")} value={data.multi} />
          <Stat label={t("Outside the source field")} value={pct(data.withField ? data.cross / data.withField : null)} sub={`${data.cross} / ${data.withField}`} />
        </div>
        <h3>{t("Network expansion over time")}</h3>
        <LineSeries data={data.series} x="year" lines={[{ key: "direct", name: t("Direct, cumulative"), color: "#60A5FA" }, { key: "indirect", name: t("Indirect, cumulative"), color: "#A78BFA" }]} />
      </Card>
      <Card title={t("What the links can and cannot show")}>
        <div className="table-wrap"><table><thead><tr><th>{t("Category")}</th><th className="num">{t("Works")}</th><th>{t("Evidence")}</th></tr></thead><tbody>
          <tr><td>{t("Confirmed direct citation")}</td><td className="num">{paper.nodes.filter((n) => !n[8]).length}</td><td><Evidence kind="citation" /></td></tr>
          <tr><td>{t("Possible contextual reliance (needs human review)")}</td><td className="num">{data.reliance}</td><td><Evidence kind="model" /></td></tr>
          <tr><td>{t("Retraction acknowledgment")}</td><td className="num">{ackSet(paper).size}</td><td><Evidence kind="model" /></td></tr>
          <tr><td>{t("Indirect network relationship")}</td><td className="num">{data.depth.size - direct}</td><td><Evidence kind="indirect" /></td></tr>
          <tr><td>{t("Unknown context")}</td><td className="num">{paper.nodes.length - paper.contexts.length}</td><td><Evidence kind="insufficient" /></td></tr>
        </tbody></table></div>
      </Card>
    </>
  );
}
export default function Page() {
  const { t } = useT();
  return <PaperGate route="propagation" title={t("Propagation Trace")} lead={t("How far the citation network extends from one publication.")}>{(p) => <Trace paper={p} />}</PaperGate>;
}
