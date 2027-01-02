"use client";
import { Card, PageHead } from "@/components/ui";
import { m, useT } from "@/lib/i18n";

const IS = [m("A research tool for tracing citations to retracted publications, with provenance."), m("A way to check a bibliography before submission.")];
const NOT = [m("It does not rank researchers or institutions, or score integrity."), m("It does not infer misconduct, intent or acceptance from a citation or a notice."), m("It does not replace reading the notice and the citing passage.")];
const MISSING = [m("No AI chat assistant."), m("No network-expansion forecast."), m("No expert-verified citation contexts; no accuracy figure for the classifier."), m("No full-text analysis of subscription articles."), m("No server-side accounts or automatic monitoring.")];

export default function Page() {
  const { t } = useT();
  return (
    <>
      <PageHead title={t("About")} lead={t("SCIENCE GHOST: retracted papers, persistent citations, and the limits of what a citation can tell.")} />
      {([[m("What it is"), IS], [m("What it is not"), NOT], [m("Not implemented"), MISSING]] as [string, string[]][]).map(([h, list]) => <Card key={h} title={t(h)}><ul>{list.map((x) => <li key={x}>{t(x)}</li>)}</ul></Card>)}
    </>
  );
}
