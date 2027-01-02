import { readFileSync, readdirSync, statSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { DEFAULT_CONFIG, runExperiment } from "@/lib/experiment";
import { envelope, toCsv, toGraphml, type Manifest } from "@/lib/export";
import { ID } from "@/lib/dict.id";
import { audit, splitManuscript } from "@/lib/manuscript";
import { buildMatcher } from "@/lib/match";
import { paths, reachable } from "@/lib/metrics";
import { parseReferences } from "@/lib/refparse";
import { diffCiters } from "@/lib/watchlist";
import type { Paper, RwIndex, Summary } from "@/lib/types";

const data = <T>(name: string): T => JSON.parse(readFileSync(new URL("../public/data/" + name, import.meta.url), "utf8"));
const WAKEFIELD = "10.1016/s0140-6736(97)11096-0";
const TITLE = "Ileal-lymphoid-nodular hyperplasia, non-specific colitis, and pervasive developmental disorder in children";

describe("reference parsing", () => {
  it("BibTeX with nested braces", () => {
    const r = parseReferences(`@article{w98,\n title={{Ileal}-lymphoid study of {Children}},\n author={Wakefield, A J and Murch, S H},\n year={1998},\n doi={https://doi.org/${WAKEFIELD.toUpperCase()}}\n}`);
    expect(r.format).toBe("BibTeX");
    expect(r.entries[0]).toMatchObject({ doi: WAKEFIELD, surname: "Wakefield", year: "1998", title: "Ileal-lymphoid study of Children", key: "w98" });
  });
  it("RIS", () => {
    const r = parseReferences(`TY  - JOUR\nAU  - Wakefield, A J\nTI  - A title\nPY  - 1998\nDO  - ${WAKEFIELD}\nER  - \n`);
    expect([r.format, r.entries.length, r.entries[0].doi]).toEqual(["RIS", 1, WAKEFIELD]);
  });
  it("CSV with quoted commas", () => {
    const r = parseReferences(`title,doi,year,author\n"Cells, dishes, and results",10.1000/x1,2001,"Doe, Jane"\n`);
    expect([r.format, r.entries[0].title, r.entries[0].surname]).toEqual(["CSV", "Cells, dishes, and results", "Doe"]);
  });
  it("numbered plain text with wrapped lines", () => {
    const r = parseReferences(`References\n[1] Wakefield AJ. ${TITLE}. Lancet. 1998.\n   doi:${WAKEFIELD}\n[2] Doe J. Another sufficiently long title for a second entry. 2001.`);
    expect([r.format, r.entries.length, r.entries[0].doi]).toEqual(["Text", 2, WAKEFIELD]);
  });
});

describe("identity resolution", () => {
  const match = buildMatcher(data<RwIndex>("rw_index.json"));
  const entry = (o: object) => match({ raw: "", doi: null, title: null, year: null, surname: null, ...o });
  it("matches a DOI exactly", () => expect(entry({ doi: WAKEFIELD })).toMatchObject({ method: "exact_doi", needsReview: false }));
  it("does not override an unknown DOI with a title guess", () => expect(entry({ doi: "10.9999/nothing", title: TITLE }).method).toBe("none"));
  it("asks for review on a title-only match", () => {
    const r = entry({ title: TITLE });
    expect(r.method === "none" || r.needsReview).toBe(true);
    expect(r.method).not.toBe("exact_doi");
  });
  it("finds nothing for unrelated text", () => expect(entry({ title: "A completely invented title about nothing in particular at all" }).candidate).toBeNull());
});

describe("manuscript audit", () => {
  const text = "Intro\n\nThe method follows earlier work [1-2]. Smith et al. (2010) reported a strong effect.\n\nReferences\n[1] Doe J. A long enough first title here. 2001.\n[2] Roe R. A long enough second title here. 2002.\n[3] Smith, A. A long enough third title here. 2010.";
  it("links numeric ranges and author-year markers to sentences", () => {
    const parts = splitManuscript(text)!;
    const refs = audit(parts.body, parts.refs);
    expect(refs.map((r) => r.uses.length)).toEqual([1, 1, 1]);
    expect(refs[2].uses[0].sentence).toContain("Smith et al. (2010)");
  });
  it("returns null without a reference heading", () => expect(splitManuscript("no list here")).toBeNull());
});

describe("graph", () => {
  const edges: [string, string][] = [["a", "s"], ["b", "s"], ["c", "a"], ["c", "b"], ["d", "c"], ["s", "x"]];
  it("counts each downstream work once, at its shortest distance", () => expect([...reachable("s", edges, 3)]).toEqual([["a", 1], ["b", 1], ["c", 2], ["d", 3]]));
  it("lists every chain in citing order", () => expect(paths("s", "c", edges)).toEqual([["s", "a", "c"], ["s", "b", "c"]]));
});

describe("exports", () => {
  it("neutralises spreadsheet formulas and quotes separators", () => expect(toCsv([{ a: "=HYPERLINK(1)", b: 'x,"y"', c: -3 }])).toBe(`a,b,c\n'=HYPERLINK(1),"x,""y""",-3`));
  it("writes GraphML with citing -> cited edges and escaped text", () => {
    const paper = data<Paper>("papers/W2117847125.json");
    const xml = toGraphml(paper);
    expect(xml).toContain('edgedefault="directed"');
    expect(xml).toContain(`target="${paper.id}"`);
    expect(xml).not.toContain(`<edge source="${paper.id}"`);
    expect(xml).not.toMatch(/&(?!amp;|lt;|gt;|quot;)/);
  });
  it("gives the same export id for the same content, with sources and limits", async () => {
    const mf = data<Manifest>("manifest.json");
    const a = await envelope(mf, mf.observed, { q: 1 }, [1, 2]);
    const b = await envelope(mf, mf.observed, { q: 1 }, [1, 2]);
    const c = await envelope(mf, mf.observed, { q: 2 }, [1, 2]);
    expect(a.export_id).toBe(b.export_id);
    expect(a.export_id).not.toBe(c.export_id);
    expect(a.sources.length).toBeGreaterThan(0);
    expect(a.limitations.length).toBeGreaterThan(0);
  });
});

describe("watchlist", () => {
  it("separates newly indexed from newly published", () => {
    const before = { doi: "d", title: "t", status: "retracted", events: 1, citers: ["a"], checked: "2026-01-01" };
    expect(diffCiters(before, [{ id: "a", date: "2020-01-01" }, { id: "b", date: "2019-01-01" }, { id: "c", date: "2026-06-01" }])).toEqual({ newlyIndexed: 2, newlyPublished: 1 });
  });
});

describe("research experiment", () => {
  const corpus = data<Summary[]>("corpus.json");
  it("is deterministic and leaves hand-picked cases out by default", () => {
    const a = runExperiment(DEFAULT_CONFIG, corpus);
    expect(runExperiment(DEFAULT_CONFIG, [...corpus].reverse())).toEqual(a);
    const all = runExperiment({ ...DEFAULT_CONFIG, include_documented_cases: true }, corpus);
    const n = (r: typeof a) => r.rows.reduce((s, x) => s + x.n, 0);
    expect(n(all)).toBeGreaterThan(n(a));
  });
  it("rejects unknown settings", () => expect(() => runExperiment({ ...DEFAULT_CONFIG, metric: "nope" as never }, corpus)).toThrow());
});

describe("Indonesian dictionary", () => {
  const files = (dir: URL): URL[] => readdirSync(dir).flatMap((f) => {
    const url = new URL(f, dir);
    return statSync(url).isDirectory() ? files(new URL(f + "/", dir)) : /\.tsx?$/.test(f) ? [url] : [];
  });
  const used = new Set<string>();
  for (const f of files(new URL("../src/", import.meta.url)))
    for (const m of readFileSync(f, "utf8").matchAll(/(?<![\w.])[tm]\(\s*("(?:[^"\\\n]|\\.)*")/g)) used.add(JSON.parse(m[1]));
  it("covers every translatable string", () => {
    expect(used.size).toBeGreaterThan(400);
    expect([...used].filter((s) => !(s in ID))).toEqual([]);
  });
  it("keeps the same placeholders", () => {
    const holes = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();
    expect(Object.entries(ID).filter(([en, id]) => holes(en) !== holes(id))).toEqual([]);
  });
});
