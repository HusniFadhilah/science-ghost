"use client";
import { useEffect, useMemo, useState } from "react";
import { DEFAULT_FILTERS, GraphView, Legend, type GraphFilters } from "@/components/graph";
import { PaperGate } from "@/components/paper";
import { Card, Paged, Stat, StatusPill, fmt } from "@/components/ui";
import { useT } from "@/lib/i18n";
import { relation, statusAt } from "@/lib/metrics";
import type { Paper } from "@/lib/types";

const monthEnd = (index: number) => new Date(Date.UTC(Math.floor(index / 12), (index % 12) + 1, 0)).toISOString().slice(0, 10);
const monthIndex = (d: string) => Number(d.slice(0, 4)) * 12 + Number(d.slice(5, 7)) - 1;

function Machine({ paper }: { paper: Paper }) {
  const { t } = useT();
  const first = monthIndex(paper.published ?? paper.nodes.find((n) => n[3])?.[3] ?? paper.observed), last = monthIndex(paper.observed);
  const [at, setAt] = useState(last);
  const [playing, setPlaying] = useState(false);
  const [depth, setDepth] = useState<1 | 2>(1);
  const filters = useMemo<GraphFilters>(() => ({ ...DEFAULT_FILTERS, depth }), [depth]);
  const until = at >= last ? paper.observed : monthEnd(at);
  useEffect(() => {
    if (!playing) return;
    if (at >= last) { setPlaying(false); return; }
    const id = setTimeout(() => setAt((a) => Math.min(last, a + 3)), 350);
    return () => clearTimeout(id);
  }, [playing, at, last]);

  const counted = useMemo(() => paper.nodes.filter((n) => !n[8]), [paper]);
  const shown = counted.filter((n) => n[3] && n[3] <= until);
  const fresh = counted.filter((n) => n[3] && n[3] <= until && n[3] > monthEnd(at - 12));
  const notice = paper.retraction;
  const compare = (["pre", "post"] as const).map((r) => {
    const set = counted.filter((n) => n[9] === r);
    const fields = new Map<string, number>();
    for (const n of set) if (n[5]) fields.set(n[5], (fields.get(n[5]) ?? 0) + 1);
    return { r, n: set.length, top: [...fields].sort((a, b) => b[1] - a[1]).slice(0, 4) };
  });
  return (
    <>
      <Card title={t("Citation Time Machine")} note={t("Dates are publication dates of the citing works, approximate to what the source records. They are not the date a citation was written or read.")}>
        <div className="row wrap">
          <button className="primary" onClick={() => { if (at >= last) setAt(first); setPlaying(!playing); }}>{playing ? t("Pause") : t("Play")}</button>
          <span className="mono">{until}</span>
          <StatusPill status={statusAt(paper.events, until)} />
          {notice && <><button onClick={() => { setPlaying(false); setAt(monthIndex(notice) - 1); }}>{t("Just before the notice")}</button><button onClick={() => { setPlaying(false); setAt(last); }}>{t("Latest")}</button></>}
          <label className="check"><input type="checkbox" checked={depth === 2} disabled={!paper.second.length} onChange={(e) => setDepth(e.target.checked ? 2 : 1)} /> {t("Include second hop")}</label>
        </div>
        <input type="range" aria-label={t("Timeline")} aria-valuetext={until} min={first} max={last} value={at} onChange={(e) => { setPlaying(false); setAt(Number(e.target.value)); }} />
        <div className="stats">
          <Stat label={t("Direct citing works by this date")} value={shown.length} />
          <Stat label={t("Before notice")} value={notice ? shown.filter((n) => relation(n[3], notice) === "pre").length : shown.length} />
          <Stat label={t("After notice")} value={notice ? shown.filter((n) => relation(n[3], notice) === "post").length : "—"} />
          <Stat label={t("New in the previous 12 months")} value={fresh.length} />
        </div>
        <Legend />
        <GraphView paper={paper} filters={filters} until={until} />
      </Card>
      <div className="grid2">
        <Card title={t("Before and after the notice")} note={notice ? t("Notice date {d}. Same-day and year-only dates are counted as ambiguous and left out here.", { d: notice }) : t("This publication has no retraction date, so no before/after split is made.")}>
          {notice && <div className="table-wrap"><table><thead><tr><th /><th className="num">{t("Works")}</th><th>{t("Most frequent disciplines")}</th></tr></thead><tbody>
            {compare.map((c) => <tr key={c.r}><td>{t(c.r === "pre" ? "Before notice" : "After notice")}</td><td className="num">{c.n}</td><td>{c.top.map(([f, n]) => `${f} (${n})`).join(", ") || "—"}</td></tr>)}
          </tbody></table></div>}
        </Card>
        <Card title={t("Horizons after the notice")} note={t("A horizon is shown only when the whole window has already passed.")}>
          <div className="table-wrap"><table><thead><tr><th>{t("Window")}</th><th className="num">{t("Citing works")}</th></tr></thead><tbody>
            {Object.entries(paper.metrics.windows).map(([w, v]) => <tr key={w}><td className="mono">{w}</td><td className="num">{v == null ? t("not yet observable") : fmt(v, 0)}</td></tr>)}
          </tbody></table></div>
        </Card>
      </div>
      <Card title={t("Newly observed citation links")} note={t("Links whose citing work is dated in the 12 months up to the slider position.")}>
        <Paged key={at} size={10} items={[...fresh].reverse()} render={(page) => <ul className="results">{page.map((n) => <li key={n[0]}><span className="mono dim">{n[3]}</span> {n[2]} <span className="dim">→ {t("cites the traced publication")}</span></li>)}</ul>} />
      </Card>
    </>
  );
}

export default function Page() {
  const { t } = useT();
  return <PaperGate route="time-machine" title={t("Citation Time Machine")} lead={t("Replay the citation neighbourhood month by month, without applying later status to earlier dates.")}>{(p) => <Machine paper={p} />}</PaperGate>;
}
