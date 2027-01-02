"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useState, type ReactNode } from "react";
import { LangProvider, m, useT } from "@/lib/i18n";

export const NAV: [string, [string, string][]][] = [
  [m("Trace"), [["/", m("Home")], ["/search/", m("Publication Search")], ["/publication/", m("Publication Explorer")], ["/network/", m("Science Ghost Network")], ["/time-machine/", m("Citation Time Machine")], ["/propagation/", m("Propagation Trace")], ["/ghost-path/", m("Ghost Path")]]],
  [m("Analyse"), [["/persistence/", m("Persistence Monitor")], ["/contexts/", m("Citation Context Explorer")], ["/compare/", m("Comparative Intelligence")], ["/forecast/", m("Ghost Forecast")], ["/claim-trace/", m("Scientific Claim Trace")]]],
  [m("Check"), [["/reference-shield/", m("Reference Shield")], ["/manuscript-audit/", m("Manuscript Evidence Audit")], ["/watchlists/", m("Watchlists")]]],
  [m("Research"), [["/lab/", m("Research Laboratory")], ["/datasets/", m("Dataset Explorer")], ["/methods/", m("Sources and Methodology")], ["/about/", m("About")]]],
];

function Frame({ children }: { children: ReactNode }) {
  const { t, lang, setLang } = useT();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  return (
    <>
      <a href="#main" className="skip">{t("Skip to content")}</a>
      <header className="topbar">
        <Link href="/" className="brand">SCIENCE<span>GHOST</span></Link>
        <div className="row">
          <div role="group" aria-label={t("Language")} className="seg">
            <button aria-pressed={lang === "en"} onClick={() => setLang("en")}>EN</button>
            <button aria-pressed={lang === "id"} onClick={() => setLang("id")}>ID</button>
          </div>
          <button className="menu" aria-expanded={open} aria-controls="nav" onClick={() => setOpen(!open)}>{t("Menu")}</button>
        </div>
      </header>
      <div className="layout">
        <nav id="nav" className={open ? "open" : ""} aria-label={t("Main")}>
          {NAV.map(([group, items]) => (
            <div key={group}><h3>{t(group)}</h3>
              {items.map(([href, label]) => <Link key={href} href={href} aria-current={path === href ? "page" : undefined} onClick={() => setOpen(false)}>{t(label)}</Link>)}
            </div>
          ))}
        </nav>
        <main id="main"><Suspense fallback={<p className="note">{t("Loading…")}</p>}>{children}</Suspense></main>
      </div>
      <footer className="note">{t("Citation links show bibliographic connection, not acceptance, use or misconduct.")}</footer>
    </>
  );
}
export function Shell({ children }: { children: ReactNode }) {
  return <LangProvider><Frame>{children}</Frame></LangProvider>;
}
