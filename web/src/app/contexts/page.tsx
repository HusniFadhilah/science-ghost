"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { Card, Doi, Evidence, Loading, PageHead, Paged, Stat, pct } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, toCsv } from "@/lib/export";
import { useT } from "@/lib/i18n";
import { classify, RULES_VERSION } from "@/lib/intent";
import { load, remove, save } from "@/lib/store";
import type { FlatContext, Passage, Summary } from "@/lib/types";
import { LABELS, REL } from "@/lib/labels";

interface Annotation { labels: string[]; model: string[]; citing: string; seed: string; pmcid: string; sentence: string; at: string; }
const keyOf = (pmcid: string, sentence: string) => `${pmcid}:${sentence.slice(0, 80)}:${sentence.length}`;

function Sentence({ p }: { p: Passage }) {
  const terms = Object.values(p.matched);
  let parts: (string | { hit: string })[] = [p.sentence];
  for (const term of terms) parts = parts.flatMap((s) => {
    if (typeof s !== "string") return [s];
    const i = s.indexOf(term);
    return i < 0 ? [s] : [s.slice(0, i), { hit: term }, s.slice(i + term.length)];
  });
  return <p>{parts.map((s, i) => (typeof s === "string" ? s : <mark key={i}>{s.hit}</mark>))}</p>;
}

