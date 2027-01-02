"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { allNodes, edgeIds } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { statusAt } from "@/lib/metrics";
import type { NodeRow, Paper } from "@/lib/types";
import { STATUS } from "./ui";

export interface GraphFilters { depth: 1 | 2; field: string; context: "any" | "passage" | "ack" | "none"; relation: string; search: string; }
export const DEFAULT_FILTERS: GraphFilters = { depth: 1, field: "", context: "any", relation: "", search: "" };
const PALETTE = ["#60A5FA", "#A78BFA", "#34D399", "#FBBF24", "#F472B6", "#22D3EE", "#FB923C", "#A3E635", "#E879F9", "#94A3B8"];

export const ackSet = (p: Paper) => new Set(p.contexts.filter((c) => c.reference_entry_notes_retraction || c.passages.some((x) => x.labels.includes("retraction_ack"))).map((c) => c.citing_id));

export function visibleNodes(p: Paper, f: GraphFilters, until?: string): NodeRow[] {
  const passage = new Set(p.contexts.map((c) => c.citing_id)), ack = ackSet(p), q = f.search.toLowerCase();
  return (f.depth === 2 ? allNodes(p) : p.nodes).filter((n) =>
    (!until || (!!n[3] && n[3] <= until)) && (!f.field || n[5] === f.field) && (!f.relation || n[9] === f.relation) &&
    (f.context === "any" || (f.context === "passage" ? passage.has(n[0]) : f.context === "ack" ? ack.has(n[0]) : !passage.has(n[0]))) &&
    (!q || n[2].toLowerCase().includes(q) || (n[1] ?? "").includes(q)));
}

const hash = (s: string) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967295; };
const spread = <T,>(a: T[], n: number) => (a.length <= n ? a : Array.from({ length: n }, (_, i) => a[Math.floor((i * a.length) / n)]));

export function Legend() {
  const { t } = useT();
  const items: [string, string][] = [["#F87171", m("Formally retracted publication")], ["#FBBF24", m("Publication with an expression of concern")], ["#60A5FA", m("Directly citing publication")], ["#A78BFA", m("Indirect citation relationship")], ["#94A3B8", m("Insufficient or unknown status, or excluded record")]];
  return <ul className="legend">{items.map(([c, l]) => <li key={l}><i style={{ background: c }} />{t(l)}</li>)}<li><i className="ring" />{t("Citation context explicitly discusses retraction")}</li></ul>;
}

