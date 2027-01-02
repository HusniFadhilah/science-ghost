"use client";
import { useState } from "react";
import { useCorpus } from "@/components/search";
import { Card, Loading, PageHead, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { download, exportId, type Manifest } from "@/lib/export";
import { useT } from "@/lib/i18n";
import Modules from "./modules";
import { runExperiment, DEFAULT_CONFIG, type ExperimentResult } from "@/lib/experiment";

export default function Page() {
  const { t } = useT();
  const corpus = useCorpus();
  const manifest = useData<Manifest>("manifest.json").data;
  const [text, setText] = useState(JSON.stringify(DEFAULT_CONFIG, null, 2));
  const [result, setResult] = useState<(ExperimentResult & { id: string }) | null>(null);
  const [error, setError] = useState("");
  async function run() {
    setError(""); setResult(null);
    try {
      const config = JSON.parse(text);
      const out = runExperiment(config, corpus.data!);
      setResult({ ...out, id: await exportId({ config, data_version: manifest?.version, built: manifest?.built, rows: out.rows }) });
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }
  return (
    <>
      <PageHead title={t("Research Laboratory")} lead={t("Ten research modules with their real status, and a small experiment runner over the corpus.")} />
      <Modules />
      <Card title={t("Experiment configuration (JSON)")} note={t("group_by: domain, oa, retraction_year or status. metric: post_rate, post_share, five_year, days_first or counted. The same configuration and data give the same result and ID.")}>
        <textarea aria-label={t("Configuration")} rows={13} value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row wrap end">
          <button className="primary" disabled={!corpus.data || !manifest} onClick={() => void run()}>{t("Run")}</button>
          <label>{t("Load a configuration file")}<input type="file" accept=".json" onChange={async (e) => { const f = e.target.files?.[0]; if (f) setText(await f.text()); }} /></label>
          <button onClick={() => download("experiment-config.json", text, "application/json")}>{t("Download configuration")}</button>
        </div>
        {error && <p className="alert" role="alert">{error}</p>}
        {!corpus.data && <Loading error={corpus.error} />}
      </Card>
      {result && (
        <Card title={t("Result {id}", { id: result.id })}>
          <div className="table-wrap"><table><thead><tr><th>{t("Group")}</th><th className="num">n</th><th className="num">{t("Median")}</th><th className="num">95% CI</th></tr></thead><tbody>
            {result.rows.map((r) => <tr key={r.group}><td>{r.group}</td><td className="num">{r.n}</td><td className="num">{fmt(r.median, 3)}</td><td className="num">{r.ci95 ? `${fmt(r.ci95[0], 3)}–${fmt(r.ci95[1], 3)}` : "—"}</td></tr>)}
          </tbody></table></div>
          <button onClick={() => download(`experiment-${result.id}.json`, JSON.stringify({ export_id: result.id, config: result.config, data_version: manifest?.version, data_built: manifest?.built, observed: manifest?.observed, sources: manifest?.sources, limitations: manifest?.coverage_gaps, rows: result.rows }, null, 2), "application/json")}>{t("Download result with provenance")}</button>
        </Card>
      )}
      <Card title={t("Model experiments")} note={t("Training runs happen outside the browser. These commands reproduce the published results from the project folder.")}>
        <pre className="mono">{`make data      # sources → corpus
make build     # database, exports, web data
make models    # forecasting and graph experiments
# configs/forecast_v1.json  configs/forecast_v1.results.json
# notebooks/reproduce_forecast.ipynb`}</pre>
      </Card>
    </>
  );
}
