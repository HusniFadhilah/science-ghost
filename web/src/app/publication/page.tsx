"use client";
import { YearChart } from "@/components/charts";
import { ExportBar } from "@/components/exports";
import { PaperGate } from "@/components/paper";
import { Card, Doi, Evidence, STATUS, Stat, fmt, pct } from "@/components/ui";
import { addToWatchlist } from "@/lib/watchlist";
import { allNodes, edgeIds } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { reachable, statusAt } from "@/lib/metrics";
import type { Paper } from "@/lib/types";
import { useMemo, useState } from "react";

const EVENT: Record<string, string> = {
  retraction: m("Retraction"), partial_retraction: m("Partial retraction"), expression_of_concern: m("Expression of concern"), correction: m("Correction"),
  withdrawal: m("Withdrawal"), removal: m("Removal"), reinstatement: m("Reinstatement"), erratum: m("Erratum"), corrigendum: m("Corrigendum"),
};

function Overview({ paper }: { paper: Paper }) {
  const { t } = useT();
  const k = paper.metrics;
  const [saved, setSaved] = useState("");
  const down = useMemo(() => reachable(paper.id, edgeIds(paper), 3).size, [paper]);
  return (
    <>
      <Card title={t("Status history")} note={t("Each notice is listed with its own date and source. A notice does not by itself establish misconduct, and later notices are never applied to earlier periods.")}>
        {paper.events.length === 0 ? <p>{t("No retraction, correction or concern notice was found in the sources checked. This is not proof that none exists.")}</p> : (
          <div className="table-wrap"><table><thead><tr><th>{t("Date")}</th><th>{t("Notice")}</th><th>{t("Source")}</th><th>{t("Notice DOI")}</th><th>{t("Status from this date")}</th></tr></thead>
            <tbody>{paper.events.map((e, i) => (
              <tr key={i}><td className="mono">{e.date ?? "—"}</td><td>{t(EVENT[e.type] ?? e.type)}{e.reasons.length > 0 && <div className="note">{t("Reasons as recorded")}: {e.reasons.join("; ")}</div>}</td>
                <td className="mono">{e.source}</td><td><Doi doi={e.notice_doi} /></td><td>{e.date ? t(STATUS[statusAt(paper.events, e.date)]?.[0] ?? "Unknown") : "—"}</td></tr>))}</tbody></table></div>
        )}
        {paper.source_notes.map((n) => <p key={n} className="alert">{t(n)}</p>)}
        <p className="note">{t("Identity: matched on DOI. Notice records are kept separate from the publication itself.")}</p>
      </Card>

      <Card title={t("Indicators")} note={t("Observed up to {date}. Based on publication dates of citing works known to OpenAlex.", { date: paper.observed })}>
        <div className="stats">
          <Stat label={`C_pre · ${t("Before notice")}`} value={k.pre} />
          <Stat label={`C_post · ${t("After notice")}`} value={k.post} sub={t("{a} ambiguous, {b} undated", { a: k.ambiguous, b: k.undated })} />
          <Stat label="R_post = C_post / (C_pre + C_post)" value={pct(k.post_share)} sub={`${k.post} / ${k.pre + k.post}`} />
          <Stat label="λ_post = C_post / T_post" value={fmt(k.post_rate, 2)} sub={`T_post = ${fmt(k.exposure_years, 2)} ${t("years")}`} />
          <Stat label={t("Days to first citation after notice")} value={fmt(k.days_to_first_post, 0)} />
          <Stat label={t("Recent rate (last two full years)")} value={fmt(k.recent_rate, 1)} sub={t("per year")} />
          <Stat label={t("Direct citing works counted")} value={k.counted} sub={t("OpenAlex reports {n}", { n: paper.reported_total })} />
          <Stat label={t("Reachable downstream works")} value={down} sub={k.second_hop ? t("Partial: {a} of {b} direct citers expanded", { a: k.second_hop.parents_expanded, b: k.second_hop.parents_total }) : t("Direct citers only")} />
          <Stat label={t("Explicit retraction acknowledgment")} value={pct(k.contexts.ack_rate)} sub={`${k.contexts.post_ack_in_text} / ${k.contexts.post_articles} ${t("articles with passages")}`} />
        </div>
        <p className="note">{t("Excluded from counts")}: {Object.entries(k.excluded).map(([a, b]) => `${a} ${b}`).join(", ") || t("none")}. {t("Acknowledgment is measured only where an open-access passage could be retrieved, and only within the cited sentence.")}</p>
        <div className="row wrap"><Evidence kind="citation" /><Evidence kind="notice" />{paper.contexts.length > 0 && <Evidence kind="model" />}{!paper.retraction && <Evidence kind="insufficient" />}</div>
      </Card>

      <Card title={t("Citations by publication year")}><YearChart yearly={paper.yearly} retraction={paper.retraction} /></Card>
      <Card title={t("Export and follow")}>
        <ExportBar paper={paper} />
        <p><button onClick={() => setSaved(addToWatchlist({ doi: paper.doi, title: paper.title, status: paper.status, events: paper.events.length, citers: allNodes(paper).slice(0, paper.nodes.length).map((n) => n[0]), checked: paper.observed }) ? t("Added to your watchlist on this device.") : t("This browser does not allow saving."))}>{t("Add to watchlist")}</button> <span className="note" role="status">{saved}</span></p>
      </Card>
    </>
  );
}

export default function Page() {
  const { t } = useT();
  return <PaperGate route="publication" title={t("Publication Explorer")} lead={t("Metadata, status history, indicators and exports for one publication.")}>{(p) => <Overview paper={p} />}</PaperGate>;
}
