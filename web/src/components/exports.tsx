"use client";
import { fetchData } from "@/lib/data";
import { allNodes, download, edgeIds, envelope, toBibtex, toCsv, toGexf, toGraphml, type Manifest } from "@/lib/export";
import { useT } from "@/lib/i18n";
import type { Paper } from "@/lib/types";
import { pct } from "./ui";

export function ExportBar({ paper, filters = {} }: { paper: Paper; filters?: Record<string, unknown> }) {
  const { t, lang } = useT();
  const nodes = () => allNodes(paper).map((n, i) => ({ openalex_id: n[0], doi: n[1], title: n[2], published: n[3], type: n[4], field: n[5], venue: n[6], excluded_as: n[8], relation_to_notice: n[9], depth: i < paper.nodes.length ? 1 : 2 }));
  async function make(kind: string) {
    const manifest = await fetchData<Manifest>("manifest.json");
    const env = await envelope(manifest, paper.observed, { seed_doi: paper.doi, lang, ...filters }, { paper: { doi: paper.doi, title: paper.title, status: paper.status, events: paper.events, metrics: paper.metrics }, records: nodes(), edges: edgeIds(paper) }, !!paper.live);
    const base = `science-ghost-${paper.id}-${env.export_id}`;
    const { data, ...meta } = env;
    const header = JSON.stringify(meta);
    if (kind === "json") download(`${base}.json`, JSON.stringify({ ...meta, data }, null, 2), "application/json");
    if (kind === "prov") download(`${base}.provenance.json`, header, "application/json");
    if (kind === "csv") download(`${base}.csv`, toCsv(data.records.map((r) => ({ ...r, export_id: env.export_id, data_observed: env.observed }))), "text/csv");
    if (kind === "graphml") download(`${base}.graphml`, toGraphml(paper).replace("\n<graphml", `\n<!-- ${header.replace(/--/g, "- -")} -->\n<graphml`), "application/xml");
    if (kind === "gexf") download(`${base}.gexf`, toGexf(paper).replace("\n<gexf", `\n<!-- ${header.replace(/--/g, "- -")} -->\n<gexf`), "application/xml");
    if (kind === "bib") download(`${base}.bib`, `% ${header}\n\n` + toBibtex([paper, ...paper.nodes.filter((n) => !n[8]).map((n) => ({ id: n[0], doi: n[1], title: n[2], published: n[3], journal: n[6] ?? "" }))]));
    if (kind === "md") {
      const m = paper.metrics;
      download(`${base}.md`, [
        `# ${t("Publication trace report")}`, "", `**${paper.title}**`, `DOI: ${paper.doi}`, `${t("Status")}: ${paper.status}`, "",
        `## ${t("Status history")}`, ...paper.events.map((e) => `- ${e.date ?? "?"} — ${e.type} (${e.source}${e.notice_doi ? `, ${e.notice_doi}` : ""})`), "",
        `## ${t("Indicators")}`, `- C_pre: ${m.pre}`, `- C_post: ${m.post}`, `- ${t("Date ambiguous")}: ${m.ambiguous}; ${t("Undated")}: ${m.undated}`, `- R_post = C_post / (C_pre + C_post): ${pct(m.post_share)}`, `- λ_post (${t("citations per year after notice")}): ${m.post_rate?.toFixed(2) ?? "—"}`, `- ${t("Explicit retraction acknowledgment")}: ${m.contexts.post_ack_in_text} / ${m.contexts.post_articles} ${t("citing articles with retrievable passages")}`, "",
        `## ${t("Limitations")}`, ...env.limitations.map((l) => `- ${t(l)}`), "",
        `## ${t("Provenance")}`, `- ${t("Export ID")}: ${env.export_id}`, `- ${t("Data observed")}: ${env.observed}`, ...env.sources.map((s) => `- ${s.name} — ${s.url} (${s.terms})`),
      ].join("\n"), "text/markdown");
    }
  }
  const items: [string, string][] = [["csv", "CSV"], ["json", "JSON"], ["graphml", "GraphML"], ["gexf", "GEXF"], ["bib", "BibTeX"], ["md", "Markdown"], ["prov", t("Provenance")]];
  return (
    <div className="row wrap" role="group" aria-label={t("Export")}>
      <span className="note">{t("Export")}:</span>
      {items.map(([k, l]) => <button key={k} onClick={() => void make(k)} data-export={k}>{l}</button>)}
      <button onClick={() => window.print()}>{t("Print or save as PDF")}</button>
    </div>
  );
}
