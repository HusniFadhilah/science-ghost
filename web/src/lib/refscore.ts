/** Confidence score for a reference-to-record match. Mirrors research/module_07/methods.py (parity tested). */
import { normalizeDoi, normalizeTitle } from "./normalize";
import model from "./ref_model.json";

export interface ScoreQuery { doi?: string | null; title?: string | null; raw?: string | null; year?: string | null; surname?: string | null; }
export interface ScoreRecord { doi: string | null; title: string; year: string; surname: string; }
export interface Prepared { text: string; structured: boolean; year: string; surname: string; doi: string | null; }

export const THRESHOLD: number = model.threshold;

export function prepare(q: ScoreQuery): Prepared {
  const structured = !!q.title;
  let year = q.year ?? "", surname = q.surname ?? "";
  if (!structured) {
    year = q.raw?.match(/(?<![\p{L}\p{N}_])(19|20)\d{2}(?![\p{L}\p{N}_])/u)?.[0] ?? "";
    surname = q.raw?.match(/^\s*(?:\[?\d+\]?\.?\s*)?(\p{L}[\p{L}\p{N}_'’-]+)/u)?.[1] ?? "";
  }
  return { text: normalizeTitle(structured ? q.title : q.raw), structured, year: String(year), surname: normalizeTitle(surname), doi: normalizeDoi(q.doi) };
}

const words = (s: string) => new Set(s.split(" ").filter(Boolean));
function trigrams(s: string): Set<string> {
  const c = Array.from(` ${s} `), out = new Set<string>();
  for (let i = 0; i < c.length - 2; i++) out.add(c[i] + c[i + 1] + c[i + 2]);
  return out;
}
const shared = (a: Set<string>, b: Set<string>) => { let n = 0; for (const x of b) if (a.has(x)) n++; return n; };

export function features(q: Prepared, r: ScoreRecord): Record<string, number> {
  const key = normalizeTitle(r.title);
  const a = words(q.text), b = words(key), ta = trigrams(q.text), tb = trigrams(key);
  const common = shared(a, b), containment = b.size ? common / b.size : 0;
  let jaccard = containment, dice = tb.size ? shared(ta, tb) / tb.size : 0;
  if (q.structured) {
    const union = a.size + b.size - common;
    jaccard = union ? common / union : 0;
    dice = ta.size + tb.size ? (2 * shared(ta, tb)) / (ta.size + tb.size) : 0;
  }
  const yearKnown = !!(q.year && r.year), surname = normalizeTitle(r.surname), doi = r.doi ?? "";
  return {
    token_jaccard: jaccard, trigram_dice: dice, containment,
    year_equal: +(yearKnown && q.year === r.year), year_near: +(yearKnown && Math.abs(Number(q.year) - Number(r.year)) === 1),
    year_missing: +!yearKnown, surname_equal: +(!!q.surname && q.surname === surname), surname_missing: +(!q.surname || !surname),
    doi_equal: +(!!q.doi && q.doi === doi), doi_conflict: +(!!q.doi && q.doi !== doi), title_words: Math.min(key.split(" ").filter(Boolean).length, 30) / 30,
  };
}

/** Model estimate that the record is the referenced work. A ranking aid, not proof of identity. */
export function score(q: Prepared, r: ScoreRecord): number {
  const f = features(q, r);
  const z = model.features.reduce((sum, name, i) => sum + model.coef[i] * f[name], model.intercept);
  return 1 / (1 + Math.exp(-z));
}
