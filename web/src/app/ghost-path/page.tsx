"use client";
import { useMemo, useState } from "react";
import { DEFAULT_FILTERS, GraphView, ackSet, type GraphFilters } from "@/components/graph";
import { PaperGate } from "@/components/paper";
import { Card, Doi, Evidence, Paged } from "@/components/ui";
import { allNodes, edgeIds } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { paths, relation } from "@/lib/metrics";
import type { Paper } from "@/lib/types";
import { LABELS, REL } from "@/lib/labels";

const MODES: [string, string][] = [["all", m("All citation paths")], ["context", m("Paths with a retrieved citation context")], ["ack", m("Paths that acknowledge the retraction")], ["claim", m("Candidate claim-relevant paths (supportive or method wording)")]];

function Paths({ paper }: { paper: Paper }) {
  const { t } = useT();
  const [mode, setMode] = useState("all");
  const [target, setTarget] = useState<string | null>(null);
  const [alt, setAlt] = useState(0);
  const edges = useMemo(() => edgeIds(paper), [paper]);
  const nodes = useMemo(() => new Map(allNodes(paper).map((n) => [n[0], n])), [paper]);
  const allowed = useMemo(() => {
    if (mode === "all") return null;
    if (mode === "ack") return ackSet(paper);
    return new Set(paper.contexts.filter((c) => mode === "context" || c.passages.some((p) => p.labels.includes("supportive") || p.labels.includes("method"))).map((c) => c.citing_id));
  }, [paper, mode]);
  const filtered = useMemo(() => (allowed ? edges.filter(([a, b]) => b !== paper.id || allowed.has(a)) : edges), [edges, allowed, paper.id]);
  const targets = useMemo(() => {
    const direct = new Set(filtered.filter(([, b]) => b === paper.id).map(([a]) => a));
    const two = new Set(filtered.filter(([a, b]) => direct.has(b) && !direct.has(a) && a !== paper.id).map(([a]) => a));
    return [...two, ...direct].map((id) => nodes.get(id)!).filter((n) => n && !n[8] && n[3]).sort((a, b) => Number(direct.has(a[0])) - Number(direct.has(b[0])) || b[3]!.localeCompare(a[3]!));
  }, [filtered, nodes, paper.id]);
  const chosen = targets.some((n) => n[0] === target) ? target! : targets[0]?.[0];
  const found = useMemo(() => (chosen ? paths(paper.id, chosen, filtered, 4) : []), [chosen, filtered, paper.id]);
  const path = found[Math.min(alt, found.length - 1)];
  const highlight = useMemo(() => path ?? [], [path]);
  const filters = useMemo<GraphFilters>(() => ({ ...DEFAULT_FILTERS, depth: 2 }), []);
  return (
    <>
      <Card title={t("Ghost Path")} note={t("Paths are listed in the order of discovery, from the traced publication outwards. Each citation arrow actually points the other way: the later work cites the earlier one. A path is not evidence that any finding was carried along it.")}>
        <label>{t("Mode")}<select value={mode} onChange={(e) => { setMode(e.target.value); setTarget(null); setAlt(0); }}>{MODES.map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></label>
        {!targets.length && <p className="alert">{t("No path meets this mode for this publication. That may only mean no passage could be retrieved.")}</p>}
        {path && (
          <>
            <ol className="results">
              {path.map((id, i) => {
                const node = nodes.get(id), context = i === 1 ? paper.contexts.find((c) => c.citing_id === id) : undefined;
                return (
                  <li key={id} style={{ padding: ".5rem 0" }}>
                    <div className="strong">{i === 0 ? t("Traced publication") : i === path.length - 1 ? t("Later publication") : t("Intermediate publication")}: {id === paper.id ? paper.title : node?.[2]}</div>
                    <div className="note"><Doi doi={id === paper.id ? paper.doi : (node?.[1] ?? null)} /> · <span className="mono">{id === paper.id ? paper.published : node?.[3]}</span>
                      {i > 0 && <> · {t("cites the item above")} · {t(REL[relation(node?.[3] ?? null, paper.retraction)])}</>}</div>
                    {context?.passages.slice(0, 2).map((p, k) => <blockquote key={k}>{p.sentence}<div className="note">{p.labels.map((l) => t(LABELS[l] ?? l)).join(", ")} · {context.pmcid} ({context.license})</div></blockquote>)}
                    {i > 0 && <Evidence kind={i === 1 ? "citation" : "indirect"} />}
                  </li>
                );
              })}
            </ol>
            {found.length > 1 && <div className="row wrap"><span className="note">{t("Alternative paths")}:</span>{found.map((p, i) => <button key={i} aria-pressed={i === alt} onClick={() => setAlt(i)}>{i + 1} ({p.length - 1})</button>)}</div>}
          </>
        )}
        <GraphView paper={paper} filters={filters} highlight={highlight} />
      </Card>
      <Card title={t("Choose a later publication")} note={t("Two-hop endpoints first, then direct citers, newest first.")}>
        <Paged key={mode} size={10} items={targets} render={(page) => <ul className="results">{page.map((n) => <li key={n[0]}><button aria-pressed={n[0] === chosen} onClick={() => { setTarget(n[0]); setAlt(0); }}><span className="mono dim">{n[3]}</span> {n[2]}</button></li>)}</ul>} />
      </Card>
    </>
  );
}
export default function Page() {
  const { t } = useT();
  return <PaperGate route="ghost-path" title={t("Ghost Path")} lead={t("Chains of citations from a retracted publication to later work.")}>{(p) => <Paths paper={p} />}</PaperGate>;
}
