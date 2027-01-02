/** Evaluates the in-browser matcher (candidate search + score) on the real references of benchmark G. */
import { readFileSync, writeFileSync } from "node:fs";
import { it } from "vitest";
import { normalizeDoi } from "../src/lib/normalize";
import { buildMatcher } from "../src/lib/match";
import { plainEntry } from "../src/lib/refparse";
import type { RwIndex } from "../src/lib/types";

it("measures the browser matcher", () => {
  const index = JSON.parse(readFileSync("public/data/rw_index.json", "utf8")) as RwIndex;
  const bench = JSON.parse(readFileSync("../data/research/datasets/G_reference_benchmark.json", "utf8"));
  const match = buildMatcher(index);
  const out: Record<string, { tp: number; fp: number; fn: number; negatives: number; false_positives_on_negatives: number; n: number }> = {};
  for (const q of bench.queries.filter((x: { set: string }) => x.set === "real")) {
    const bare = !q.title;
    const entry = bare ? { ...plainEntry(q.raw ?? ""), doi: null } : { raw: q.title, doi: null, title: q.title, year: q.year || null, surname: q.surname || null };
    const m = match(entry, bare);
    const hit = m.candidate && m.candidate.status === "retracted" ? normalizeDoi(m.candidate.doi) : null;
    for (const key of [bare ? "unstructured" : "structured", "all"]) {
      const c = (out[key] ??= { tp: 0, fp: 0, fn: 0, negatives: 0, false_positives_on_negatives: 0, n: 0 });
      c.n++;
      if (q.answer) { if (hit === q.answer) c.tp++; else { c.fn++; if (hit) c.fp++; } }
      else { c.negatives++; if (hit) { c.fp++; c.false_positives_on_negatives++; } }
    }
  }
  const result = Object.fromEntries(Object.entries(out).map(([k, c]) => [k, { ...c, precision: c.tp / (c.tp + c.fp), recall: c.tp / (c.tp + c.fn), f1: (2 * c.tp) / (2 * c.tp + c.fp + c.fn), false_positive_rate: c.false_positives_on_negatives / c.negatives }]));
  writeFileSync("../data/research/m07_browser_eval.json", JSON.stringify(result, null, 1));
  console.log(JSON.stringify(result));
}, 600000);
