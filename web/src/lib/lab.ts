import { m } from "./i18n";

export { SLUGS } from "./slugs";
export const LAB_STATUS: Record<string, string> = { "Evaluation completed": m("Evaluation completed"), "Requires manual review": m("Requires manual review") };
/** The interactive page of the main app that belongs to a module. */
export const APP_PAGES: Record<string, [string, string]> = {
  persistence: ["/persistence/", m("Citation Persistence")], references: ["/reference-shield/", m("Reference Shield")],
  pathways: ["/ghost-path/", m("Ghost Path")], claims: ["/claim-trace/", m("Claim Trace")], forecast: ["/forecast/", m("Forecasting")],
};
export const INTENT_LABELS = ["background", "methodological", "supportive", "critical", "neutral", "retraction_acknowledgment", "ambiguous", "unclassifiable"];
export const RELATIONS = ["relies_on", "mentions", "disputes", "unrelated", "cannot_tell"];

export type ModuleCard = { id: string; slug: string; app: string; status: string; title: string; title_id: string; runs: number };
export type LabIndex = {
  program: string; generated: string; modules: ModuleCard[]; overlap: { modules: string; advice: string }[];
  datasets: { id: string; title: string; description: string; licence: string; rows: number | null; columns: number | null }[];
};
export type RunRow = { id: string; module?: string; name: string; status: string; dataset_version: string; seed: number; runtime_s: number; started: string; note: string | null };
export type ModuleData = Omit<ModuleCard, "runs"> & {
  motivation: string; gap: string; rqs: string[]; hypotheses: string[]; data: string; methods: string; baselines: string; config: string;
  splits: string; statistics: string; uncertainty: string; discussion: string; limitations: string[]; figures: string[]; command: string;
  findings: string[]; tables: { name: string; head: string[]; rows: string[][]; total_rows: number }[]; runs: RunRow[];
  audit: { item: string; state: string; note: string }[]; references: { text: string; doi: string }[];
};

/** CSV with every cell quoted; cells that a spreadsheet would run as a formula are prefixed. */
export function csv(head: string[], rows: string[][]): string {
  const cell = (v: string) => `"${(/^[=+\-@\t\r]/.test(v) ? "'" + v : v).replaceAll('"', '""')}"`;
  return [head, ...rows].map((r) => r.map(cell).join(",")).join("\n") + "\n";
}

/** Numeric metrics that differ between two runs, and those present in only one of them. */
export function compareMetrics(a: Record<string, number>, b: Record<string, number>) {
  const keys = [...new Set([...Object.keys(a), ...Object.keys(b)])].sort();
  const changed = keys.filter((k) => k in a && k in b && Math.abs(a[k] - b[k]) > 1e-6);
  return { shared: keys.filter((k) => k in a && k in b).length, changed, onlyOne: keys.filter((k) => !(k in a && k in b)) };
}
