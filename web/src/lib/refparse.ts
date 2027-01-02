/** Bibliography parsing. Everything runs in the browser; nothing is uploaded. */
import { normalizeDoi } from "./normalize";

export interface RefEntry { raw: string; doi: string | null; title: string | null; year: string | null; surname: string | null; key?: string; }

const year = (s: string) => s.match(/\b(19|20)\d{2}\b/)?.[0] ?? null;
const clean = (s: string) => s.replace(/[{}]/g, "").replace(/\\[a-zA-Z]+\s*/g, "").replace(/\s+/g, " ").trim();
const surnameOf = (author: string | null) => {
  if (!author) return null;
  const first = author.split(/\s+and\s+|;/)[0].trim();
  return clean(first.includes(",") ? first.split(",")[0] : first.split(/\s+/).pop() ?? "") || null;
};

function bibtex(text: string): RefEntry[] {
  return text.split(/(?=^\s*@\w+\s*\{)/m).filter((b) => /^\s*@(?!comment|string|preamble)\w+\s*\{/i.test(b)).map((block) => {
    const field = (name: string) => {
      const m = block.match(new RegExp(`(?:^|[,\\s])${name}\\s*=\\s*`, "i"));
      if (!m) return null;
      let i = m.index! + m[0].length;
      const open = block[i];
      if (open !== "{" && open !== '"') return clean(block.slice(i).split(/[,\n}]/)[0]);
      let depth = 0, out = "";
      for (; i < block.length; i++) {
        const c = block[i];
        if (c === "{") depth++; else if (c === "}") depth--;
        out += c;
        if (open === "{" && depth === 0) break;
        if (open === '"' && c === '"' && out.length > 1 && depth === 0) break;
      }
      return clean(out.slice(1, -1));
    };
    return { raw: block.trim(), key: block.match(/\{\s*([^,\s]+)/)?.[1], doi: normalizeDoi(field("doi") ?? field("url")), title: field("title"), year: year(field("year") ?? field("date") ?? ""), surname: surnameOf(field("author")) };
  });
}

function ris(text: string): RefEntry[] {
  return text.split(/^ER\s{2}-.*$/m).filter((b) => /^TY\s{2}-/m.test(b)).map((block) => {
    const get = (...tags: string[]) => { for (const t of tags) { const m = block.match(new RegExp(`^${t}\\s{2}-\\s*(.+)$`, "m")); if (m) return m[1].trim(); } return null; };
    return { raw: block.trim(), doi: normalizeDoi(get("DO", "UR", "L3")), title: get("TI", "T1"), year: year(get("PY", "Y1", "DA") ?? ""), surname: surnameOf(get("AU", "A1")) };
  });
}

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) { if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else quoted = false; } else cell += c; }
    else if (c === '"') quoted = true;
    else if (c === ",") { row.push(cell); cell = ""; }
    else if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; }
    else if (c !== "\r") cell += c;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  return rows.filter((r) => r.some((c) => c.trim()));
}

function csv(text: string): RefEntry[] | null {
  const rows = parseCsv(text);
  const head = rows[0]?.map((h) => h.trim().toLowerCase()) ?? [];
  const col = (...names: string[]) => head.findIndex((h) => names.includes(h));
  const d = col("doi"), t = col("title"), y = col("year", "publication year"), a = col("author", "authors");
  if (d < 0 && t < 0) return null;
  return rows.slice(1).map((r) => ({ raw: r.join(", "), doi: normalizeDoi(r[d]), title: r[t] || null, year: year(r[y] ?? ""), surname: surnameOf(r[a] ?? null) }));
}

/** Free text: one reference per line, or wrapped lines under [n] / n. numbering. */
export function splitPlain(text: string): string[] {
  const lines = text.replace(/\r/g, "").split("\n").map((l) => l.trim());
  const numbered = lines.filter((l) => /^(\[\d{1,4}\]|\d{1,4}[.)])\s+/.test(l)).length >= 2;
  const out: string[] = [];
  for (const line of lines) {
    if (!line) continue;
    if (/^(#{1,6}\s*)?(references|bibliography|daftar pustaka|works cited)\s*:?$/i.test(line)) continue;
    if (numbered && out.length && !/^(\[\d{1,4}\]|\d{1,4}[.)])\s+/.test(line)) out[out.length - 1] += (out[out.length - 1].endsWith("-") || /\/$/.test(out[out.length - 1]) ? "" : " ") + line;
    else out.push(line.replace(/^[-*+]\s+/, ""));
  }
  return out;
}

export function plainEntry(raw: string): RefEntry {
  const body = raw.replace(/^(\[\d{1,4}\]|\d{1,4}[.)])\s+/, "");
  const quoted = body.match(/[“"]([^”"]{15,})[”"]/)?.[1];
  const apa = body.match(/\((?:19|20)\d{2}[a-z]?\)\.\s*([^.?!]{15,}[.?!])/)?.[1];
  const sentences = body.split(/(?<=[.?!])\s+/).filter((s) => s.length > 25 && !/doi|https?:/i.test(s));
  const title = quoted ?? apa ?? sentences.sort((a, b) => b.length - a.length)[0] ?? null;
  return { raw, doi: normalizeDoi(raw.match(/10\.\d{4,9}\/\S+/i)?.[0]), title: title?.replace(/[.,]$/, "") ?? null, year: year(body), surname: body.match(/^([\p{L}'’-]{2,})/u)?.[1] ?? null };
}

export function parseReferences(text: string): { format: string; entries: RefEntry[] } {
  if (/^\s*@\w+\s*\{/m.test(text)) return { format: "BibTeX", entries: bibtex(text) };
  if (/^TY\s{2}-/m.test(text)) return { format: "RIS", entries: ris(text) };
  const first = text.trim().split("\n")[0]?.toLowerCase() ?? "";
  if (first.includes(",") && /(^|,)\s*"?(doi|title)"?\s*(,|$)/.test(first)) { const e = csv(text.trim()); if (e) return { format: "CSV", entries: e }; }
  return { format: "Text", entries: splitPlain(text).map(plainEntry) };
}
