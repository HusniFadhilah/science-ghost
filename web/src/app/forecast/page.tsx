"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { Calibration } from "@/components/charts";
import { useCorpus } from "@/components/search";
import { Card, Evidence, Loading, PageHead, Stat, fmt, pct } from "@/components/ui";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import { normalizeDoi, normalizeTitle } from "@/lib/normalize";

/* eslint-disable @typescript-eslint/no-explicit-any */
function Metrics({ rows, cols }: { rows: [string, Record<string, any>][]; cols: [string, string][] }) {
  const { t } = useT();
  return <div className="table-wrap"><table><thead><tr><th>{t("Model")}</th>{cols.map(([k, l]) => <th key={k} className="num">{l}</th>)}</tr></thead>
    <tbody>{rows.map(([n, v]) => <tr key={n}><td className="mono">{n}</td>{cols.map(([k]) => <td key={k} className="num">{fmt(v[k], 3)}</td>)}</tr>)}</tbody></table></div>;
}

export default function Page() {
  const { t } = useT();
  const models = useData<any>("models.json");
  const corpus = useCorpus().data;
  const params = useSearchParams();
  const [q, setQ] = useState("");
  const [id, setId] = useState(params.get("id") ?? "");
  const d = models.data;
  if (!d) return <><PageHead title={t("Ghost Forecast")} lead="" /><Loading error={models.error} /></>;
  const r = d.results, prediction = id ? d.predictions[id] : null, paper = corpus?.find((p) => p.id === id);
  const key = normalizeTitle(q), doi = normalizeDoi(q);
  const hits = q.length > 2 ? (corpus ?? []).filter((p) => (doi ? p.doi === doi : normalizeTitle(p.title).includes(key))).slice(0, 6) : [];
  const countCols: [string, string][] = [["mae", "MAE"], ["rmse", "RMSE"], ["poisson_deviance", t("Poisson deviance")]];
  const classCols: [string, string][] = [["roc_auc", "ROC-AUC"], ["pr_auc", "PR-AUC"], ["precision", t("Precision")], ["recall", t("Recall")], ["f1", "F1"], ["brier", "Brier"], ["ece", "ECE"]];
  const countRows: [string, any][] = [
    ...Object.entries(r.baselines.count).map(([k, v]: [string, any]) => [k, v.test] as [string, any]),
    ...["tabular", "tabular+graph"].flatMap((set) => Object.entries(r[set].count).map(([k, v]: [string, any]) => [`${set}/${k}`, v.test] as [string, any])),
    ["GraphSAGE", d.gnn.graphsage.ensemble], [t("same network, no edges"), d.gnn.same_network_no_edges.ensemble],
  ];
  const classRows: [string, any][] = [
    ...Object.entries(r.baselines.classification).map(([k, v]: [string, any]) => [k, v.test] as [string, any]),
    ...["tabular", "tabular+graph"].flatMap((set) => Object.entries(r[set].classification).map(([k, v]: [string, any]) => [`${set}/${k}`, v.test] as [string, any])),
  ];
  const [setName, modelName] = d.chosen_classifier.split("/");
  const diff = d.comparison.chosen_vs_last_year;
  return (
    <>
      <PageHead title={t("Ghost Forecast")} lead={t("How well can next year's citations to a retracted paper be predicted? Measured on later years that the models never saw.")} />
      <Card title={t("Forecast for one publication")} note={t("Uses citations up to 31 December {c} to predict calendar year {y}, which is not yet complete in the data. It cannot be checked until that year is fully indexed.", { c: d.config.apply_cutoff, y: d.config.apply_cutoff + 1 })}>
        <label>{t("Find a paper in the corpus (title or DOI)")}<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <ul className="results">{hits.map((p) => <li key={p.id}><button onClick={() => { setId(p.id); setQ(""); }}>{p.title}</button></li>)}</ul>
        {paper && <p className="strong">{paper.title} <Link className="link" href={`/publication/?id=${paper.id}`}>{t("Open")}</Link></p>}
        {id && !prediction && <p className="alert">{t("No forecast: this paper is outside the modelled population.")}</p>}
        {prediction?.abstained && <p className="alert">{t("Abstained")}: {t(prediction.reason)}</p>}
        {prediction && !prediction.abstained && (
          <>
            <div className="stats">
              <Stat label={t("Expected citing works in {y}", { y: prediction.target_year })} value={fmt(prediction.count, 1)} />
              <Stat label={t("90% interval")} value={`${fmt(prediction.lower, 0)}–${fmt(prediction.upper, 0)}`} sub={t("measured test coverage {c}", { c: pct(d.uncertainty.overall.coverage) })} />
              <Stat label={t("Probability of at least one")} value={pct(prediction.p_any, 0)} />
              <Stat label={t("Observed so far in {y}", { y: prediction.target_year })} value={prediction.observed_so_far} sub={t("incomplete")} />
            </div>
            <Evidence kind="prediction" />
          </>
        )}
      </Card>
      <Card title={t("What the test shows")}>
        <div className="stats">
          <Stat label={t("Test rows / papers")} value={`${d.rows.test.n} / ${d.rows.test.papers}`} sub={`${d.config.test_cutoffs[0]}–${d.config.test_cutoffs[1]} → +1`} />
          <Stat label={t("Share with a citation next year")} value={pct(d.rows.test.prevalence)} />
          <Stat label={t("Chosen count model")} value={<span style={{ fontSize: ".8rem" }}>{d.chosen_count_model}</span>} />
          <Stat label={t("MAE change against “same as last year”")} value={fmt(diff.difference, 3)} sub={`95% CI ${fmt(diff.ci95[0], 3)} … ${fmt(diff.ci95[1], 3)}`} />
          <Stat label={t("Time to next citation, C-index")} value={fmt(d.survival.c_index, 3)} sub={`${t("baseline")} ${fmt(d.survival.c_index_baseline_last_year_count, 3)}`} />
        </div>
        <p>{t("Plain reading: the model beats repeating last year's count, by a modest margin. Network features add little or nothing, and the graph neural network does slightly worse than the same network without edges.")}</p>
      </Card>
      <Card title={t("Task B: number of citations next year (test)")}><Metrics rows={countRows} cols={countCols} /></Card>
      <Card title={t("Task A: at least one citation next year (test)")}><Metrics rows={classRows} cols={classCols} /></Card>
      <Card title={t("Graph ablation (MAE with graph features minus without)")}>
        <div className="table-wrap"><table><thead><tr><th>{t("Model")}</th><th className="num">{t("Difference")}</th><th className="num">95% CI</th></tr></thead><tbody>
          {Object.entries(d.comparison.graph_ablation).map(([k, v]: [string, any]) => <tr key={k}><td className="mono">{k}</td><td className="num">{fmt(v.difference, 3)}</td><td className="num">{fmt(v.ci95[0], 3)} … {fmt(v.ci95[1], 3)}</td></tr>)}
          <tr><td className="mono">GraphSAGE − no edges</td><td className="num">{fmt(d.gnn.difference_in_mae_graph_minus_no_edges.difference, 3)}</td><td className="num">{fmt(d.gnn.difference_in_mae_graph_minus_no_edges.ci95[0], 3)} … {fmt(d.gnn.difference_in_mae_graph_minus_no_edges.ci95[1], 3)}</td></tr>
        </tbody></table></div>
        <p className="note">{t("Unseen papers ({n} held out): MAE {a} against {b} for last year's count.", { n: d.comparison.unseen_paper_holdout.held_out_papers, a: fmt(d.comparison.unseen_paper_holdout.mae, 3), b: fmt(d.comparison.unseen_paper_holdout.last_year_baseline_mae, 3) })}</p>
      </Card>
      <div className="grid2">
        <Card title={t("Calibration of the chosen classifier")}><Calibration curve={r[setName].classification[modelName].test.calibration} /></Card>
        <Card title={t("Interval coverage")} note={t("Nominal 90%. Measured coverage is higher, so the intervals are wider than needed.")}>
          <div className="table-wrap"><table><thead><tr><th>{t("Group")}</th><th className="num">{t("Coverage")}</th><th className="num">{t("Mean width")}</th><th className="num">n</th></tr></thead><tbody>
            {[[t("All"), d.uncertainty.overall], ...Object.entries(d.uncertainty.by_domain), ...Object.entries(d.uncertainty.by_cutoff)].map(([k, v]: any) => <tr key={k}><td>{k}</td><td className="num">{pct(v.coverage)}</td><td className="num">{fmt(v.mean_width, 1)}</td><td className="num">{v.n}</td></tr>)}
          </tbody></table></div>
          <p className="note">{t(d.uncertainty.caveat)}</p>
        </Card>
      </div>
      <Card title={t("Not done and known limits")}>
        <ul>{[...d.not_done, ...d.known_limits, d.survival.note].map((x: string) => <li key={x}>{t(x)}</li>)}</ul>
        <p className="note">{t("Split: training cutoffs {a}–{b}, validation {c}–{d}, test {e}–{f}. Seed {s}.", { a: d.config.train_cutoffs[0], b: d.config.train_cutoffs[1], c: d.config.validation_cutoffs[0], d: d.config.validation_cutoffs[1], e: d.config.test_cutoffs[0], f: d.config.test_cutoffs[1], s: d.config.seed })}</p>
      </Card>
    </>
  );
}
