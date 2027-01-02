import { readFileSync } from "node:fs";
import { expect, test as base, type Page } from "@playwright/test";

const DOI = "10.1016/s0140-6736(97)11096-0";
const ID = "W2117847125";

/** Every test fails on a script error, and records requests that leave the local server. */
const test = base.extend<{ external: string[]; errors: string[] }>({
  errors: [async ({ page }, use) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
    await use(errors);
    expect(errors).toEqual([]);
  }, { auto: true }],
  external: [async ({ page }, use) => {
    const external: string[] = [];
    page.on("request", (r) => { const u = new URL(r.url()); if (u.protocol.startsWith("http") && u.hostname !== "127.0.0.1") external.push(r.url()); });
    await use(external);
  }, { auto: true }],
});

async function downloadText(page: Page, kind: string) {
  const [file] = await Promise.all([page.waitForEvent("download"), page.locator(`button[data-export="${kind}"]`).first().click()]);
  return { name: file.suggestedFilename(), text: readFileSync(await file.path(), "utf8") };
}

test("trace a DOI and export it with provenance", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("DOI, title or author").first().fill("https://doi.org/" + DOI.toUpperCase());
  await page.getByRole("button", { name: "TRACE A PAPER" }).first().click();
  await expect(page).toHaveURL(new RegExp(`/publication/\\?id=${ID}`));
  await expect(page.getByText("Status history").first()).toBeVisible();

  const json = await downloadText(page, "json");
  const body = JSON.parse(json.text);
  expect(body.export_id).toMatch(/^sg-[0-9a-f]{16}$/);
  expect(json.name).toContain(body.export_id);
  expect(body.filters.seed_doi).toBe(DOI);
  expect(body.sources.length).toBeGreaterThan(0);
  expect(body.limitations.length).toBeGreaterThan(0);
  expect(body.data.records.length).toBeGreaterThan(3000);
  expect(JSON.parse((await downloadText(page, "json")).text).export_id).toBe(body.export_id);

  expect((await downloadText(page, "csv")).text.split("\n")[0]).toContain("export_id");
  expect((await downloadText(page, "graphml")).text).toContain("<graphml");
  expect((await downloadText(page, "md")).text).toContain("R_post");
});

test("network graph renders and has a table alternative", async ({ page }) => {
  await page.goto(`/network/?id=${ID}`);
  await expect.poll(async () => Number(await page.locator(".graph").first().getAttribute("data-ready")), { timeout: 45_000 }).toBeGreaterThan(50);
  await expect(page.locator("table").first()).toBeAttached();
});

test("time machine does not show later status earlier", async ({ page }) => {
  await page.goto(`/time-machine/?id=${ID}`);
  const slider = page.getByRole("slider", { name: "Timeline" });
  // The page header shows today's status; this pill sits next to the slider and follows the chosen date.
  const atDate = slider.locator("xpath=..").locator(".pill");
  await slider.focus();
  await page.keyboard.press("Home");
  await expect(slider).toHaveAttribute("aria-valuetext", /^199/);
  await expect(atDate).not.toHaveText(/Retracted/i);
  await page.keyboard.press("End");
  await expect(atDate).toHaveText(/Retracted/i);
});

test("reference check from pasted text stays on the device", async ({ page, external }) => {
  await page.goto("/reference-shield/");
  await page.getByLabel("Paste references").fill(`@article{a, title={Some title}, doi={${DOI}}}\n@article{b, title={A wholly unrelated and invented work}, doi={10.9999/nothing}}`);
  await page.getByRole("button", { name: "Check references" }).click();
  const items = page.getByTestId("shield-results").locator(":scope > li");
  await expect(items).toHaveCount(2);
  await expect(items.first()).toContainText(/Retracted/i);
  await expect(items.nth(1)).toContainText("does not certify");
  const csv = await downloadText(page, "csv");
  expect(csv.text).toContain("exact_doi");
  expect(external).toEqual([]);
});

test("reference check from DOCX and PDF files", async ({ page, browser, external }) => {
  await page.goto("/reference-shield/");
  const input = page.locator('input[type="file"]');
  await input.setInputFiles("e2e/fixtures/references.docx");
  const items = page.getByTestId("shield-results").locator(":scope > li");
  await expect(items).toHaveCount(2);
  await expect(items.first()).toContainText(/Retracted/i);

  const maker = await browser.newPage();
  await maker.setContent(`<p>References</p><p>[1] Obokata H. Stimulus-triggered fate conversion. 2014. doi:10.1038/nature12968</p>`);
  const pdf = await maker.pdf();
  await maker.close();
  await input.setInputFiles({ name: "refs.pdf", mimeType: "application/pdf", buffer: pdf });
  await expect(items).toHaveCount(1);
  await expect(items.first()).toContainText(/Retracted/i);
  expect(external).toEqual([]);
});

test("manuscript audit stays on the device", async ({ page, external }) => {
  await page.goto("/manuscript-audit/");
  await page.getByRole("button", { name: "Load a short example" }).click();
  await page.getByRole("button", { name: "Audit", exact: true }).click();
  await expect(page.getByTestId("audit-results").locator("li").first()).toBeVisible();
  await page.getByRole("button", { name: "Delete from this page" }).click();
  await expect(page.getByLabel("Paste manuscript")).toHaveValue("");
  expect(external).toEqual([]);
});

