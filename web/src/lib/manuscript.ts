/** Links in-text markers to bibliography entries and returns the sentences that use them. */
import { classify, splitSentences } from "./intent";
import { plainEntry, splitPlain, type RefEntry } from "./refparse";

export interface Use { sentence: string; labels: string[]; marker: string; }
export interface AuditRef { n: number; entry: RefEntry; uses: Use[]; }

export function splitManuscript(text: string): { body: string; refs: string } | null {
  const re = /^[ \t]*(?:#{1,6}[ \t]*)?(?:\d+\.?[ \t]*)?(references|bibliography|daftar pustaka|works cited)[ \t]*:?[ \t]*$/gim;
  let last: RegExpExecArray | null = null, m: RegExpExecArray | null;
  while ((m = re.exec(text))) last = m;
  return last ? { body: text.slice(0, last.index), refs: text.slice(last.index + last[0].length) } : null;
}

const expand = (s: string) => s.split(/[,;]/).flatMap((part) => {
  const [a, b] = part.split(/[-–—]/).map((x) => parseInt(x, 10));
  if (!b) return Number.isNaN(a) ? [] : [a];
  return b >= a && b - a < 60 ? Array.from({ length: b - a + 1 }, (_, i) => a + i) : [a, b];
});

export function audit(body: string, refsText: string): AuditRef[] {
  const refs = splitPlain(refsText).map((raw, i) => ({ n: Number(raw.match(/^\[?(\d{1,4})[\].)]/)?.[1] ?? i + 1), entry: plainEntry(raw), uses: [] as Use[] }));
  const byN = new Map(refs.map((r) => [r.n, r]));
  const sentences = body.split(/\n{2,}/).flatMap((p) => splitSentences(p.replace(/\n/g, " ")));
  for (const sentence of sentences) {
    const labels = classify(sentence).labels;
    const add = (ref: AuditRef | undefined, marker: string) => { if (ref && !ref.uses.some((u) => u.sentence === sentence)) ref.uses.push({ sentence, labels, marker }); };
    for (const m of sentence.matchAll(/\[(\d[\d\s,;\-–—]*)\]/g)) for (const n of expand(m[1])) add(byN.get(n), m[0]);
    for (const r of refs) {
      const { surname, year } = r.entry;
      if (!surname || !year || surname.length < 3) continue;
      const esc = surname.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const m = sentence.match(new RegExp(`${esc}(?:\\s+(?:et al\\.?|dkk\\.?|and\\s+[\\p{L}'’-]+|&\\s+[\\p{L}'’-]+))?,?\\s*\\(?${year}[a-z]?\\)?`, "u"));
      if (m) add(r, m[0]);
    }
  }
  return refs;
}
