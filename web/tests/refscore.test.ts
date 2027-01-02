import { describe, expect, it } from "vitest";
import model from "../src/lib/ref_model.json";
import { buildMatcher } from "../src/lib/match";
import { prepare, score } from "../src/lib/refscore";
import type { RwIndex } from "../src/lib/types";

describe("reference confidence score", () => {
  it("reproduces the Python model on exported cases", () => {
    expect(model.parity.length).toBeGreaterThan(40);
    for (const c of model.parity) expect(score(prepare(c.query), c.record)).toBeCloseTo(c.score, 5);
  });

  const index: RwIndex = { statuses: ["retracted"], retrieved: "x", records: [
    ["10.1/a", "Surface chemistry of porous carbon electrodes for sodium storage applications", 0, "2020-01-01", null, "2015", "Okafor"],
    ["10.1/b", "Randomised trial of an unrelated dietary supplement in healthy volunteers", 0, "2019-01-01", null, "2012", "Lindqvist"]] };
  const match = buildMatcher(index);

  it("suggests a record from a bare string with a typo, and asks for confirmation", () => {
    const raw = "Okafor, C. (2015). Surface chemistry of porus carbon electrodes for sodium storage applications. J. Mater. 4, 1-9.";
    const m = match({ raw, doi: null, title: null, year: "2015", surname: "Okafor" }, true);
    expect(m.candidate?.doi).toBe("10.1/a");
    expect(m.needsReview).toBe(true);
    expect(m.confidence).toBeGreaterThanOrEqual(model.threshold);
  });

  it("stays silent for an unrelated reference", () => {
    const raw = "Moreau, P. (2018). Soil moisture retrieval from satellite radar over temperate grassland. Remote Sens. 10, 5.";
    expect(match({ raw, doi: null, title: null, year: "2018", surname: "Moreau" }, true).method).toBe("none");
  });
});
