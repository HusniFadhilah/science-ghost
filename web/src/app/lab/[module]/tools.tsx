"use client";
import { useEffect, useState } from "react";
import { Card, Doi, Loading, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { download } from "@/lib/export";
import { m, useT } from "@/lib/i18n";
import { INTENT_LABELS, RELATIONS, csv } from "@/lib/lab";
import { load, save } from "@/lib/store";

const NAMES: Record<string, string> = {
  background: m("background"), methodological: m("methodological"), supportive: m("supportive"), critical: m("critical"), neutral: m("neutral"),
  retraction_acknowledgment: m("acknowledges the retraction"), ambiguous: m("ambiguous"), unclassifiable: m("unclassifiable"),
  relies_on: m("relies on the claim"), mentions: m("only mentions it"), disputes: m("disputes it"), unrelated: m("unrelated"), cannot_tell: m("cannot tell"),
};

type Passage = { passage_id: string; section: string; before: string; sentence: string; after: string; retraction_date: string; citing_date: string; license: string };
type Claim = { passage_id: string; claim_id: string; claim: string; before: string; sentence: string; after: string; license: string; claim_license: string };
type Judgement = { labels: string[]; note: string };

function useJudgements(key: string) {
  const [all, set] = useState<Record<string, Judgement>>({});
  useEffect(() => { set(load(key, {})); }, [key]);
  const put = (id: string, j: Judgement) => { const next = { ...all, [id]: j }; set(next); save(key, next); };
  return { all, put, done: Object.values(all).filter((j) => j.labels.length).length };
}
const Source = ({ id, license }: { id: string; license: string }) => {
  const pmc = id.split(":")[0];
  return <p className="note"><a className="link" href={`https://pmc.ncbi.nlm.nih.gov/articles/${pmc}/`} target="_blank" rel="noreferrer">{pmc}</a> · {license.toUpperCase()}</p>;
};
function Nav({ i, n, go }: { i: number; n: number; go: (i: number) => void }) {
  const { t } = useT();
  return <div className="row pager"><button disabled={i === 0} onClick={() => go(i - 1)}>{t("Previous")}</button>
    <span className="mono dim">{i + 1} / {n}</span><button disabled={i >= n - 1} onClick={() => go(i + 1)}>{t("Next")}</button></div>;
}

export function IntentInspector() {
  const { t } = useT();
  const { data, error } = useData<Passage[]>("lab/intent_sample.json");
  const [i, setI] = useState(0);
  const { all, put, done } = useJudgements("intent-annotation");
  if (!data) return <Loading error={error} />;
  const p = data[i], j = all[p.passage_id] ?? { labels: [], note: "" };
  const toggle = (l: string) => put(p.passage_id, { ...j, labels: j.labels.includes(l) ? j.labels.filter((x) => x !== l) : [...j.labels, l] });
  const exportCsv = () => download("annotator.csv", csv(
    ["passage_id", "section", "before", "sentence", "after", "retraction_date", "citing_date", "license", "labels", "annotator_note"],
    data.map((r) => [r.passage_id, r.section, r.before, r.sentence, r.after, r.retraction_date, r.citing_date, r.license, (all[r.passage_id]?.labels ?? []).join("|"), all[r.passage_id]?.note ?? ""])), "text/csv");
  return (
    <Card title={t("Manual annotation")} note={t("No model label is shown, so that your judgement stays independent. Answers stay in this browser until you export them.")}>
      <Nav i={i} n={data.length} go={setI} />
      <p className="note">{p.section || "—"} · {t("retracted {a}, citing paper dated {b}", { a: p.retraction_date, b: p.citing_date })}</p>
      <blockquote><span className="dim">{p.before} </span><mark>{p.sentence}</mark><span className="dim"> {p.after}</span></blockquote>
      <Source id={p.passage_id} license={p.license} />
      <div className="row wrap">{INTENT_LABELS.map((l) => <label key={l} className="row"><input type="checkbox" checked={j.labels.includes(l)} onChange={() => toggle(l)} />{t(NAMES[l])}</label>)}</div>
      <textarea aria-label={t("Note")} placeholder={t("Note")} rows={2} value={j.note} onChange={(e) => put(p.passage_id, { ...j, note: e.target.value })} />
      <div className="row wrap"><button className="primary" onClick={exportCsv}>{t("Export annotations (CSV)")}</button>
        <a className="link" href={`${process.env.NEXT_PUBLIC_BASE_PATH ?? ""}/data/lab/files/annotation_guidelines.md`} download>{t("Annotation guidelines")}</a>
        <span className="note">{t("{a} of {b} labelled", { a: done, b: data.length })}</span></div>
    </Card>
  );
}

export function ClaimReview() {
  const { t } = useT();
  const { data, error } = useData<Claim[]>("lab/claim_review.json");
  const [i, setI] = useState(0);
  const { all, put, done } = useJudgements("claim-review");
  if (!data) return <Loading error={error} />;
  const p = data[i], key = `${p.passage_id}|${p.claim_id}`, j = all[key] ?? { labels: [], note: "" };
  const exportCsv = () => download("claim_review.csv", csv(
    ["passage_id", "claim_id", "claim", "sentence", "relation_reviewer", "notes"],
    data.map((r) => { const x = all[`${r.passage_id}|${r.claim_id}`]; return [r.passage_id, r.claim_id, r.claim, r.sentence, x?.labels[0] ?? "", x?.note ?? ""]; })), "text/csv");
  return (
    <Card title={t("Claim link review")} note={t("Each pair was proposed by text similarity and is unverified. Only pairs whose claim and passage have a reusable licence are shown.")}>
      <Nav i={i} n={data.length} go={setI} />
      <p><strong>{t("Claim from the retracted paper")}</strong> <span className="chip chip-dim">{p.claim_license.toUpperCase()}</span></p>
      <blockquote>{p.claim}</blockquote>
      <p className="note"><Doi doi={p.claim_id.split("#")[0]} /></p>
      <p><strong>{t("Sentence that cites the paper")}</strong></p>
      <blockquote><span className="dim">{p.before} </span><mark>{p.sentence}</mark><span className="dim"> {p.after}</span></blockquote>
      <Source id={p.passage_id} license={p.license} />
      <div className="row wrap">{RELATIONS.map((l) => <label key={l} className="row"><input type="radio" name="relation" checked={j.labels[0] === l} onChange={() => put(key, { ...j, labels: [l] })} />{t(NAMES[l])}</label>)}</div>
      <textarea aria-label={t("Note")} placeholder={t("Note")} rows={2} value={j.note} onChange={(e) => put(key, { ...j, note: e.target.value })} />
      <div className="row wrap"><button className="primary" onClick={exportCsv}>{t("Export annotations (CSV)")}</button><span className="note">{t("{a} of {b} labelled", { a: done, b: data.length })}</span></div>
    </Card>
  );
}

type Alert = { doi: string; title: string; domain: string; cutoff: string; score: number; low: number; high: number; observed: number; inputs: Record<string, number> };
type Cell = { outcome: string; offset_months: number; horizon_months: number; model: string; feature_set: string; model_version: string; n_features: number; refits: number; alerts: Alert[] };
const CELL_NAMES: Record<string, string> = {
  "sustained@0": m("Sustained citation, at retraction"), "elevated@0": m("Elevated citation, at retraction"), "elevated@6": m("Elevated citation, six months after"),
};
const INPUTS: Record<string, string> = {
  pre_total: m("citations before retraction"), n_total: m("citations up to cutoff"), n_12m: m("citations, last 12 months"),
  publication_age: m("years since publication"), years_since_retraction: m("years since retraction"),
};

export function Alerts() {
  const { t } = useT();
  const { data, error } = useData<Record<string, Cell>>("lab/alerts.json");
  const [key, setKey] = useState("elevated@0");
  const [i, setI] = useState(0);
  if (!data) return <Loading error={error} />;
  const c = data[key], a = c.alerts[Math.min(i, c.alerts.length - 1)];
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  return (
    <Card title={t("Alert records")} note={t("Retrospective alerts on the test period, listed by date and not ranked by risk. Not a live monitor, and never a statement about any person.")}>
      <select aria-label={t("Outcome")} value={key} onChange={(e) => { setKey(e.target.value); setI(0); }}>{Object.keys(data).map((k) => <option key={k} value={k}>{t(CELL_NAMES[k] ?? k)}</option>)}</select>
      <Nav i={Math.min(i, c.alerts.length - 1)} n={c.alerts.length} go={setI} />
      <p><strong>{a.title}</strong></p><p className="note"><Doi doi={a.doi} /> · {a.domain}</p>
      <div className="table-wrap"><table><tbody>
        <tr><th>{t("Cutoff")}</th><td className="mono">{a.cutoff}</td></tr>
        <tr><th>{t("Horizon")}</th><td>{t("{n} months", { n: c.horizon_months })}</td></tr>
        <tr><th>{t("Estimated probability")}</th><td className="mono">{pct(a.score)}</td></tr>
        <tr><th>{t("Model instability (90% over refits)")}</th><td className="mono">{pct(a.low)} – {pct(a.high)}</td></tr>
        <tr><th>{t("Observed outcome")}</th><td>{a.observed ? t("occurred") : t("did not occur")}</td></tr>
        <tr><th>{t("Model version")}</th><td className="mono">{c.model} · {c.feature_set.replaceAll("_", " ")} · {c.model_version}</td></tr>
        {Object.entries(a.inputs).map(([k, v]) => <tr key={k}><th>{t(INPUTS[k] ?? k)}</th><td className="mono">{fmt(v, 1)}</td></tr>)}
      </tbody></table></div>
      <p className="note">{t("The inputs are some of the {n} features the model used; they are not an explanation of cause. The interval does not cover all uncertainty about the outcome.", { n: c.n_features })}</p>
    </Card>
  );
}
