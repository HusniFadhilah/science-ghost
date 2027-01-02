"use client";
import Link from "next/link";
import { useState } from "react";
import { Card, Loading, PageHead } from "@/components/ui";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import { compareMetrics, type RunRow } from "@/lib/lab";

type Detail = { config: unknown; software: unknown; hardware: unknown; metrics: Record<string, number> };

export default function Page() {
  const { t } = useT();
  const { data, error } = useData<(RunRow & { module: string })[]>("lab/registry.json");
  const [module, setModule] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const a = useData<Detail>(picked[0] ? `lab/runs/${picked[0]}.json` : null).data;
  const b = useData<Detail>(picked[1] ? `lab/runs/${picked[1]}.json` : null).data;
  if (!data) return <Loading error={error} />;
  const rows = data.filter((r) => !module || r.module === module);
  const diff = a && b ? compareMetrics(a.metrics, b.metrics) : null;
  const pick = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-2)));
  return (
    <>
      <PageHead title={t("Experiment registry")} lead={t("Every run is kept, including failed and superseded ones. Tick two runs to compare them.")}>
        <Link className="link" href="/lab/">{t("All modules")}</Link>
      </PageHead>
      <Card>
        <select aria-label={t("Module")} value={module} onChange={(e) => setModule(e.target.value)}>
          <option value="">{t("All modules")}</option>{[...new Set(data.map((r) => r.module))].sort().map((x) => <option key={x}>{x}</option>)}
        </select>
        <div className="table-wrap"><table><thead><tr><th /><th>{t("Run")}</th><th>{t("State")}</th><th>{t("Data version")}</th><th className="num">s</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.id}><td><input type="checkbox" aria-label={r.id} checked={picked.includes(r.id)} onChange={() => pick(r.id)} /></td>
            <td className="mono">{r.id}{r.note && <p className="note">{r.note}</p>}</td><td>{r.status}</td><td className="mono">{r.dataset_version}</td><td className="num">{r.runtime_s}</td></tr>)}</tbody></table></div>
        <p className="note">{t("Reruns happen outside the browser with the command shown on each module page.")}</p>
      </Card>
      {diff && a && b && (
        <Card title={t("Comparison")} note={t("{a} shared numbers, {b} differ, {c} in only one run.", { a: diff.shared, b: diff.changed.length, c: diff.onlyOne.length })}>
          <div className="table-wrap"><table><thead><tr><th>{t("Metric")}</th><th className="num">A</th><th className="num">B</th></tr></thead>
            <tbody>{diff.changed.slice(0, 100).map((k) => <tr key={k}><td className="mono">{k}</td><td className="num">{a.metrics[k]}</td><td className="num">{b.metrics[k]}</td></tr>)}</tbody></table></div>
        </Card>
      )}
      {picked.length === 1 && a && <Card title={t("Experiment configuration (JSON)")}><pre className="mono" style={{ overflowX: "auto" }}>{JSON.stringify({ config: a.config, software: a.software, hardware: a.hardware }, null, 2)}</pre></Card>}
    </>
  );
}
