/** The notice date must be chosen the same way everywhere: Retraction Watch first. Publisher deposits can carry placeholder dates. */
import { readdirSync, readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { liveLookup } from "@/lib/live";
import { retractionDate, statusAt } from "@/lib/metrics";
import type { Paper, StatusEvent } from "@/lib/types";

const ev = (type: string, date: string, source: string): StatusEvent => ({ type, date, source, notice_doi: null, reasons: [] });
// Shape seen on the public site for 10.1016/j.toxrep.2021.03.003.
const events = [ev("retraction", "2021-01-01", "crossref:publisher"), ev("expression_of_concern", "2021-12-17", "crossref:retraction-watch"),
  ev("retraction", "2022-05-02", "crossref:retraction-watch")];

describe("notice date", () => {
  it("prefers Retraction Watch over an earlier publisher date", () => expect(retractionDate(events)).toBe("2022-05-02"));
  it("uses the publisher date when it is the only one", () => expect(retractionDate([events[0]])).toBe("2021-01-01"));
  it("does not call a paper retracted before the chosen date", () => {
    expect(statusAt(events, "2021-06-01")).toBe("no_notice");
    expect(statusAt(events, "2022-01-01")).toBe("expression_of_concern");
    expect(statusAt(events, "2022-05-02")).toBe("retracted");
  });
  it("agrees with the pipeline for every paper in the corpus", () => {
    const dir = new URL("../public/data/papers/", import.meta.url);
    const wrong = readdirSync(dir).map((f) => JSON.parse(readFileSync(new URL(f, dir), "utf8")) as Paper)
      .filter((p) => retractionDate(p.events) !== p.retraction).map((p) => `${p.id} ${retractionDate(p.events)} != ${p.retraction}`);
    expect(wrong).toEqual([]);
  });
});

describe("live lookup", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("counts a citation published before the Retraction Watch date as before the notice", async () => {
    const work = { id: "https://openalex.org/W1", doi: "https://doi.org/10.5555/mock", title: "Mocked record", publication_date: "2021-01-01", type: "article", is_retracted: true, authorships: [], referenced_works: [] };
    const citer = (n: number, date: string) => ({ ...work, id: `https://openalex.org/W${n}`, doi: `https://doi.org/10.5555/c${n}`, title: `Mocked citer number ${n}`, publication_date: date, is_retracted: false });
    const update = (date: number[], source: string) => ({ type: "retraction", DOI: "10.5555/notice", source, updated: { "date-parts": [date] } });
    vi.stubGlobal("fetch", async (url: string) => new Response(JSON.stringify(
      url.includes("crossref.org") ? { message: { "updated-by": [update([2021, 1, 1], "publisher"), update([2022, 5, 2], "retraction-watch")] } }
        : url.includes("filter=cites") ? { meta: { count: 2 }, results: [citer(2, "2021-06-01"), citer(3, "2023-06-01")] } : work)));
    const p = (await liveLookup("10.5555/mock"))!;
    expect(p.retraction).toBe("2022-05-02");
    expect([p.metrics.pre, p.metrics.post]).toEqual([1, 1]);
    expect(p.source_notes.join(" ")).toContain("more than a month away");
  });
});
