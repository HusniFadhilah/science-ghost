/** The browser code must give the same answers as the Python pipeline. */
import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { classify } from "@/lib/intent";
import { flagCiters, metrics, statusAt } from "@/lib/metrics";
import { normalizeDoi, normalizeTitle } from "@/lib/normalize";
import type { Paper } from "@/lib/types";
import intentFixtures from "@shared/intent_fixtures.json";
import fixtures from "@shared/normalization_fixtures.json";

const dir = new URL("../public/data/papers/", import.meta.url);
const papers: Paper[] = readdirSync(dir).map((f) => JSON.parse(readFileSync(new URL(f, dir), "utf8")));

describe("shared fixtures", () => {
  it.each(fixtures.doi as [string, string | null][])("DOI %s", (raw, expected) => expect(normalizeDoi(raw)).toBe(expected));
  it.each(fixtures.title as [string, string][])("title %s", (raw, expected) => expect(normalizeTitle(raw)).toBe(expected));
  it.each(intentFixtures as [string, string][])("intent: %s", (sentence, label) => expect(classify(sentence).labels).toContain(label));
});

describe("every paper in the corpus", () => {
  it("has at least the required corpus size", () => expect(papers.length).toBeGreaterThanOrEqual(100));

  it("gets the same exclusion flags and indicators as the pipeline", () => {
    const wrong: string[] = [];
    for (const p of papers) {
      const notices = new Set(p.events.map((e) => e.notice_doi).filter((d): d is string => !!d && d !== p.doi));
      const citers = p.nodes.map((n) => ({ id: n[0], doi: n[1], title: n[2], date: n[3], type: n[4] }));
      const flagged = flagCiters(p.id, notices, citers, p.observed);
      const stored = new Map(p.nodes.map((n) => [n[0], n[8]]));
      // Stored titles are cut at 220 characters, so duplicate detection cannot be replayed for those:
      // two different long titles look identical here. Their stored flag is used instead.
      for (const c of flagged) if (c.title.length >= 220) c.flag = stored.get(c.id)!;
      const flags = flagged.filter((c) => c.flag !== stored.get(c.id)).length;
      const got = metrics(p.published, p.retraction, flagged, p.observed);
      const want = p.metrics;
      const same = (["counted", "pre", "post", "ambiguous", "undated", "days_to_first_post"] as const).every((k) => got[k] === want[k])
        && JSON.stringify(got.windows) === JSON.stringify(want.windows)
        && Math.abs((got.post_rate ?? -1) - (want.post_rate ?? -1)) < 1e-9 && got.recent_rate === want.recent_rate;
      if (flags || !same) wrong.push(`${p.id}: ${flags} flag differences, indicators ${same ? "equal" : "differ"}`);
    }
    expect(wrong).toEqual([]);
  });
});

describe("status over time", () => {
  const events = [{ type: "correction", date: "2004-03-06" }, { type: "retraction", date: "2010-02-06" }] as Paper["events"];
  it("does not apply a later notice to an earlier date", () => {
    expect(statusAt(events, "2003-01-01")).toBe("no_notice");
    expect(statusAt(events, "2009-12-31")).toBe("corrected");
    expect(statusAt(events, "2010-02-06")).toBe("retracted");
  });
});
