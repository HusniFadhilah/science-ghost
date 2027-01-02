/** Same rule file as pipeline/sg/intent.py. No probability is produced. */
import rules from "@shared/intent_rules.json";

const compiled = rules.priority.map((label) => [label, (rules.patterns as Record<string, string[]>)[label].map((p) => new RegExp(p, "i"))] as const);
export const RULES_VERSION = rules.version;

export function classify(sentence: string): { labels: string[]; matched: Record<string, string>; method: string } {
  let labels: string[] = [];
  const matched: Record<string, string> = {};
  for (const [label, patterns] of compiled)
    for (const p of patterns) { const m = sentence.match(p); if (m) { labels.push(label); matched[label] = m[0]; break; } }
  if (labels.length > 1) labels = labels.filter((l) => l !== "neutral");
  return { labels: labels.length ? labels : ["unclear"], matched, method: rules.version };
}

export function splitSentences(text: string): string[] {
  const guarded = text.replace(/\b(e\.g|i\.e|et al|vs|Fig|Figs|Dr|cf|approx|ref|refs)\./g, "$1\u2024");
  return guarded.split(/(?<=[.!?])\s+(?=[A-Z0-9\[(])/).map((s) => s.replace(/\u2024/g, ".").trim()).filter(Boolean);
}
