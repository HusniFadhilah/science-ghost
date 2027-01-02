/** Mirrors pipeline/sg/common.py; parity is tested with shared/normalization_fixtures.json. */
const DOI = /10\.\d{4,9}\/\S+/i;

export function normalizeDoi(value: string | null | undefined): string | null {
  if (!value) return null;
  let text = String(value).normalize("NFKC");
  try { text = decodeURIComponent(text); } catch { /* keep as typed */ }
  const m = text.trim().match(DOI);
  if (!m) return null;
  let doi = m[0].replace(/[.,;:"'>\]}]+$/, "");
  const count = (c: string) => doi.split(c).length - 1;
  while (doi.endsWith(")") && count(")") > count("(")) doi = doi.slice(0, -1).replace(/[.,;:]+$/, "");
  return doi.toLowerCase();
}

export function normalizeTitle(value: string | null | undefined): string {
  return String(value ?? "")
    .normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
    .replace(/^\s*(retracted( article)?|withdrawn|retraction)\s*[:\-–—]\s*/, "")
    .replace(/&/g, " and ")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}