export function GraphView({ paper, filters, until, layout = "temporal", colorBy = "relation", onSelect, selected, highlight, expanded }: {
  paper: Paper; filters: GraphFilters; until?: string; layout?: "temporal" | "force"; colorBy?: "relation" | "field" | "community";
  onSelect?: (id: string) => void; selected?: string | null; highlight?: string[]; expanded?: Set<string>;
}) {
  const { t } = useT();
  const box = useRef<HTMLDivElement>(null);
  const [limit, setLimit] = useState(1200);
  const [failed, setFailed] = useState(false);
  const api = useRef<{ refresh: () => void } | null>(null);
  const state = useRef({ visible: new Set<string>(), selected, highlight, until });

  const all = useMemo(() => {
    const direct = new Set(paper.nodes.map((n) => n[0]));
    let list = filters.depth === 2 ? allNodes(paper) : paper.nodes;
    if (filters.depth === 1 && expanded?.size) {
      const near = new Set(edgeIds(paper).filter(([, b]) => expanded.has(b)).map(([a]) => a));
      list = [...list, ...paper.second.filter((n) => near.has(n[0]))];
    }
    const must = new Set([...paper.contexts.map((c) => c.citing_id), ...(highlight ?? [])]);
    const keep = list.filter((n) => must.has(n[0]));
    const picked = [...keep, ...spread(list.filter((n) => !must.has(n[0])), Math.max(0, limit - keep.length))];
    return { picked, total: list.length, direct };
  }, [paper, filters.depth, expanded, limit, highlight]);

  const visible = useMemo(() => new Set(visibleNodes(paper, { ...filters, depth: 2 }, until).map((n) => n[0])), [paper, filters, until]);
  state.current = { visible, selected, highlight, until };
  useEffect(() => { api.current?.refresh(); }, [visible, selected, highlight, until]);

  useEffect(() => {
    let dead = false, sigma: import("sigma").default | undefined;
    (async () => {
      const [{ default: Graph }, { default: Sigma }, { createNodeBorderProgram }, fa2, louvain] = await Promise.all([
        import("graphology"), import("sigma"), import("@sigma/node-border"), import("graphology-layout-forceatlas2"), import("graphology-communities-louvain")]);
      if (dead || !box.current) return;
      const g = new Graph({ multi: false, type: "directed" });
      const ack = ackSet(paper), dates = all.picked.map((n) => n[3]).filter(Boolean).sort() as string[];
      const t0 = Date.parse(paper.published ?? dates[0] ?? "2000-01-01"), t1 = Date.parse(paper.observed);
      const angle = (d: string | null) => Math.PI / 2 - (d ? Math.min(1, Math.max(0, (Date.parse(d) - t0) / (t1 - t0 || 1))) : 0.99) * Math.PI * 1.9;
      const fields = [...new Set(all.picked.map((n) => n[5] ?? ""))];
      g.addNode(paper.id, { x: 0, y: 0, size: 14, label: paper.title, color: "#F87171", borderColor: "#F87171", type: "border", seed: true });
      for (const n of all.picked) {
        const direct = all.direct.has(n[0]), r = (direct ? 1 : 1.75) + (hash(n[0]) - 0.5) * (direct ? 0.55 : 0.4), a = angle(n[3]) + (hash(n[0] + "a") - 0.5) * 0.08;
        g.addNode(n[0], { x: r * Math.cos(a), y: r * Math.sin(a), size: direct ? 4 : 2.6, label: n[2], direct, field: n[5] ?? "", row: n, type: "border" });
      }
      for (const [a, b] of edgeIds(paper)) if (g.hasNode(a) && g.hasNode(b) && a !== b && !g.hasEdge(a, b)) g.addEdge(a, b, { size: 0.4, type: "arrow" });
      let community: Record<string, number> = {};
      if (colorBy === "community") community = louvain.default(g, { rng: () => 0.5 });
      g.forEachNode((id, at) => {
        if (at.seed) return;
        const n = at.row as NodeRow;
        let color = at.direct ? "#60A5FA" : "#A78BFA";
        if (colorBy === "field") color = PALETTE[fields.indexOf(at.field) % PALETTE.length];
        if (colorBy === "community") color = PALETTE[(community[id] ?? 0) % PALETTE.length];
        if (n[8]) color = "#94A3B8";
        g.mergeNodeAttributes(id, { color, base: color, borderColor: ack.has(id) ? "#34D399" : color, ack: ack.has(id), ...(ack.has(id) ? { size: (at.size as number) * 1.7 } : {}) });
      });
      if (layout === "force") fa2.default.assign(g, { iterations: g.order > 1500 ? 80 : 180, settings: { ...fa2.default.inferSettings(g), barnesHutOptimize: g.order > 400 } });
      const Border = createNodeBorderProgram({ borders: [{ size: { value: 0.28, mode: "relative" }, color: { attribute: "borderColor" } }, { size: { fill: true }, color: { attribute: "color" } }] });
      sigma = new Sigma(g, box.current, {
        nodeProgramClasses: { border: Border }, defaultEdgeColor: "#24304a", labelColor: { color: "#F8FAFC" }, labelRenderedSizeThreshold: 11, renderEdgeLabels: false, allowInvalidContainer: true,
        nodeReducer: (id, data) => {
          const s = state.current, out: Record<string, unknown> = { ...data };
          if (data.seed) {
            const st = statusAt(paper.events, s.until ?? paper.observed);
            out.color = out.borderColor = st === "no_notice" ? "#60A5FA" : (STATUS[st]?.[1] ?? "#94A3B8");
          } else {
            if (!s.visible.has(id)) out.hidden = true;
            const status = (data.row as NodeRow)[10];
            if (status && status[1] && status[1] <= (s.until ?? paper.observed) && colorBy === "relation") { out.color = STATUS[status[0]]?.[1]; if (!data.ack) out.borderColor = out.color; }
          }
          out.label = id === s.selected || data.seed ? String(data.label).slice(0, 80) : "";
          if (id === s.selected) { out.size = (data.size as number) * 2.2; out.forceLabel = true; }
          if (s.highlight?.length && !s.highlight.includes(id)) out.color = out.borderColor = "#1f2a44";
          return out;
        },
        edgeReducer: (e, data) => {
          const [a, b] = g.extremities(e), s = state.current;
          const on = s.highlight?.length ? s.highlight.includes(a) && s.highlight.includes(b) : s.selected && (a === s.selected || b === s.selected);
          const hidden = (a !== paper.id && !s.visible.has(a)) || (b !== paper.id && !s.visible.has(b));
          return { ...data, hidden, color: on ? "#F8FAFC" : "#1a2338", size: on ? 1.6 : 0.4, zIndex: on ? 1 : 0 };
        },
      });
      sigma.on("clickNode", ({ node }) => onSelect?.(node));
      api.current = { refresh: () => sigma?.refresh() };
      (box.current as HTMLDivElement).dataset.ready = String(g.order);
    })().catch((e) => { console.error(e); setFailed(true); });
    return () => { dead = true; api.current = null; sigma?.kill(); };
  }, [paper, all, layout, colorBy, onSelect]);

  return (
    <div className="graph-wrap">
      <div ref={box} className="graph" role="img" aria-label={t("Citation network graph. A table of the same records is available below.")} />
      {failed && <p className="alert">{t("The interactive graph needs WebGL. Use the table view below.")}</p>}
      {all.total > all.picked.length && <p className="note">{t("Drawing {a} of {b} records, sampled evenly over time.", { a: all.picked.length, b: all.total })} <button onClick={() => setLimit(limit * 2)}>{t("Show more")}</button></p>}
    </div>
  );
}

