import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { SLUGS, compareMetrics, csv, type LabIndex, type ModuleData } from "@/lib/lab";

const data = <T>(name: string): T => JSON.parse(readFileSync(new URL("../public/data/lab/" + name, import.meta.url), "utf8"));

describe("research laboratory data", () => {
  it("has a page payload for every module, with evidence behind it", () => {
    const index = data<LabIndex>("index.json");
    expect(index.modules.map((m) => m.slug)).toEqual(SLUGS);
    for (const slug of SLUGS) {
      const d = data<ModuleData>(`${slug}.json`);
      expect(d.findings.length).toBeGreaterThan(0);
      expect(d.runs.some((r) => r.status === "completed")).toBe(true);
      expect(d.audit.find((a) => a.item === "Run recorded in registry")?.state).toBe("pass");
    }
  });
  it("never reports modules without human labels as completed", () => {
    for (const slug of ["intent", "claims"]) expect(data<ModuleData>(`${slug}.json`).status).toBe("Requires manual review");
  });
  it("shows no model label to annotators and only reusable text", () => {
    const sample = data<Record<string, string>[]>("intent_sample.json");
    for (const p of sample) {
      expect(Object.keys(p)).not.toContain("rule_labels");
      expect(["cc by", "cc0"]).toContain(p.license.toLowerCase());
    }
    for (const c of data<{ claim_license: string }[]>("claim_review.json")) expect(c.claim_license).toMatch(/^(cc-by|cc-by-sa|cc0|public-domain)$/);
  });
  it("alerts state cutoff, horizon, model version and an interval around the score", () => {
    const cells = data<Record<string, { horizon_months: number; model_version: string; alerts: { cutoff: string; score: number; low: number; high: number }[] }>>("alerts.json");
    for (const c of Object.values(cells)) {
      expect(c.horizon_months).toBeGreaterThan(0);
      expect(c.model_version).toContain("module_09");
      for (const a of c.alerts) expect(a.low <= a.score && a.score <= a.high && a.cutoff.length === 10).toBe(true);
    }
  });
  it("publishes no draft manuscript", () => {
    const files = readdirSync(new URL("../public/data/lab/files/", import.meta.url));
    expect(files.filter((f) => /\.(docx|tex)$/.test(f) || /^module_\d+\.md$/.test(f))).toEqual([]);
    expect(files.length).toBeGreaterThan(0);
  });
  it("keeps machine pre-annotation out of the public registry", () => {
    const rows = data<{ name: string }[]>("registry.json");
    expect(rows.some((r) => r.name === "llm_preannotation")).toBe(false);
    expect(data<unknown[]>("intent_sample.json").length).toBe(178);
  });
  it("compares runs and neutralises spreadsheet formulas", () => {
    expect(compareMetrics({ a: 1, b: 2 }, { a: 1, b: 3, c: 1 })).toEqual({ shared: 2, changed: ["b"], onlyOne: ["c"] });
    expect(csv(["x"], [['=1+1 "q"']])).toBe('"x"\n"\'=1+1 ""q"""\n');
  });
});
