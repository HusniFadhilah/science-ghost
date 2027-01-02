"use client";
import { Card, EVIDENCE, Loading, PageHead } from "@/components/ui";
import { useData } from "@/lib/data";
import type { Manifest } from "@/lib/export";
import { m, useT } from "@/lib/i18n";

const SECTIONS: [string, string[]][] = [
  [m("Sampling"), [m("Retracted research articles with a DOI, retracted 2008–2021, with 10 to 300 OpenAlex citations, drawn at random within broad disciplines with a fixed seed."), m("Eleven widely documented cases were added by hand. They are labelled, and excluded from aggregates, comparisons and models.")]],
  [m("Identity resolution"), [m("Order of preference: DOI, other identifier, exact title with year and first author, exact title, approximate title."), m("Anything below an exact title with year and author is marked for confirmation and never merged automatically.")]],
  [m("Status"), [m("Status comes from dated notices in Retraction Watch and Crossref. Each event is kept with its source; disagreements are reported, not overwritten."), m("For any past date, only notices published by that date are applied.")]],
  [m("Timing"), [m("A citation is dated by the citing work's publication date."), m("Same day as the notice, or a year-only date in the notice year, is ambiguous and excluded from before and after counts.")]],
  [m("Exclusions"), [m("Retraction notices, errata, self-records, future-dated records and duplicate versions of the same work are not counted as citations.")]],
  [m("Indicators"), ["R_post = C_post / (C_pre + C_post)", "λ_post = C_post / T_post", m("T_post is the time in years from the notice to the observation date."), m("A horizon is reported only when the full window has elapsed.")]],
  [m("Citation context"), [m("For open-access CC BY or CC0 citing articles in PMC, the sentence containing the reference marker is located in the article XML."), m("Transparent regular-expression rules assign one or more labels. They have not been evaluated, so no accuracy is claimed.")]],
  [m("Network"), [m("An edge from A to B means A cites B. Downstream counts use the shortest distance and count each work once."), m("Indirect links are proximity, not transmission of findings.")]],
  [m("Comparisons and forecasts"), [m("Controls are matched on journal, year, type and earlier citations. Matching does not remove all differences, so no causal claim is made."), m("Models are trained on earlier years and tested on later ones; preprocessing is fitted on training data only.")]],
  [m("Privacy"), [m("Reference and manuscript files are parsed in your browser. They are not sent anywhere or stored."), m("Live lookup sends the DOI or search words to OpenAlex and Crossref. Nothing else leaves the device."), m("Watchlists, annotations and language choice are kept in this browser and can be deleted from their pages.")]],
];

export default function Page() {
  const { t } = useT();
  const mf = useData<Manifest>("manifest.json");
  return (
    <>
      <PageHead title={t("Sources and Methodology")} lead={t("Where every figure comes from, how it is computed and where it can be wrong.")} />
      {!mf.data ? <Loading error={mf.error} /> : (
        <>
          <Card title={t("Sources")} note={t("Retrieved {d}.", { d: mf.data.observed })}>
            <div className="table-wrap"><table><thead><tr><th>{t("Source")}</th><th>{t("Used for")}</th><th>{t("Terms")}</th></tr></thead><tbody>
              {mf.data.sources.map((s) => <tr key={s.name}><td><a className="link" href={s.url} target="_blank" rel="noreferrer">{s.name}</a></td><td>{t(s.used_for)}</td><td>{t(s.terms)}</td></tr>)}
            </tbody></table></div>
          </Card>
          <Card title={t("Coverage gaps")}><ul>{mf.data.coverage_gaps.map((g) => <li key={g}>{t(g)}</li>)}</ul>
            <p className="note">{t("Passage extraction: {n} articles inspected.", { n: mf.data.context_extraction.inspected })} {Object.entries(mf.data.context_extraction.outcomes).map(([k, v]) => `${k} ${v}`).join(", ")}. {t("Source disagreements")}: {Object.entries(mf.data.source_disagreements).map(([k, v]) => `${k} ${v}`).join(", ")}.</p>
          </Card>
        </>
      )}
      <Card title={t("Evidence classes")}><div className="table-wrap"><table><tbody>{Object.values(EVIDENCE).map(([l, h]) => <tr key={l}><td>{t(l)}</td><td className="dim">{t(h)}</td></tr>)}</tbody></table></div></Card>
      {SECTIONS.map(([title, lines]) => <Card key={title} title={t(title)}>{lines.map((l) => <p key={l}>{t(l)}</p>)}</Card>)}
    </>
  );
}