/** Optional 3D view: height is publication date, ring radius is citation depth. */
export function Graph3D({ paper, filters }: { paper: Paper; filters: GraphFilters }) {
  const { t } = useT();
  const box = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let dead = false, cleanup = () => {};
    (async () => {
      const THREE = await import("three");
      const { OrbitControls } = await import("three/examples/jsm/controls/OrbitControls.js");
      const el = box.current;
      if (dead || !el) return;
      const renderer = new THREE.WebGLRenderer({ antialias: true });
      renderer.setSize(el.clientWidth, el.clientHeight); el.appendChild(renderer.domElement);
      const scene = new THREE.Scene(); scene.background = new THREE.Color("#080B14");
      const camera = new THREE.PerspectiveCamera(50, el.clientWidth / el.clientHeight, 0.1, 100); camera.position.set(0, 1.5, 7);
      const controls = new OrbitControls(camera, renderer.domElement);
      const nodes = spread(visibleNodes(paper, filters), 2500), direct = new Set(paper.nodes.map((n) => n[0]));
      const t0 = Date.parse(paper.published ?? "2000-01-01"), t1 = Date.parse(paper.observed);
      const y = (d: string | null) => ((d ? Date.parse(d) : t1) - t0) / (t1 - t0 || 1) * 4 - 2;
      const pos: number[] = [], col: number[] = [], lines: number[] = [], where = new Map<string, [number, number, number]>([[paper.id, [0, y(paper.published), 0]]]);
      for (const n of nodes) {
        const a = hash(n[0]) * Math.PI * 2, r = (direct.has(n[0]) ? 1.6 : 2.7) + (hash(n[0] + "r") - 0.5) * 0.6, p: [number, number, number] = [r * Math.cos(a), y(n[3]), r * Math.sin(a)];
        where.set(n[0], p); pos.push(...p); col.push(...new THREE.Color(n[8] ? "#94A3B8" : n[7] ? "#F87171" : direct.has(n[0]) ? "#60A5FA" : "#A78BFA").toArray());
      }
      for (const [a, b] of edgeIds(paper)) if (b === paper.id && where.has(a)) lines.push(...where.get(a)!, ...where.get(b)!);
      const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
      scene.add(new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.07, vertexColors: true })));
      const lg = new THREE.BufferGeometry(); lg.setAttribute("position", new THREE.Float32BufferAttribute(lines, 3));
      scene.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({ color: "#24304a", transparent: true, opacity: 0.5 })));
      const seed = new THREE.Mesh(new THREE.SphereGeometry(0.13), new THREE.MeshBasicMaterial({ color: "#F87171" })); seed.position.set(0, y(paper.published), 0); scene.add(seed);
      if (paper.retraction) { const ring = new THREE.Mesh(new THREE.TorusGeometry(3.1, 0.012, 8, 90), new THREE.MeshBasicMaterial({ color: "#F87171" })); ring.rotation.x = Math.PI / 2; ring.position.y = y(paper.retraction); scene.add(ring); }
      let frame = 0;
      const loop = () => { controls.update(); renderer.render(scene, camera); frame = requestAnimationFrame(loop); };
      loop();
      cleanup = () => { cancelAnimationFrame(frame); controls.dispose(); renderer.dispose(); renderer.domElement.remove(); };
    })().catch(() => setFailed(true));
    return () => { dead = true; cleanup(); };
  }, [paper, filters]);
  return <div className="graph-wrap"><div ref={box} className="graph" />{failed && <p className="alert">{t("The interactive graph needs WebGL. Use the table view below.")}</p>}<p className="note">{t("Vertical axis: publication date. Coral ring: retraction notice date. Drag to rotate.")}</p></div>;
}
