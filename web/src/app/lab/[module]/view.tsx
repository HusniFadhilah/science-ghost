"use client";
import Link from "next/link";
import { useState } from "react";
import { Card, Loading, PageHead } from "@/components/ui";
import { useData } from "@/lib/data";
import { m, useT } from "@/lib/i18n";
import { APP_PAGES, LAB_STATUS, type ModuleData } from "@/lib/lab";
import { Alerts, ClaimReview, IntentInspector } from "./tools";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const TABS = [["overview", m("Overview")], ["method", m("Data and method")], ["results", m("Results")], ["repro", m("Reproducibility")], ["paper", m("Manuscript")]] as const;
const List = ({ items }: { items: string[] }) => <ul>{items.map((x) => <li key={x}>{x}</li>)}</ul>;
const File = ({ name, label }: { name: string; label: string }) => <a className="button" href={`${BASE}/data/lab/files/${name}`} download>{label}</a>;

export default function ModuleView({ slug }: { slug: string }) {
  const { t, lang } = useT();
  const { data: d, error } = useData<ModuleData>(`lab/${slug}.json`);
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("overview");
  if (!d) return <Loading error={error} />;
  const app = APP_PAGES[slug], stem = `module_${d.id}`;
  return (
    <>
      <PageHead title={`${d.id} · ${d.app}`} lead={lang === "id" ? d.title_id : d.title}>
        <div className="row wrap"><span className={`chip ${d.status.startsWith("Requires") ? "chip-dim" : ""}`}>{t(LAB_STATUS[d.status] ?? d.status)}</span>
          <Link className="link" href="/lab/">{t("All modules")}</Link>{app && <Link className="link" href={app[0]}>{t("Open the tool: {name}", { name: t(app[1]) })}</Link>}</div>
        {lang === "id" && <p className="note">{t("The scientific text of the modules is in English.")}</p>}
      </PageHead>
      <div className="row wrap" role="group" aria-label={t("Section")}>{TABS.map(([k, label]) => <button key={k} aria-pressed={tab === k} onClick={() => setTab(k)}>{t(label)}</button>)}</div>
      {tab === "overview" && <>
        <Card title={t("Key findings")}><List items={d.findings} /></Card>
        {slug === "intent" && <IntentInspector />}
        {slug === "claims" && <ClaimReview />}
        {slug === "early-warning" && <Alerts />}
        <Card title={t("Motivation and research gap")}><p>{d.motivation}</p><p>{d.gap}</p></Card>
        <Card title={t("Research questions")}><List items={d.rqs} /></Card>
        <Card title={t("Hypotheses")} note={t("Written after the analyses were run, not preregistered: read them as exploratory.")}><List items={d.hypotheses} /></Card>
      </>}
      {tab === "method" && <>
        {([[m("Data"), d.data], [m("Methods"), d.methods], [m("Baselines"), d.baselines], [m("Experiment configuration"), d.config], [m("Splits and leakage control"), d.splits],
          [m("Statistical evaluation"), d.statistics], [m("Uncertainty"), d.uncertainty]] as const).map(([k, v]) => <Card key={k} title={t(k)}><p>{v}</p></Card>)}
        <Card title={t("Command")}><pre className="mono" style={{ overflowX: "auto" }}>{d.command}</pre></Card>
      </>}
      {tab === "results" && <>
        {d.figures.map((f) => <Card key={f}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={`${BASE}/data/lab/figures/${f}.svg`} alt={f.split("_").slice(1).join(" ")} style={{ width: "100%", height: "auto", background: "#fff", borderRadius: 8 }} />
          <div className="row wrap"><a className="link" href={`${BASE}/data/lab/figures/${f}.svg`} download>SVG</a><a className="link" href={`${BASE}/data/lab/figures/${f}.png`} download>PNG</a></div>
        </Card>)}
        {d.tables.map((tb) => <Card key={tb.name} title={tb.name.split("_").slice(1).join(" ")}>
          <div className="table-wrap"><table><thead><tr>{tb.head.map((h) => <th key={h}>{h.replaceAll("_", " ")}</th>)}</tr></thead>
            <tbody>{tb.rows.map((r, i) => <tr key={i}>{r.map((c, k) => <td key={k}>{c}</td>)}</tr>)}</tbody></table></div>
          <a className="link" href={`${BASE}/data/lab/files/${tb.name}.csv`} download>{t("Full table (CSV)")}</a>
        </Card>)}
        <Card title={t("Interpretation")}><p>{d.discussion}</p></Card>
        <Card title={t("Limitations")}><List items={d.limitations} /></Card>
      </>}
      {tab === "repro" && <>
        <Card title={t("Audit")}><div className="table-wrap"><table><thead><tr><th>{t("Check")}</th><th>{t("State")}</th><th>{t("Evidence")}</th></tr></thead>
          <tbody>{d.audit.map((a) => <tr key={a.item}><td>{a.item}</td><td><span className={`chip ${a.state === "pass" ? "" : "chip-dim"}`}>{a.state}</span></td><td>{a.note}</td></tr>)}</tbody></table></div>
          <File name={`${stem}_audit.md`} label={t("Audit report")} /></Card>
        <Card title={t("Experiment runs")}><div className="table-wrap"><table><thead><tr><th>{t("Run")}</th><th>{t("State")}</th><th className="num">s</th></tr></thead>
          <tbody>{d.runs.map((r) => <tr key={r.id}><td className="mono">{r.id}{r.note && <p className="note">{r.note}</p>}</td><td>{r.status}</td><td className="num">{r.runtime_s}</td></tr>)}</tbody></table></div>
          <Link className="link" href="/lab/registry/">{t("Compare runs in the registry")}</Link></Card>
      </>}
      {tab === "paper" && <>
        <Card title={t("Manuscript workspace")}><p>{t("A draft has been generated from the logged runs. It is not published here; it stays with the project files.")}</p></Card>
        <Card title={t("References")}><ol>{d.references.map((r) => <li key={r.doi}>{r.text.split("https://doi.org/")[0]}<a className="link" href={`https://doi.org/${r.doi}`} target="_blank" rel="noreferrer">{r.doi}</a></li>)}</ol></Card>
      </>}
    </>
  );
}