test("live lookup of a DOI outside the corpus (services mocked)", async ({ page }) => {
  const work = { id: "https://openalex.org/W1", doi: "https://doi.org/10.5555/mock", title: "Mocked record for testing", publication_date: "2010-03-01", type: "article", is_retracted: true, authorships: [], referenced_works: [] };
  const citer = { ...work, id: "https://openalex.org/W2", doi: "https://doi.org/10.5555/citer", title: "A mocked citing record", publication_date: "2016-05-02", is_retracted: false, referenced_works: [work.id] };
  await page.route("https://api.openalex.org/**", (route) => route.fulfill({ json: route.request().url().includes("filter=cites") ? { meta: { count: 1 }, results: [citer] } : work, headers: { "access-control-allow-origin": "*" } }));
  await page.route("https://api.crossref.org/**", (route) => route.fulfill({ json: { message: { "updated-by": [{ type: "retraction", DOI: "10.5555/notice", source: "publisher", updated: { "date-parts": [[2014, 1, 15]] } }] } }, headers: { "access-control-allow-origin": "*" } }));
  await page.goto("/publication/?doi=10.5555%2Fmock");
  await expect(page.getByText("Mocked record for testing").first()).toBeVisible();
  await expect(page.getByText("Status history").first()).toBeVisible();
});

test("Indonesian interface keeps original titles and persists", async ({ page }) => {
  await page.goto(`/publication/?id=${ID}`);
  await page.getByRole("button", { name: "ID", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "id");
  await expect(page.getByText("Riwayat status").first()).toBeVisible();
  await expect(page.getByText(/Ileal-lymphoid-nodular/i).first()).toBeVisible();
  await page.reload();
  await expect(page.getByText("Riwayat status").first()).toBeVisible();
});

const ROUTES = ["/", "/search/?q=vaccine", `/publication/?id=${ID}`, `/network/?id=${ID}`, `/time-machine/?id=${ID}`, `/propagation/?id=W2114648293`, `/ghost-path/?id=W2114648293`,
  "/persistence/", "/contexts/", "/reference-shield/", "/manuscript-audit/", "/compare/", "/forecast/", "/claim-trace/", "/lab/", "/watchlists/", "/datasets/", "/methods/", "/about/"];

for (const lang of ["en", "id"]) {
  test(`all pages load without sideways scrolling on a phone (${lang})`, async ({ page }) => {
    test.setTimeout(240_000);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.addInitScript((l) => localStorage.setItem("sg:lang", JSON.stringify(l)), lang);
    for (const route of ROUTES) {
      await page.goto(route);
      await expect(page.locator("h1").first(), route).toBeVisible();
      await page.waitForLoadState("networkidle");
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), route).toBeLessThanOrEqual(0);
    }
  });
}

test("manuscript audit prints each reference number once", async ({ page }) => {
  await page.goto("/manuscript-audit/");
  await page.getByRole("button", { name: "Load a short example" }).click();
  await page.getByRole("button", { name: "Audit", exact: true }).click();
  await expect(page.getByTestId("audit-results")).not.toContainText(/\[\d+\] \[\d+\]/);
});

test("claim judgements stay in this browser and can be deleted", async ({ page }) => {
  await page.goto("/claim-trace/");
  await page.getByLabel("Publication (with retrieved passages)").selectOption({ index: 1 });
  const judgement = page.getByLabel("Your judgement").first();
  await judgement.selectOption({ index: 1 });
  expect(await page.evaluate(() => localStorage.getItem("sg:claims"))).not.toBeNull();
  await page.getByRole("button", { name: "Delete my judgements" }).click();
  await expect(judgement).toHaveValue("");
  expect(await page.evaluate(() => localStorage.getItem("sg:claims"))).toBeNull();
});

test("research laboratory: module pages, manual annotation and export", async ({ page }) => {
  await page.goto("/lab/");
  await expect(page.getByRole("link", { name: "10 · Temporal Graph Benchmark Lab" })).toBeVisible();
  await page.getByRole("link", { name: "02 · Citation Intent Inspector" }).click();
  await expect(page.getByRole("heading", { name: "Manual annotation" })).toBeVisible();
  await page.getByLabel("critical", { exact: true }).check();
  await expect(page.getByText("1 of 178 labelled")).toBeVisible();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Export annotations (CSV)" }).click()]);
  const text = readFileSync(await file.path(), "utf8");
  expect(text.split("\n")[0]).toContain('"labels","annotator_note"');
  expect(text).toContain('"critical"');
});

test("research laboratory: every tab of every module renders", async ({ page }) => {
  for (const slug of ["persistence", "intent", "survival", "disciplines", "forecast", "pathways", "references", "claims", "early-warning", "graph-benchmark"]) {
    await page.goto(`/lab/${slug}/`);
    for (const tab of ["Data and method", "Results", "Reproducibility", "Manuscript", "Overview"]) await page.getByRole("button", { name: tab, exact: true }).click();
    await expect(page.getByRole("heading", { name: "Key findings" })).toBeVisible();
    await page.getByRole("button", { name: "Results", exact: true }).click();
    for (const img of await page.locator("main img").all()) {
      await img.scrollIntoViewIfNeeded();
      await expect.poll(() => img.evaluate((e: HTMLImageElement) => e.complete && e.naturalWidth > 0)).toBe(true);
    }
  }
});

test("research laboratory: alerts, registry comparison and a phone screen in Indonesian", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/lab/early-warning/");
  await expect(page.getByRole("heading", { name: "Alert records" })).toBeVisible();
  await page.getByRole("button", { name: "ID", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Catatan peringatan" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.goto("/lab/registry/");
  await page.getByLabel("Modul", { exact: true }).selectOption("module_01");
  const boxes = page.locator("tbody input[type=checkbox]");
  await boxes.nth(0).check();
  await boxes.nth(1).check();
  await expect(page.getByRole("heading", { name: "Perbandingan" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
