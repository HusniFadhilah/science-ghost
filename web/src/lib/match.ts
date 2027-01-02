/** Identity resolution against the Retraction Watch index. Uncertain matches are never merged silently. */
import { normalizeDoi, normalizeTitle } from "./normalize";
import type { RefEntry } from "./refparse";
import { THRESHOLD, prepare, score } from "./refscore";
import type { RwIndex } from "./types";

export type Method = "exact_doi" | "notice_doi" | "title_year_author" | "exact_title" | "approximate" | "model" | "none";
export interface Candidate { doi: string | null; title: string; status: string; date: string | null; noticeDoi: string | null; year: string; }
export interface Match { entry: RefEntry; method: Method; needsReview: boolean; candidate: Candidate | null; alternatives: Candidate[]; confidence: number | null; }

export function buildMatcher(index: RwIndex) {
  const byDoi = new Map<string, number>(), byNotice = new Map<string, number>(), byTitle = new Map<string, number[]>(), byToken = new Map<string, number[]>();
  const keys = index.records.map((r, i) => {
    if (r[0]) byDoi.set(r[0], i);
    if (r[4] && r[4] !== r[0]) byNotice.set(r[4], i);
    const k = normalizeTitle(r[1]);
    (byTitle.get(k) ?? byTitle.set(k, []).get(k)!).push(i);
    for (const tok of new Set(k.split(" "))) if (tok.length > 6) (byToken.get(tok) ?? byToken.set(tok, []).get(tok)!).push(i);
    return k;
  });
  const cand = (i: number): Candidate => { const r = index.records[i]; return { doi: r[0] || null, title: r[1], status: index.statuses[r[2]], date: r[3], noticeDoi: r[4], year: r[5] }; };

  function approximate(key: string): [number, number][] {
    const toks = new Set(key.split(" "));
    if (toks.size < 5) return [];
    const rare = [...toks].filter((t) => byToken.has(t)).sort((a, b) => byToken.get(a)!.length - byToken.get(b)!.length).slice(0, 4);
    const seen = new Set(rare.flatMap((t) => byToken.get(t)!.slice(0, 2000)));
    return [...seen].map((i) => {
      const other = new Set(keys[i].split(" "));
      const inter = [...toks].filter((t) => other.has(t)).length;
      return [i, inter / (toks.size + other.size - inter)] as [number, number];
    }).filter(([, s]) => s >= 0.75).sort((a, b) => b[1] - a[1]).slice(0, 3);
  }

  /** Records sharing rare words with the text, scored by the reference model; best first. */
  function scored(entry: RefEntry, bare: boolean): [number, number][] {
    const q = prepare({ doi: entry.doi, title: bare ? null : entry.title, raw: entry.raw, year: entry.year, surname: entry.surname });
    const toks = new Set(q.text.split(" "));
    const rare = [...toks].filter((t) => byToken.has(t)).sort((a, b) => byToken.get(a)!.length - byToken.get(b)!.length).slice(0, 6);
    const hits = new Map<number, number>();
    for (const t of rare) for (const i of byToken.get(t)!.slice(0, 2000)) hits.set(i, (hits.get(i) ?? 0) + 1 / Math.log(2 + byToken.get(t)!.length));
    return [...hits].sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, 25)
      .map(([i]) => { const r = index.records[i]; return [i, score(q, { doi: r[0], title: r[1], year: r[5], surname: r[6] })] as [number, number]; })
      .sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  }

  return function match(entry: RefEntry, bare = false): Match {
    const result = (method: Method, ids: number[], needsReview: boolean, confidence: number | null = null): Match =>
      ({ entry, method, needsReview, candidate: ids.length ? cand(ids[0]) : null, alternatives: ids.slice(1).map(cand), confidence });
    const scoreOf = (i: number) => { const r = index.records[i]; return score(prepare({ ...entry, title: bare ? null : entry.title }), { doi: r[0], title: r[1], year: r[5], surname: r[6] }); };
    const doi = normalizeDoi(entry.doi);
    if (doi) {
      if (byDoi.has(doi)) return result("exact_doi", [byDoi.get(doi)!], false);
      if (byNotice.has(doi)) return result("notice_doi", [byNotice.get(doi)!], true);
      return result("none", [], false); // a DOI identifies the work: do not override it with a title guess
    }
    const key = entry.title ? normalizeTitle(entry.title) : "";
    const exact = key.length > 20 ? byTitle.get(key) : undefined;
    if (exact) {
      const agree = exact.filter((i) => entry.year && index.records[i][5] === entry.year && entry.surname && normalizeTitle(index.records[i][6]) === normalizeTitle(entry.surname));
      if (agree.length === 1) return result("title_year_author", agree, false, scoreOf(agree[0]));
      return result("exact_title", exact.slice(0, 3), true, scoreOf(exact[0]));
    }
    const near = key ? approximate(key) : [];
    if (near.length) return result("approximate", near.map(([i]) => i), true, scoreOf(near[0][0]));
    const likely = scored(entry, bare).filter(([, p]) => p >= THRESHOLD).slice(0, 3);
    if (likely.length) return result("model", likely.map(([i]) => i), true, likely[0][1]);
    return result("none", [], !entry.title);
  };
}
