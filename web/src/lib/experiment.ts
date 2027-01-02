import { bootstrapMedian, median } from "./stats";
import type { Summary } from "./types";

export interface Config { name: string; group_by: "domain" | "oa" | "retraction_year" | "status"; metric: "post_rate" | "post_share" | "five_year" | "days_first" | "counted"; retraction_years: [number, number]; domains: string[]; include_documented_cases: boolean; bootstrap_seed: number; bootstrap_resamples: number; }
export const DEFAULT_CONFIG: Config = { name: "post-notice rate by discipline", group_by: "domain", metric: "post_rate", retraction_years: [2008, 2021], domains: [], include_documented_cases: false, bootstrap_seed: 20261231, bootstrap_resamples: 2000 };
export interface ExperimentResult { config: Config; rows: { group: string; n: number; median: number | null; ci95: [number, number] | null }[]; }

const METRIC: Record<Config["metric"], (p: Summary) => number | null> = {
  post_rate: (p) => p.metrics.post_rate, post_share: (p) => p.metrics.post_share, five_year: (p) => p.metrics.windows["5y"],
  days_first: (p) => p.metrics.days_to_first_post, counted: (p) => p.metrics.counted,
};
const GROUP: Record<Config["group_by"], (p: Summary) => string> = {
  domain: (p) => p.domain ?? "unknown", oa: (p) => (p.oa ? "open access" : "not open access"), retraction_year: (p) => p.retraction?.slice(0, 4) ?? "unknown", status: (p) => p.status,
};

export function runExperiment(config: Config, corpus: Summary[]): ExperimentResult {
  if (!METRIC[config.metric]) throw new Error(`Unknown metric: ${config.metric}`);
  if (!GROUP[config.group_by]) throw new Error(`Unknown group_by: ${config.group_by}`);
  if (!Array.isArray(config.retraction_years) || config.retraction_years.length !== 2) throw new Error("retraction_years must be [from, to]");
  const resamples = Math.min(10000, Math.max(100, config.bootstrap_resamples ?? 2000));
  const groups = new Map<string, number[]>();
  for (const p of [...corpus].sort((a, b) => a.id.localeCompare(b.id))) {
    const year = Number(p.retraction?.slice(0, 4));
    if (p.showcase && !config.include_documented_cases) continue;
    if (year < config.retraction_years[0] || year > config.retraction_years[1]) continue;
    if (config.domains?.length && !config.domains.includes(p.domain ?? "")) continue;
    const v = METRIC[config.metric](p);
    if (v == null) continue;
    const g = GROUP[config.group_by](p);
    (groups.get(g) ?? groups.set(g, []).get(g)!).push(v);
  }
  return { config, rows: [...groups].sort((a, b) => a[0].localeCompare(b[0])).map(([group, v]) => ({ group, n: v.length, median: median(v), ci95: bootstrapMedian(v, resamples, config.bootstrap_seed) })) };
}