export default function Page() {
  const { t } = useT();
  const all = useData<FlatContext[]>("contexts.json");
  const corpus = useData<Summary[]>("corpus.json").data;
  const [label, setLabel] = useState("");
  const [when, setWhen] = useState("");
  const [seed, setSeed] = useState("");
  const [blind, setBlind] = useState(false);
  const [notes, setNotes] = useState<Record<string, Annotation>>({});
  const [own, setOwn] = useState("");
  useEffect(() => { setNotes(load("annotations", {})); }, []);

  const items = useMemo(() => (all.data ?? []).flatMap((c) => c.passages.map((p) => ({ c, p }))).filter(({ c, p }) => (!label || p.labels.includes(label)) && (!when || c.relation === when) && (!seed || c.seed === seed)), [all.data, label, when, seed]);
  const seeds = useMemo(() => { const ids = new Set((all.data ?? []).map((c) => c.seed)); return (corpus ?? []).filter((p) => ids.has(p.id)).sort((a, b) => a.title.localeCompare(b.title)); }, [all.data, corpus]);

  function annotate(c: FlatContext, p: Passage, l: string, on: boolean) {
    const k = keyOf(c.pmcid, p.sentence), previous = notes[k]?.labels ?? [];
    const labels = on ? [...previous, l] : previous.filter((x) => x !== l);
    const next = { ...notes };
    if (labels.length) next[k] = { labels, model: p.labels, citing: c.citing, seed: c.seed, pmcid: c.pmcid, sentence: p.sentence, at: new Date().toISOString() };
    else delete next[k];
    setNotes(next); save("annotations", next);
  }
  const annotated = Object.values(notes);
  const exact = annotated.filter((a) => [...a.labels].sort().join() === [...a.model].sort().join()).length;
  const perLabel = Object.keys(LABELS).map((l) => {
    const tp = annotated.filter((a) => a.labels.includes(l) && a.model.includes(l)).length, model = annotated.filter((a) => a.model.includes(l)).length, human = annotated.filter((a) => a.labels.includes(l)).length;
    return { l, tp, model, human };
  }).filter((r) => r.model || r.human);
  const tried = own.trim() ? classify(own) : null;

  return (
    <>
      <PageHead title={t("Citation Context Explorer")} lead={t("Sentences in which open-access articles cite a traced publication, labelled by transparent text rules.")} />
      <p className="alert">{t("The classifier has not been evaluated against expert annotations, so no accuracy or probability is reported. Passages come only from CC BY and CC0 articles in PMC, which leans biomedical. “Retraction acknowledgment” means the sentence mentions a retraction, which may concern another paper.")}</p>
      <Card title={t("Passages")}>
        <div className="row wrap end">
          <label>{t("Label")}<select value={label} onChange={(e) => setLabel(e.target.value)}><option value="">{t("All")}</option>{Object.entries(LABELS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></label>
          <label>{t("Time")}<select value={when} onChange={(e) => setWhen(e.target.value)}><option value="">{t("All")}</option>{Object.entries(REL).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></label>
          <label>{t("Traced publication")}<select value={seed} onChange={(e) => setSeed(e.target.value)} style={{ maxWidth: 320 }}><option value="">{t("All")}</option>{seeds.map((p) => <option key={p.id} value={p.id}>{p.title.slice(0, 90)}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={blind} onChange={(e) => setBlind(e.target.checked)} /> {t("Hide model labels while annotating")}</label>
        </div>
        <p className="note">{t("{n} passages match. Rule set {v}.", { n: items.length, v: RULES_VERSION })}</p>
        {!all.data ? <Loading error={all.error} /> : (
          <Paged key={`${label}|${when}|${seed}`} items={items} size={8} render={(page) => <ul className="results">{page.map(({ c, p }) => {
            const k = keyOf(c.pmcid, p.sentence);
            return (
              <li key={c.seed + k} style={{ padding: ".7rem 0" }}>
                <blockquote>{p.before && <p className="dim">{p.before}</p>}<Sentence p={blind ? { ...p, matched: {} } : p} />{p.after && <p className="dim">{p.after}</p>}</blockquote>
                <div className="note">{c.title} · <Doi doi={c.doi} /> · {c.date} · {t(REL[c.relation])} · {p.section ?? "—"} · {c.pmcid} ({c.license}), {t("retrieved")} {c.retrieved} · <Link className="link" href={`/publication/?id=${c.seed}`}>{t("Traced publication")}</Link></div>
                {!blind && <div className="row wrap">{p.labels.map((l) => <span key={l} className="chip">{t(LABELS[l])}</span>)}<Evidence kind={notes[k] ? "manual" : "model"} /></div>}
                <details><summary className="note">{t("Annotate")}{notes[k] ? " ✓" : ""}</summary><div className="row wrap">{Object.entries(LABELS).map(([l, v]) => <label className="check" key={l}><input type="checkbox" checked={notes[k]?.labels.includes(l) ?? false} onChange={(e) => annotate(c, p, l, e.target.checked)} />{t(v)}</label>)}</div></details>
              </li>
            );
          })}</ul>} />
        )}
      </Card>
      <Card title={t("Your annotations")} note={t("Stored only in this browser. “Manually verified” refers to your own judgement.")}>
        <div className="stats">
          <Stat label={t("Annotated passages")} value={annotated.length} />
          <Stat label={t("Exact label-set agreement with rules")} value={annotated.length ? pct(exact / annotated.length) : "—"} sub={t("{a} of {b}; your own sample, not a benchmark", { a: exact, b: annotated.length })} />
        </div>
        {perLabel.length > 0 && <div className="table-wrap"><table><thead><tr><th>{t("Label")}</th><th className="num">{t("Both")}</th><th className="num">{t("Rules")}</th><th className="num">{t("You")}</th></tr></thead><tbody>{perLabel.map((r) => <tr key={r.l}><td>{t(LABELS[r.l])}</td><td className="num">{r.tp}</td><td className="num">{r.model}</td><td className="num">{r.human}</td></tr>)}</tbody></table></div>}
        <div className="row wrap">
          <button disabled={!annotated.length} onClick={() => download("annotations.json", JSON.stringify({ rules: RULES_VERSION, annotations: annotated }, null, 2), "application/json")}>JSON</button>
          <button disabled={!annotated.length} onClick={() => download("annotations.csv", toCsv(annotated.map((a) => ({ ...a, labels: a.labels.join("|"), model: a.model.join("|") }))), "text/csv")}>CSV</button>
          <button disabled={!annotated.length} onClick={() => { setNotes({}); remove("annotations"); }}>{t("Delete my annotations")}</button>
        </div>
      </Card>
      <Card title={t("Try the rules on a sentence")}>
        <textarea aria-label={t("Sentence")} rows={2} value={own} onChange={(e) => setOwn(e.target.value)} />
        {tried && <p>{tried.labels.map((l) => <span key={l} className="chip">{t(LABELS[l])}</span>)} <span className="note">{Object.values(tried.matched).join(" · ") || t("No rule matched.")}</span></p>}
      </Card>
    </>
  );
}
