"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Card, Doi, PageHead, StatusPill } from "@/components/ui";
import { download } from "@/lib/export";
import { useT } from "@/lib/i18n";
import { liveLookup } from "@/lib/live";
import { normalizeDoi } from "@/lib/normalize";
import { diffCiters, setWatchlist, watchlist, type Watched } from "@/lib/watchlist";

export default function Page() {
  const { t } = useT();
  const [items, setItems] = useState<Watched[]>([]);
  const [doi, setDoi] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { setItems(watchlist()); }, []);
  const store = (next: Watched[]) => { setItems(next); if (!setWatchlist(next)) setMsg(t("This browser does not allow saving.")); };

  async function check(item: Watched | null, target: string) {
    setBusy(target); setMsg("");
    try {
      const paper = await liveLookup(target);
      if (!paper) { setMsg(t("No record for this DOI was found in OpenAlex.")); return; }
      const current = paper.nodes.map((n) => ({ id: n[0], date: n[3] }));
      const at = new Date().toISOString();
      const entry: Watched = item
        ? { ...item, status: paper.status, events: paper.events.length, citers: [...new Set([...item.citers, ...current.map((c) => c.id)])], checked: paper.observed,
            log: [{ at, ...diffCiters(item, current), status: paper.status, statusChanged: item.status !== paper.status || item.events !== paper.events.length, source: "OpenAlex, Crossref" }, ...(item.log ?? [])].slice(0, 20) }
        : { doi: target, title: paper.title, status: paper.status, events: paper.events.length, citers: current.map((c) => c.id), checked: paper.observed };
      const list = watchlist();
      store(item ? list.map((w) => (w.doi === target ? entry : w)) : [entry, ...list.filter((w) => w.doi !== target)]);
      setDoi("");
    } catch (e) { setMsg(e instanceof Error && e.message === "rate_limited" ? t("The data provider is rate limiting requests. Try again later.") : t("Request failed")); }
    finally { setBusy(""); }
  }

  return (
    <>
      <PageHead title={t("Watchlists")} lead={t("Keep a list on this device and check it when you choose. Nothing runs in the background and this is not real-time monitoring.")} />
      <Card title={t("Add a publication")}>
        <form className="row wrap" onSubmit={(e) => { e.preventDefault(); const d = normalizeDoi(doi); if (d) void check(null, d); else setMsg(t("Enter a valid DOI.")); }}>
          <input aria-label="DOI" placeholder="10.…" value={doi} onChange={(e) => setDoi(e.target.value)} style={{ flex: 1 }} />
          <button className="primary" disabled={!!busy}>{t("Add")}</button>
        </form>
        {busy && <p className="note" role="status">{t("Checking {doi}…", { doi: busy })}</p>}
        {msg && <p className="alert" role="alert">{msg}</p>}
      </Card>
      <Card title={t("Your watchlist")} note={t("Newly indexed: not seen at your previous check. Newly published: publication date after that check. An older work can be newly indexed.")}>
        {!items.length && <p className="note">{t("The list is empty. Add a DOI here or use “Add to watchlist” on a publication.")}</p>}
        <ul className="results">{items.map((w) => (
          <li key={w.doi} style={{ padding: ".7rem 0" }}>
            <div className="strong">{w.title}</div>
            <div className="row wrap"><StatusPill status={w.status} /><Doi doi={w.doi} /><span className="note">{t("{n} citing works seen; last check {d}", { n: w.citers.length, d: w.checked })}</span></div>
            {w.log?.map((l) => <div key={l.at} className="note"><span className="mono">{l.at.slice(0, 16).replace("T", " ")}</span> · {t("{a} newly indexed, of which {b} newly published", { a: l.newlyIndexed, b: l.newlyPublished })}{l.statusChanged ? " · " + t("notice records changed") : ""} · {l.source}</div>)}
            <div className="row wrap"><button disabled={!!busy} onClick={() => void check(w, w.doi)}>{t("Check now")}</button><Link className="button" href={`/publication/?doi=${encodeURIComponent(w.doi)}`}>{t("Open")}</Link><button onClick={() => store(items.filter((x) => x.doi !== w.doi))}>{t("Remove")}</button></div>
          </li>))}</ul>
        {items.length > 0 && <div className="row wrap"><button onClick={() => download("watchlist.json", JSON.stringify(items, null, 2), "application/json")}>{t("Export")}</button><button onClick={() => store([])}>{t("Delete all")}</button></div>}
      </Card>
    </>
  );
}
