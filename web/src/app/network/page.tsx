"use client";
import { LABELS, REL } from "@/lib/labels";
import { useCallback, useMemo, useRef, useState } from "react";
import { ExportBar } from "@/components/exports";
import { DEFAULT_FILTERS, Graph3D, GraphView, Legend, ackSet, visibleNodes, type GraphFilters } from "@/components/graph";
import { PaperGate } from "@/components/paper";
import { Card, Doi, Evidence, Paged, STATUS, StatusPill, fmt } from "@/components/ui";
import { allNodes, edgeIds } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import type { Paper } from "@/lib/types";


function Inspector({ paper, id, expanded, onExpand }: { paper: Paper; id: string; expanded: Set<string>; onExpand: (id: string) => void }) {
  const { t } = useT();
  if (id === paper.id) return <><h3>{paper.title}</h3><StatusPill status={paper.status} /><p><Doi doi={paper.doi} /></p></>;
  const i = paper.nodes.findIndex((n) => n[0] === id), node = i >= 0 ? paper.nodes[i] : paper.second.find((n) => n[0] === id);
  if (!node) return null;
  const context = paper.contexts.find((c) => c.citing_id === id);
  const children = edgeIds(paper).filter(([, b]) => b === id).length;
  return (
    <>
      <h3>{node[2]}</h3>
      <p><Doi doi={node[1]} /> · <span className="mono">{node[3] ?? "—"}</span></p>
      <p className="dim">{node[6] ?? "—"} · {node[5] ?? "—"} · {node[4] ?? "—"}</p>
      <p>{i >= 0 ? t("Directly cites the traced publication.") : t("Indirect: cites a work that cites the traced publication. This is network proximity only.")} {t(REL[node[9]])}.</p>
      <p>{t("Status history")}: {node[10] ? <><StatusPill status={node[10][0]} /> <span className="mono">{node[10][1]}</span></> : <span className="dim">{t("No notice found in checked sources")}</span>}</p>
      {node[8] && <p className="alert">{t("Excluded from counts as: {flag}", { flag: node[8] })}</p>}
      <div className="row wrap"><Evidence kind={i >= 0 ? "citation" : "indirect"} />{context && <Evidence kind="model" />}</div>
      {i >= 0 && children > 0 && !expanded.has(id) && <p><button onClick={() => onExpand(id)}>{t("Expand: show {n} works citing this one", { n: children })}</button></p>}
      {context ? context.passages.map((p, k) => (
        <blockquote key={k}><p>{p.sentence}</p><p className="note">{p.labels.map((l) => t(LABELS[l] ?? l)).join(", ")} · {p.method} · {p.section ?? "—"} · {context.pmcid} ({context.license}), {context.retrieved}</p></blockquote>
      )) : <p className="note">{t("No citing passage was retrieved for this work, so no judgement about context is made.")}</p>}
    </>
  );
}

