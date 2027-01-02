"use client";
import { useMemo, useState } from "react";
import { FileInput } from "@/components/dropzone";
import { Card, Doi, Evidence, Loading, PageHead, STATUS, Stat, StatusPill } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, exportId, toBibtex, toCsv } from "@/lib/export";
import { useT } from "@/lib/i18n";
import { buildMatcher, type Match } from "@/lib/match";
import { parseReferences } from "@/lib/refparse";
import { ADVICE, METHOD, NO_NOTICE } from "@/lib/shield";
import type { RwIndex } from "@/lib/types";

const EXAMPLE = `[1] Wakefield AJ, et al. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children. The Lancet. https://doi.org/10.1016/S0140-6736(97)11096-0
[2] Mehra MR, Desai SS, Ruschitzka F, Patel AN. (2020). Hydroxychloroquine or chloroquine with or without a macrolide for treatment of COVID-19: a multinational registry analysis. The Lancet. 10.1016/S0140-6736(20)31180-6
[3] Watson JD, Crick FH. (1953). Molecular structure of nucleic acids; a structure for deoxyribose nucleic acid. Nature. 10.1038/171737a0`;

export default function Page() {
  const { t } = useT();
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const [confirmed, setConfirmed] = useState<Record<number, boolean>>({});
  const [live, setLive] = useState<Record<string, string>>({});
  const index = useData<RwIndex>(submitted ? "rw_index.json" : null);
  const matcher = useMemo(() => (index.data ? buildMatcher(index.data) : null), [index.data]);
  const parsed = useMemo(() => (submitted ? parseReferences(submitted) : null), [submitted]);
  const results: Match[] = useMemo(() => (matcher && parsed ? parsed.entries.map((e) => matcher(e, parsed.format === "Text")) : []), [matcher, parsed]);
  const flagged = results.filter((r) => r.candidate && !r.needsReview).length;
  const review = results.filter((r) => r.needsReview).length;

  const run = () => { setConfirmed({}); setLive({}); setSubmitted(text.trim()); };
  const rows = () => results.map((r, i) => ({
    n: i + 1, reference: r.entry.raw, extracted_doi: r.entry.doi, match_method: r.method, model_confidence: r.confidence === null ? "" : r.confidence.toFixed(3), needs_manual_review: r.needsReview, confirmed_by_user: !!confirmed[i],
    matched_title: r.candidate?.title ?? "", matched_doi: r.candidate?.doi ?? "", status: r.candidate?.status ?? "no notice found", notice_date: r.candidate?.date ?? "", notice_doi: r.candidate?.noticeDoi ?? "",
    source: r.candidate ? "Retraction Watch via Crossref" : "", retraction_data_retrieved: index.data?.retrieved ?? "", live_check: r.entry.doi ? (live[r.entry.doi] ?? "") : "",
  }));

  async function report(kind: string) {
    const data = rows(), id = await exportId({ data, retrieved: index.data?.retrieved });
    if (kind === "csv") return download(`reference-shield-${id}.csv`, toCsv(data.map((r) => ({ ...r, export_id: id }))), "text/csv");
    if (kind === "json") return download(`reference-shield-${id}.json`, JSON.stringify({ export_id: id, generated: new Date().toISOString(), retraction_data_retrieved: index.data?.retrieved, source: "Retraction Watch distributed by Crossref", references: data }, null, 2), "application/json");
    if (kind === "bib") return download(`reference-shield-${id}.bib`, `% export ${id}; flagged records only; source: Retraction Watch via Crossref, retrieved ${index.data?.retrieved}\n\n` + toBibtex(results.filter((r) => r.candidate).map((r, i) => ({ id: `flag${i + 1}`, doi: r.candidate!.doi, title: r.candidate!.title }))));
    download(`reference-shield-${id}.md`, [`# ${t("Reference check report")}`, "", `${t("Export ID")}: ${id}`, `${t("Retraction data retrieved")}: ${index.data?.retrieved}`, "",
      ...results.flatMap((r, i) => [`## ${i + 1}. ${r.entry.raw}`, `- ${t("Match")}: ${t(METHOD[r.method])}${r.needsReview ? ` — ${t("needs manual review")}` : ""}`,
        ...(r.candidate ? [`- ${t("Status")}: ${t(STATUS[r.candidate.status]?.[0] ?? "Unknown")} (${r.candidate.date ?? "?"})`, `- ${t("Matched record")}: ${r.candidate.title}; DOI ${r.candidate.doi ?? "—"}; ${t("Notice DOI")} ${r.candidate.noticeDoi ?? "—"}`, `- ${t(ADVICE[r.candidate.status] ?? NO_NOTICE)}`] : [`- ${t(NO_NOTICE)}`]), ""])].join("\n"), "text/markdown");
  }

  async function checkLive() {
    const dois = [...new Set(results.map((r) => r.entry.doi).filter(Boolean) as string[])].slice(0, 100);
    for (const doi of dois) {
      let note: string;
      try {
        const r = await fetch(`https://api.crossref.org/works/${encodeURIComponent(doi)}`);
        if (r.status === 404) note = t("DOI not found in Crossref");
        else if (!r.ok) note = `HTTP ${r.status}`;
        else {
          const w = (await r.json()).message;
          const updates = (w["updated-by"] ?? []).map((u: { type: string }) => u.type);
          note = `${w.title?.[0] ?? ""} — ${updates.length ? [...new Set(updates)].join(", ") : t("no update notice")}`;
        }
      } catch { note = t("Request failed"); }
      setLive((s) => ({ ...s, [doi]: note }));
      await new Promise((res) => setTimeout(res, 250));
    }
  }

  return (
    <>
      <PageHead title={t("Reference Shield")} lead={t("Check a bibliography for retractions, concerns and corrections. Parsing and matching happen on this device; your text is not uploaded and the manuscript is never changed.")} />
      <Card title={t("Your references")} note={t("Plain text, BibTeX, RIS, CSV, Markdown, DOCX or a PDF with selectable text.")}>
        <textarea aria-label={t("Paste references")} rows={9} value={text} onChange={(e) => setText(e.target.value)} placeholder={t("Paste references, one per line, or BibTeX / RIS")} />
        <div className="row wrap end">
          <button className="primary" disabled={!text.trim()} onClick={run}>{t("Check references")}</button>
          <FileInput accept=".txt,.md,.bib,.ris,.csv,.docx,.pdf" onText={(body) => {
            const refs = body.split(/^[ \t#]*(?:references|bibliography|daftar pustaka|works cited)[ \t:]*$/im);
            const chosen = (refs.length > 1 ? refs[refs.length - 1] : body).trim();
            setText(chosen); setConfirmed({}); setLive({}); setSubmitted(chosen);
          }} />
          <button onClick={() => setText(EXAMPLE)}>{t("Load an example of real references")}</button>
          <button onClick={() => { setText(""); setSubmitted(""); setLive({}); }}>{t("Delete from this page")}</button>
        </div>
      </Card>
      {submitted && !index.data && <Loading error={index.error} />}
      {parsed && matcher && (
        <Card title={t("Report")} note={t("Detected format: {f}. Retraction Watch data retrieved {d}. Do not remove a reference on this report alone.", { f: parsed.format, d: index.data!.retrieved })}>
          <div className="stats">
            <Stat label={t("References read")} value={results.length} />
            <Stat label={t("Matched to a notice record")} value={flagged} />
            <Stat label={t("Need manual review")} value={review} />
            <Stat label={t("With a DOI")} value={results.filter((r) => r.entry.doi).length} />
          </div>
          <ol className="results" data-testid="shield-results">
            {results.map((r, i) => (
              <li key={i} style={{ padding: ".6rem 0" }}>
                <div>{r.entry.raw}</div>
                <div className="row wrap"><span className="chip chip-dim">{t(METHOD[r.method])}</span>{r.candidate && <StatusPill status={r.candidate.status} />}{r.needsReview && <span className="chip" style={{ color: "#FBBF24" }}>{t("needs manual review")}</span>}{r.confidence !== null && <span className="chip chip-dim">{t("Model confidence {p}", { p: r.confidence.toFixed(2) })}</span>}{r.candidate && <Evidence kind="notice" />}</div>
                {r.candidate && <div className="note">{t("Matched record")}: {r.candidate.title} · <Doi doi={r.candidate.doi} /> · {t("Notice date")} {r.candidate.date ?? "—"} · {t("Notice DOI")} <Doi doi={r.candidate.noticeDoi} /> · {t("Source")}: Retraction Watch / Crossref</div>}
                {r.alternatives.length > 0 && <div className="note">{t("Other possible records")}: {r.alternatives.map((a) => `${a.title} (${a.doi ?? a.year})`).join("; ")}</div>}
                <div className="note">{t(r.candidate ? (ADVICE[r.candidate.status] ?? NO_NOTICE) : r.entry.doi || r.entry.title ? NO_NOTICE : "Neither a DOI nor a title could be extracted. Check this entry by hand.")}</div>
                {r.needsReview && r.candidate && <label className="check"><input type="checkbox" checked={!!confirmed[i]} onChange={(e) => setConfirmed({ ...confirmed, [i]: e.target.checked })} /> {t("I confirm this is the same publication")}</label>}
                {r.entry.doi && live[r.entry.doi] && <div className="note">Crossref: {live[r.entry.doi]}</div>}
              </li>
            ))}
          </ol>
          <div className="row wrap">
            <span className="note">{t("Export")}:</span>
            {["md", "csv", "json", "bib"].map((k) => <button key={k} data-export={k} onClick={() => void report(k)}>{k === "md" ? "Markdown" : k === "bib" ? "BibTeX" : k.toUpperCase()}</button>)}
            <button onClick={() => window.print()}>{t("Print or save as PDF")}</button>
          </div>
          <p className="note">{t("Optional: resolve the DOIs against Crossref for current titles and update notices. This sends only the DOIs, nothing else.")}</p>
          <button onClick={() => void checkLive()} disabled={!results.some((r) => r.entry.doi)}>{t("Send DOIs to Crossref")}</button>
        </Card>
      )}
    </>
  );
}
