"use client";
import { useMemo, useState } from "react";
import { FileInput } from "@/components/dropzone";
import { Card, Doi, Evidence, Loading, PageHead, Stat, StatusPill } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, exportId } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { audit, splitManuscript, type AuditRef } from "@/lib/manuscript";
import { buildMatcher } from "@/lib/match";
import { METHOD } from "@/lib/shield";
import type { RwIndex } from "@/lib/types";
import { LABELS } from "@/lib/labels";

const EXAMPLE = `Introduction

This invented paragraph exists only to show how the audit works [1]. A reported association was later withdrawn from the record when the article was retracted [1]. We follow a standard approach to describing structure [2].

References
[1] Wakefield AJ, et al. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children. The Lancet. 10.1016/S0140-6736(97)11096-0
[2] Watson JD, Crick FH. (1953). Molecular structure of nucleic acids. Nature. 10.1038/171737a0`;

const FLAG = {
  noAck: m("A sentence cites it without mentioning a retraction or concern"),
  reliance: m("Supportive or method wording: check whether a claim depends on it"),
  unused: m("Listed in the bibliography but no in-text marker was linked"),
};
const flags = (r: AuditRef) => [
  r.uses.some((u) => !u.labels.includes("retraction_ack")) && FLAG.noAck,
  r.uses.some((u) => u.labels.includes("supportive") || u.labels.includes("method")) && FLAG.reliance,
  !r.uses.length && FLAG.unused,
].filter(Boolean) as string[];

/** The list number is shown separately, so drop the one typed in the reference. */
const unnumbered = (raw: string) => raw.replace(/^(\[\d{1,4}\]|\d{1,4}[.)])\s+/, "");

export default function Page() {
  const { t } = useT();
  const [text, setText] = useState("");
  const [submitted, setSubmitted] = useState("");
  const index = useData<RwIndex>(submitted ? "rw_index.json" : null);
  const matcher = useMemo(() => (index.data ? buildMatcher(index.data) : null), [index.data]);
  const split = useMemo(() => (submitted ? splitManuscript(submitted) : null), [submitted]);
  const rows = useMemo(() => (split && matcher ? audit(split.body, split.refs).map((r) => ({ ...r, match: matcher(r.entry) })) : []), [split, matcher]);
  const flagged = rows.filter((r) => r.match.candidate);

  async function report() {
    const id = await exportId({ flagged: flagged.map((r) => [r.entry.raw, r.uses.map((u) => u.sentence)]) });
    download(`manuscript-audit-${id}.md`, [`# ${t("Manuscript evidence audit")}`, `${t("Export ID")}: ${id}`, `${t("Retraction data retrieved")}: ${index.data?.retrieved}`, t("Text rules only; every item needs human review."), "",
      ...flagged.flatMap((r) => [`## [${r.n}] ${unnumbered(r.entry.raw)}`, `- ${t("Status")}: ${r.match.candidate!.status} (${r.match.candidate!.date ?? "?"}); ${t(METHOD[r.match.method])}`, ...flags(r).map((f) => `- ${t("Review")}: ${t(f)}`), ...r.uses.map((u) => `> ${u.sentence}\n> (${u.labels.map((l) => t(LABELS[l])).join(", ")})\n`), ""])].join("\n"), "text/markdown");
  }

  return (
    <>
      <PageHead title={t("Manuscript Evidence Audit")} lead={t("Links in-text citation markers to your bibliography and shows the sentences that cite flagged works.")} />
      <p className="alert">{t("Private by design: the file is read and analysed only in this browser. Nothing is sent, logged or stored, and closing the page deletes it.")}</p>
      <Card title={t("Manuscript")} note={t("Needs a heading such as References or Bibliography. Numbered markers like [3] and author–year citations are recognised.")}>
        <textarea aria-label={t("Paste manuscript")} rows={10} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row wrap end">
          <button className="primary" disabled={!text.trim()} onClick={() => setSubmitted(text)}>{t("Audit")}</button>
          <FileInput accept=".txt,.md,.docx,.pdf" onText={(body) => { setText(body); setSubmitted(body); }} />
          <button onClick={() => { setText(EXAMPLE); setSubmitted(""); }}>{t("Load a short example")}</button>
          <button onClick={() => { setText(""); setSubmitted(""); }}>{t("Delete from this page")}</button>
        </div>
      </Card>
      {submitted && !split && <p className="alert">{t("No References or Bibliography heading was found, so the text could not be split.")}</p>}
      {split && !matcher && <Loading error={index.error} />}
      {split && matcher && (
        <Card title={t("Findings")}>
          <div className="stats">
            <Stat label={t("Bibliography entries")} value={rows.length} />
            <Stat label={t("Linked to in-text markers")} value={rows.filter((r) => r.uses.length).length} />
            <Stat label={t("Matched to a notice record")} value={flagged.length} />
          </div>
          {!flagged.length && <p>{t("No bibliography entry matched a notice record. That does not certify the references.")}</p>}
          <ul className="results" data-testid="audit-results">{flagged.map((r) => (
            <li key={r.n} style={{ padding: ".7rem 0" }}>
              <div className="strong">[{r.n}] {unnumbered(r.entry.raw)}</div>
              <div className="row wrap"><StatusPill status={r.match.candidate!.status} /><span className="chip chip-dim">{t(METHOD[r.match.method])}</span><Doi doi={r.match.candidate!.doi} /><Evidence kind="model" /></div>
              <ul>{flags(r).map((f) => <li key={f} style={{ color: "#FBBF24", borderBottom: 0 }}>{t(f)}</li>)}</ul>
              {r.uses.map((u, i) => <blockquote key={i}>{u.sentence}<div className="note">{t("marker")} {u.marker} · {u.labels.map((l) => t(LABELS[l])).join(", ")}</div></blockquote>)}
            </li>))}</ul>
          <button onClick={() => void report()} disabled={!flagged.length}>{t("Download report (Markdown)")}</button>
        </Card>
      )}
    </>
  );
}