function Network({ paper }: { paper: Paper }) {
  const { t } = useT();
  const [filters, set] = useState<GraphFilters>(DEFAULT_FILTERS);
  const [layout, setLayout] = useState<"temporal" | "force">("temporal");
  const [colorBy, setColorBy] = useState<"relation" | "field" | "community">("relation");
  const [three, setThree] = useState(false);
  const [selected, select] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const shell = useRef<HTMLDivElement>(null);
  const expand = useCallback((id: string) => setExpanded((s) => new Set(s).add(id)), []);
  const list = useMemo(() => visibleNodes(paper, filters), [paper, filters]);
  const fields = useMemo(() => [...new Set(allNodes(paper).map((n) => n[5]).filter(Boolean) as string[])].sort(), [paper]);
  const patch = (p: Partial<GraphFilters>) => set((f) => ({ ...f, ...p }));
  return (
    <div ref={shell} className="fullscreen">
      <Card title={t("Science Ghost Network")} note={t("Arrows point from the citing publication to the cited one. In the radial layout, angle is publication date (clockwise) and the outer ring is the second citation hop.")}>
        <div className="row wrap end">
          <label>{t("Search nodes")}<input value={filters.search} onChange={(e) => patch({ search: e.target.value })} /></label>
          <label>{t("Depth")}<select value={filters.depth} onChange={(e) => patch({ depth: Number(e.target.value) as 1 | 2 })}><option value={1}>{t("Direct")}</option><option value={2} disabled={!paper.second.length}>{t("Two hops")}{paper.second.length ? "" : " — " + t("not collected")}</option></select></label>
          <label>{t("Time")}<select value={filters.relation} onChange={(e) => patch({ relation: e.target.value })}><option value="">{t("All")}</option>{Object.entries(REL).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></label>
          <label>{t("Discipline")}<select value={filters.field} onChange={(e) => patch({ field: e.target.value })}><option value="">{t("All")}</option>{fields.map((f) => <option key={f}>{f}</option>)}</select></label>
          <label>{t("Citation context")}<select value={filters.context} onChange={(e) => patch({ context: e.target.value as GraphFilters["context"] })}><option value="any">{t("All")}</option><option value="passage">{t("Passage available")}</option><option value="ack">{t("Discusses retraction")}</option><option value="none">{t("No passage")}</option></select></label>
          <label>{t("Layout")}<select value={layout} onChange={(e) => setLayout(e.target.value as "temporal")}><option value="temporal">{t("Temporal radial")}</option><option value="force">{t("Force directed")}</option></select></label>
          <label>{t("Colour by")}<select value={colorBy} onChange={(e) => setColorBy(e.target.value as "relation")}><option value="relation">{t("Relation and status")}</option><option value="field">{t("Discipline")}</option><option value="community">{t("Cluster (Louvain)")}</option></select></label>
          <button aria-pressed={three} onClick={() => setThree(!three)}>3D</button>
          <button onClick={() => (document.fullscreenElement ? document.exitFullscreen() : shell.current?.requestFullscreen())}>{t("Fullscreen")}</button>
        </div>
        <Legend />
        <div className="grid2" style={{ gridTemplateColumns: selected ? undefined : "minmax(0,1fr)", marginTop: ".5rem" }}>
          {three ? <Graph3D paper={paper} filters={filters} /> : <GraphView paper={paper} filters={filters} layout={layout} colorBy={colorBy} selected={selected} onSelect={select} expanded={expanded} />}
          {selected && <aside className="card" aria-live="polite"><button onClick={() => select(null)}>{t("Close")}</button><Inspector paper={paper} id={selected} expanded={expanded} onExpand={expand} /></aside>}
        </div>
        <p className="note">{t("{n} records match the filters; {a} of all shown records discuss retraction in a retrieved passage.", { n: list.length, a: ackSet(paper).size })}</p>
      </Card>
      <Card title={t("Table view")} note={t("The same records as the graph, usable with a keyboard or screen reader.")}>
        <Paged key={JSON.stringify(filters)} items={list} size={15} render={(page) => (
          <div className="table-wrap"><table><thead><tr><th>{t("Title")}</th><th>{t("Published")}</th><th>{t("Time")}</th><th>{t("Discipline")}</th><th>{t("Status")}</th><th /></tr></thead>
            <tbody>{page.map((n) => <tr key={n[0]}><td>{n[2]}</td><td className="mono">{n[3] ?? "—"}</td><td>{t(REL[n[9]])}</td><td>{n[5] ?? "—"}</td><td>{n[10] ? t(STATUS[n[10][0]]?.[0] ?? "Unknown") : "—"}</td><td><button onClick={() => { select(n[0]); shell.current?.scrollIntoView(); }}>{t("Inspect")}</button></td></tr>)}</tbody></table></div>
        )} />
        <p className="note">{t("{n} counted direct citers", { n: fmt(paper.metrics.counted, 0) })}</p>
        <ExportBar paper={paper} filters={{ ...filters }} />
      </Card>
    </div>
  );
}

export default function Page() {
  const { t } = useT();
  return <PaperGate route="network" title={t("Science Ghost Network")} lead={t("The citation neighbourhood of one publication, with filters, clustering and a node inspector.")}>{(p) => <Network paper={p} />}</PaperGate>;
}
