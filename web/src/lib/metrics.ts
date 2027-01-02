/** Mirrors pipeline/sg/analytics.py. Parity is checked against stored pipeline output in tests. */
import { normalizeTitle } from "./normalize";
import type { Flag, Relation, StatusEvent } from "./types";

export const HORIZONS: Record<string, number> = { "6m": 182, "1y": 365, "2y": 730, "5y": 1826, "10y": 3652 };
const DAY = 86_400_000;
const NOTICE = /^\s*(retraction|retraction note|retraction notice|notice of retraction|expression of concern|erratum|correction|corrigendum)\b\s*([:\-–—]|to\b|of\b|for\b|$)/i;

const time = (s: string | null | undefined) => (s && /^\d{4}-\d{2}-\d{2}$/.test(s) ? Date.parse(s + "T00:00:00Z") : NaN);

export function relation(citing: string | null, event: string | null): Relation {
  const c = time(citing), e = time(event);
  if (Number.isNaN(c) || Number.isNaN(e)) return "undated";
  if (c === e || (citing!.endsWith("-01-01") && citing!.slice(0, 4) === event!.slice(0, 4))) return "ambiguous";
  return c > e ? "post" : "pre";
}

export interface Citer { id: string; doi: string | null; title: string; date: string | null; type: string | null; }

export function flagCiters<T extends Citer>(seedId: string, notices: Set<string>, citers: T[], observed: string): (T & { flag: Flag })[] {
  const seen = new Set<string>();
  const order = [...citers].sort((a, b) =>
    Number(a.type === "preprint") - Number(b.type === "preprint") || (a.date ?? "9999").localeCompare(b.date ?? "9999") || a.id.localeCompare(b.id));
  return order.map((c) => {
    let flag: Flag = null;
    if (c.id === seedId) flag = "self";
    else if ((c.doi && notices.has(c.doi)) || c.type === "retraction" || c.type === "erratum" || NOTICE.test(c.title ?? "")) flag = "notice";
    else if (c.date && c.date > observed) flag = "future_dated";
    else {
      const key = normalizeTitle(c.title);
      if (key.length > 30) { if (seen.has(key)) flag = "duplicate_version"; else seen.add(key); }
    }
    return { ...c, flag };
  }).sort((a, b) => (a.date ?? "9999").localeCompare(b.date ?? "9999") || a.id.localeCompare(b.id));
}

export function postShare(pre: number, post: number): number | null { return pre + post ? post / (pre + post) : null; }

export function metrics(published: string | null, event: string | null, citers: { date: string | null; flag?: Flag }[], observed: string) {
  const counted = citers.filter((c) => !c.flag);
  const n = { pre: 0, post: 0, ambiguous: 0, undated: 0 };
  const post: number[] = [];
  for (const c of counted) {
    const r = relation(c.date, event);
    n[r]++;
    if (r === "post") post.push(time(c.date));
  }
  post.sort((a, b) => a - b);
  const e = time(event), obs = time(observed), pub = time(published);
  const exposure = Number.isNaN(e) || Number.isNaN(obs) ? null : (obs - e) / DAY / 365.25;
  const preYears = Number.isNaN(e) || Number.isNaN(pub) ? null : (e - pub) / DAY / 365.25;
  const windows: Record<string, number | null> = {};
  for (const [name, days] of Object.entries(HORIZONS))
    windows[name] = !Number.isNaN(e) && e + days * DAY <= obs ? post.filter((d) => d - e <= days * DAY).length : null;
  const lastFull = Number(observed.slice(0, 4)) - 1;
  const excluded: Record<string, number> = {};
  for (const c of citers) if (c.flag) excluded[c.flag] = (excluded[c.flag] ?? 0) + 1;
  return {
    counted: counted.length, ...n, excluded, post_share: postShare(n.pre, n.post), exposure_years: exposure,
    post_rate: exposure && exposure > 0 ? n.post / exposure : null,
    pre_rate: preYears !== null && preYears >= 0.25 ? n.pre / preYears : null,
    days_to_first_post: post.length ? (post[0] - e) / DAY : null,
    recent_rate: event && Number(event.slice(0, 4)) < lastFull - 1
      ? post.filter((d) => { const y = new Date(d).getUTCFullYear(); return y >= lastFull - 1 && y <= lastFull; }).length / 2 : null,
    windows,
  };
}

/** A paper's retraction date, chosen as the pipeline does: Retraction Watch first, because publisher deposits can carry placeholder dates. */
export function retractionDate(events: StatusEvent[]): string | null {
  const dated = events.filter((e) => e.type === "retraction" && e.date);
  const preferred = ["retraction-watch", "crossref:retraction-watch"].map((s) => dated.filter((e) => e.source === s)).find((l) => l.length);
  return (preferred ?? dated).map((e) => e.date!).sort()[0] ?? null;
}

/** Status as it could have been known on `date` — later notices are not applied backwards. */
export function statusAt(events: StatusEvent[], date: string): string {
  const from = retractionDate(events);
  // A retraction dated before the chosen date is a disagreeing deposit (disclosed in the source notes), not an earlier retraction.
  const past = events.filter((e) => e.date && e.date <= date && !(e.type === "retraction" && from && e.date < from)).sort((a, b) => a.date!.localeCompare(b.date!));
  const types = past.map((e) => e.type);
  const last = (t: string) => types.lastIndexOf(t);
  if (last("reinstatement") > last("retraction")) return "reinstated";
  if (types.includes("retraction")) return "retracted";
  if (types.includes("partial_retraction")) return "partially_retracted";
  if (types.includes("withdrawal")) return "withdrawn";
  if (types.includes("removal")) return "removed";
  if (types.includes("expression_of_concern")) return "expression_of_concern";
  if (types.includes("correction")) return "corrected";
  return "no_notice";
}

/** Shortest citation distance downstream. Edge [a, b] means a cites b. Each node is counted once. */
export function reachable<K>(seed: K, edges: [K, K][], maxDepth: number) {
  const citedBy = new Map<K, K[]>();
  for (const [a, b] of edges) (citedBy.get(b) ?? citedBy.set(b, []).get(b)!).push(a);
  const depth = new Map<K, number>([[seed, 0]]);
  const queue: K[] = [seed];
  for (let i = 0; i < queue.length; i++) {
    const node = queue[i];
    if (depth.get(node)! >= maxDepth) continue;
    for (const child of citedBy.get(node) ?? [])
      if (!depth.has(child)) { depth.set(child, depth.get(node)! + 1); queue.push(child); }
  }
  depth.delete(seed);
  return depth;
}

/** Citation chains from `target` back to the seed: each step is a real "cites" edge. */
export function paths<K>(seed: K, target: K, edges: [K, K][], maxHops = 4, limit = 25): K[][] {
  const cites = new Map<K, K[]>();
  for (const [a, b] of edges) (cites.get(a) ?? cites.set(a, []).get(a)!).push(b);
  const out: K[][] = [];
  const walk = (node: K, path: K[]) => {
    if (out.length >= limit) return;
    if (node === seed) { out.push([...path].reverse()); return; }
    if (path.length > maxHops) return;
    for (const next of cites.get(node) ?? []) if (!path.includes(next)) walk(next, [...path, next]);
  };
  walk(target, [target]);
  return out.sort((a, b) => a.length - b.length);
}
