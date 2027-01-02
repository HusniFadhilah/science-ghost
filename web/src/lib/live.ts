/** On-demand lookup of any DOI from OpenAlex and Crossref, in the browser. */
import { m as m2 } from "./i18n";
import { flagCiters, metrics, relation, retractionDate } from "./metrics";
import { normalizeDoi } from "./normalize";
import type { Paper, StatusEvent } from "./types";

const OA = "https://api.openalex.org/works";
const SELECT = "id,doi,title,publication_date,type,is_retracted,primary_topic,primary_location,open_access,ids,referenced_works";
const MAX_PAGES = 25; // 5,000 newest citing records

/* eslint-disable @typescript-eslint/no-explicit-any */
async function json(url: string): Promise<any> {
  const r = await fetch(url);
  if (r.status === 404) return null;
  if (r.status === 429) throw new Error("rate_limited");
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return r.json();
}
const short = (u: string) => u.split("/").pop()!;
const slim = (w: any) => ({
  id: short(w.id), doi: normalizeDoi(w.doi), title: (w.title || "[untitled]") as string, date: w.publication_date as string | null,
  type: w.type as string | null, field: w.primary_topic?.field?.display_name ?? null, venue: w.primary_location?.source?.display_name ?? null,
  retracted: !!w.is_retracted, refs: ((w.referenced_works ?? []) as string[]).map(short),
});

export async function liveLookup(doi: string, onProgress?: (n: number, total: number) => void): Promise<Paper | null> {
  const [work, cr] = await Promise.all([
    json(`${OA}/doi:${encodeURI(doi)}`).catch((e) => { if (e.message === "rate_limited") throw e; return null; }),
    json(`https://api.crossref.org/works/${encodeURIComponent(doi)}`).catch(() => null),
  ]);
  if (!work) return null;
  const msg = cr?.message;
  const events: StatusEvent[] = (msg?.["updated-by"] ?? []).map((u: any) => {
    const p = u.updated?.["date-parts"]?.[0];
    return { type: u.type, date: p?.length === 3 ? p.map((x: number) => String(x).padStart(2, "0")).join("-") : null, notice_doi: normalizeDoi(u.DOI), reasons: [], source: "crossref:" + (u.source ?? "publisher") };
  }).sort((a: StatusEvent, b: StatusEvent) => (a.date ?? "9999").localeCompare(b.date ?? "9999"));

  const seed = slim(work);
  const citers: ReturnType<typeof slim>[] = [];
  let total = 0;
  for (let page = 1; page <= MAX_PAGES; page++) {
    const r = await json(`${OA}?filter=cites:${seed.id}&per-page=200&page=${page}&sort=publication_date:desc&select=${SELECT}`);
    total = r.meta.count;
    citers.push(...r.results.map(slim));
    onProgress?.(citers.length, total);
    if (!r.results.length || citers.length >= total) break;
  }
  const observed = new Date().toISOString().slice(0, 10);
  const retraction = retractionDate(events);
  const conflict = !!retraction && events.some((e) => e.type === "retraction" && e.date && Math.abs(Date.parse(e.date) - Date.parse(retraction)) > 31 * 864e5);
  const notices = new Set(events.map((e) => e.notice_doi).filter((d): d is string => !!d && d !== doi));
  const flagged = flagCiters(seed.id, notices, citers, observed);
  const m = metrics(seed.date, retraction, flagged, observed);
  const index = new Map([seed.id, ...flagged.map((c) => c.id)].map((id, i) => [id, i]));
  const edges: [number, number][] = [];
  for (const c of flagged) {
    edges.push([index.get(c.id)!, 0]);
    for (const ref of c.refs) if (ref !== seed.id && ref !== c.id && index.has(ref)) edges.push([index.get(c.id)!, index.get(ref)!]);
  }
  const yearly: Paper["yearly"] = {};
  for (const c of flagged) if (!c.flag && c.date) (yearly[c.date.slice(0, 4)] ??= { pre: 0, post: 0, ambiguous: 0, undated: 0 })[relation(c.date, retraction)]++;
  const types = new Set(events.map((e) => e.type));
  const status = types.has("retraction") ? "retracted" : types.has("partial_retraction") ? "partially_retracted" : types.has("withdrawal") ? "withdrawn"
    : types.has("removal") ? "removed" : types.has("expression_of_concern") ? "expression_of_concern" : types.has("correction") ? "corrected" : "no_notice";

  return {
    id: seed.id, doi, title: seed.title, authors: (work.authorships ?? []).slice(0, 8).map((a: any) => a.author.display_name), n_authors: (work.authorships ?? []).length,
    journal: seed.venue ?? "", publisher: msg?.publisher ?? "", published: seed.date, retraction, status, domain: null, field: seed.field, showcase: false,
    oa: !!work.open_access?.is_oa, type: [seed.type ?? ""], reasons: [], yearly,
    metrics: { ...m, contexts: { articles: 0, post_articles: 0, post_ack_any: 0, post_ack_in_text: 0, ack_rate: null }, second_hop: null },
    observed, pmid: work.ids?.pmid ? short(work.ids.pmid) : null, events,
    source_notes: [
      ...(conflict ? [m2("Another source gives a retraction date more than a month away. Indicators use the Retraction Watch date.")] : []),
      ...(work.is_retracted && !types.has("retraction") ? [m2("OpenAlex flags this record as retracted, but Crossref carries no retraction notice.")] : []),
      ...(citers.length < total ? [m2("Only part of the citing records was retrieved, so counts are incomplete.")] : []),
    ],
    europepmc: null, reported_total: total, n_direct: flagged.length, columns: [],
    nodes: flagged.map((c) => [c.id, c.doi, c.title.slice(0, 220), c.date, c.type, c.field, c.venue, c.retracted ? 1 : 0, c.flag, relation(c.date, retraction), null]),
    second: [], edges, contexts: [], live: true,
  };
}

export async function liveTitleSearch(q: string) {
  const r = await json(`${OA}?search=${encodeURIComponent(q)}&per-page=8&select=id,doi,title,publication_year,is_retracted`);
  return (r?.results ?? []).map((w: any) => ({ doi: normalizeDoi(w.doi), title: w.title as string, year: w.publication_year as number, retracted: !!w.is_retracted })).filter((w: { doi: string | null }) => w.doi);
}
