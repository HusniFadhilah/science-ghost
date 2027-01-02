import type { NodeRow, Paper } from "./types";

/** Spreadsheet formula injection guard: text starting with = + - @ is prefixed. */
const cell = (v: unknown) => {
  let s = v == null ? "" : typeof v === "object" ? JSON.stringify(v) : String(v);
  if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = "'" + s;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
export const toCsv = (rows: Record<string, unknown>[]) => {
  if (!rows.length) return "";
  const head = Object.keys(rows[0]);
  return [head.join(","), ...rows.map((r) => head.map((h) => cell(r[h])).join(","))].join("\n");
};
const xml = (s: unknown) => String(s ?? "").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export const allNodes = (p: Paper): NodeRow[] => [...p.nodes, ...p.second];
export const edgeIds = (p: Paper): [string, string][] => { const ids = [p.id, ...allNodes(p).map((n) => n[0])]; return p.edges.map(([a, b]) => [ids[a], ids[b]]); };

const nodeList = (p: Paper) => [{ id: p.id, doi: p.doi, title: p.title, date: p.published }, ...allNodes(p).map((n) => ({ id: n[0], doi: n[1], title: n[2], date: n[3] }))];

export function toGraphml(p: Paper): string {
  return `<?xml version="1.0" encoding="UTF-8"?>\n<graphml xmlns="http://graphml.graphdrawing.org/xmlns">\n<key id="title" for="node" attr.name="title" attr.type="string"/><key id="doi" for="node" attr.name="doi" attr.type="string"/><key id="date" for="node" attr.name="date" attr.type="string"/>\n<graph edgedefault="directed">\n` +
    nodeList(p).map((n) => `<node id="${xml(n.id)}"><data key="title">${xml(n.title)}</data><data key="doi">${xml(n.doi)}</data><data key="date">${xml(n.date)}</data></node>`).join("\n") + "\n" +
    edgeIds(p).map(([a, b]) => `<edge source="${xml(a)}" target="${xml(b)}"/>`).join("\n") + "\n</graph>\n</graphml>\n";
}
export function toGexf(p: Paper): string {
  return `<?xml version="1.0" encoding="UTF-8"?>\n<gexf xmlns="http://gexf.net/1.3" version="1.3">\n<graph defaultedgetype="directed">\n<nodes>\n` +
    nodeList(p).map((n) => `<node id="${xml(n.id)}" label="${xml(n.title)}"/>`).join("\n") + "\n</nodes>\n<edges>\n" +
    edgeIds(p).map(([a, b], i) => `<edge id="${i}" source="${xml(a)}" target="${xml(b)}"/>`).join("\n") + "\n</edges>\n</graph>\n</gexf>\n";
}
const bib = (s: string) => s.replace(/[{}\\]/g, "").replace(/([%&#_$])/g, "\\$1");
export const toBibtex = (items: { doi: string | null; title: string; authors?: string[]; journal?: string; published?: string | null; id: string }[]) =>
  items.map((p) => `@article{${p.id},\n  title = {${bib(p.title)}},\n` + (p.authors?.length ? `  author = {${p.authors.map(bib).join(" and ")}},\n` : "") +
    (p.journal ? `  journal = {${bib(p.journal)}},\n` : "") + (p.published ? `  year = {${p.published.slice(0, 4)}},\n` : "") + (p.doi ? `  doi = {${p.doi}},\n` : "") + "}").join("\n\n");

export async function exportId(payload: unknown): Promise<string> {
  const data = new TextEncoder().encode(JSON.stringify(payload));
  const hash = await crypto.subtle.digest("SHA-256", data);
  return "sg-" + [...new Uint8Array(hash)].slice(0, 8).map((b) => b.toString(16).padStart(2, "0")).join("");
}

export function download(name: string, content: string, type = "text/plain;charset=utf-8") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export interface Manifest { version: string; built: string; observed: string; seed: number; counts: Record<string, unknown>; sources: { name: string; url: string; terms: string; used_for: string }[]; coverage_gaps: string[]; software: Record<string, string>; context_extraction: { inspected: number; outcomes: Record<string, number> }; source_disagreements: Record<string, number>; }

/** Every export carries its sources, filters, windows, evidence classes and limits. The ID depends only on content. */
export async function envelope<T>(manifest: Manifest, observed: string, filters: Record<string, unknown>, data: T, live = false) {
  const meta = {
    data_version: manifest.version, data_built: manifest.built, observed, retrieval: live ? "live lookup in this browser" : "collected corpus",
    filters, windows_days_after_notice: { "6m": 182, "1y": 365, "2y": 730, "5y": 1826, "10y": 3652 },
    evidence_classes: ["verified publication metadata", "verified retraction notice", "documented citation relationship", "model-classified context", "indirect graph relationship", "computational prediction"],
    sources: manifest.sources, limitations: manifest.coverage_gaps,
    licensing: "Metadata: OpenAlex CC0, Crossref. Retraction records: Retraction Watch via Crossref. Passages only from CC BY / CC0 articles, licence recorded per article.",
  };
  return { export_id: await exportId({ meta, data }), generated: new Date().toISOString(), ...meta, data };
}
