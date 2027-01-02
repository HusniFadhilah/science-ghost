"use client";
import Link from "next/link";
import { Card, Loading, fmt } from "@/components/ui";
import { useData } from "@/lib/data";
import { useT } from "@/lib/i18n";
import { LAB_STATUS, type LabIndex } from "@/lib/lab";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

export default function Modules() {
  const { t, lang } = useT();
  const { data, error } = useData<LabIndex>("lab/index.json");
  if (!data) return <Loading error={error} />;
  const file = (name: string) => `${BASE}/data/lab/files/${name}`;
  return (
    <>
      <Card title={t("Research modules")} note={data.program}>
        <ul className="results">{data.modules.map((x) => (
          <li key={x.id}><p><Link className="link" href={`/lab/${x.slug}/`}>{x.id} · {x.app}</Link> <span className={`chip ${x.status.startsWith("Requires") ? "chip-dim" : ""}`}>{t(LAB_STATUS[x.status] ?? x.status)}</span></p>
            <p className="note">{lang === "id" ? x.title_id : x.title}</p></li>))}</ul>
        <div className="row wrap"><Link className="button" href="/lab/registry/">{t("Experiment registry")}</Link>
          <a className="button" href={file("STATUS_REPORT.md")} download>{t("Status report")}</a>
          <a className="button" href={file("literature_matrix.csv")} download>{t("Literature matrix")}</a></div>
      </Card>
      <Card title={t("Research datasets")} note={t("Data cards with columns and coverage limits. The data files themselves are not published here.")}>
        <div className="table-wrap"><table><thead><tr><th>{t("Dataset")}</th><th className="num">{t("Rows")}</th><th>{t("Source and licence")}</th></tr></thead>
          <tbody>{data.datasets.map((d) => <tr key={d.id}><td><a className="link" href={file(`${d.id}.md`)} download>{d.title}</a></td><td className="num">{d.rows == null ? "—" : fmt(d.rows, 0)}</td><td>{d.licence}</td></tr>)}</tbody></table></div>
      </Card>
      <Card title={t("Overlap between modules")}><ul>{data.overlap.map((o) => <li key={o.modules}><strong>{o.modules}:</strong> {o.advice}</li>)}</ul></Card>
    </>
  );
}
