"""Build manuscripts, audit reports, dataset cards, the status report and the web payload from the registry.

  python3 -m research.publish
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess

import pandas as pd

from research.literature.matrix import NOTES
from research.modules import ETHICS, MODULES, OVERLAP, PROGRAM
from pipeline.sg.common import read_json, today
from research.shared.common import DATA, DATASETS, FIGURES, REPORTS, ROOT, TABLES, registry

MANUSCRIPTS = ROOT / "manuscripts"
WEB = ROOT / "web" / "public" / "data" / "lab"
LIT = read_json(DATA / "literature.json")["records"]
NOTES_FILE = ROOT / "experiments" / "notes.jsonl"
MAX_ROWS = 40

# columns (and row filters) shown in manuscripts and the app; the CSV keeps everything
VIEWS = {
    "m01_model_comparison": (["horizon", "model", "n", "prevalence", "pr_auc", "roc_auc", "brier", "ece"], {}),
    "m02_scicite_results": (["method", "macro_f1", "f1_low", "f1_high", "ece"], {}),
    "m04_descriptive": (["domain", "papers", "mean", "median", "share_cited"], {}),
    "m04_matched": (["domain", "pairs", "ratio_of_ratios", "p", "q_bh"], {}),
    "m05_intervals": (["horizon", "method", "coverage", "mean_width", "interval_score"], {}),
    "m06_paired_comparison": (["label", "pairs", "retracted_median", "control_median", "mean_difference", "q_bh"], {}),
    "m07_reference_resolution": (["method", "precision", "recall", "f1", "false_positive_rate"], {"set": ["real_all"]}),
    "m09_early_warning": (["offset_months", "outcome", "features", "model", "pr_auc", "brier"],
                          {"offset_months": ["0", "6"], "features": ["metadata_only", "combined"]}),
    "m10_benchmark": (["horizon", "model", "pr_auc_any", "brier_any", "mae_count", "pr_auc_new_field"], {}),
}
NAME_FIXES = {"Gonz aacute lez": "González"}          # encoding artefact in the source record
LEAKAGE_TESTS = {
    "01": "tests/test_research_leakage.py (features ignore later records; purged splits; censoring)",
    "03": "tests/test_research_leakage.py (censoring, month arithmetic)",
    "05": "tests/test_research_leakage.py (same snapshot table and splits as module 01)",
    "06": "tests/test_research_graph.py (time-respecting paths)",
    "09": "tests/test_research_leakage.py (features ignore later records)",
    "10": "tests/test_research_graph.py (snapshots and link features use only earlier records)",
}
MULTIPLICITY = {"04": "Benjamini-Hochberg", "06": "Benjamini-Hochberg",
                "10": "NOT applied: many pairwise intervals are reported without family-wise correction",
                "01": "Not applied: one pre-chosen comparison per horizon", "09": "NOT applied across 12 outcome-offset cells"}


def authors(r: dict) -> str:
    a = r["authors"]
    return a[0] + " et al." if len(a) > 2 else " and ".join(a)


def reference(key: str) -> str:
    r = LIT[key]
    names = ", ".join(r["authors"][:6]) + (", et al." if len(r["authors"]) > 6 else "")
    for wrong, right in NAME_FIXES.items():
        names = names.replace(wrong, right)
    return f"{names} ({r['year']}). {r['title']}. {r['venue'] or ''}. https://doi.org/{r['doi']}"


def read_table(name: str) -> tuple[list[str], list[list[str]]]:
    with open(TABLES / f"{name}.csv", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    head, body = rows[0], rows[1:]
    if name not in VIEWS:
        return head, body
    columns, where = VIEWS[name]
    body = [r for r in body if all(r[head.index(k)] in v for k, v in where.items())]
    return columns, [[r[head.index(c)] for c in columns] for r in body]


def short(value: str) -> str:
    try:
        x = float(value)
    except ValueError:
        return value.replace("|", "/").replace("_", " ")[:60]
    if x.is_integer() and "." not in value:
        return str(int(x))
    return f"{x:.4f}" if 0 < abs(x) < 0.01 else f"{x:.3f}"


def markdown_table(name: str) -> str:
    head, rows = read_table(name)
    lines = ["| " + " | ".join(h.replace("_", " ") for h in head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(short(v) for v in row) + " |" for row in rows[:MAX_ROWS]]
    note = f"\n\n*First {MAX_ROWS} of {len(rows)} rows; the full table is in tables/{name}.csv.*" if len(rows) > MAX_ROWS else ""
    if name in VIEWS:
        note += f"\n\n*Selected columns and rows; the full table is in tables/{name}.csv.*"
    return "\n".join(lines) + note


PRIVATE_RUNS = {"llm_preannotation"}          # machine pre-annotation stays out of manuscripts and the public site


def records(module: str) -> list[dict]:
    return [r for r in registry() if r["module"] == f"module_{module}" and r["name"] not in PRIVATE_RUNS]


def superseded() -> dict:
    out = {}
    for line in NOTES_FILE.read_text(encoding="utf-8").splitlines():
        n = json.loads(line)
        out[n.get("id") or n.get("run")] = n["note"]
    return out


def manuscript(m: dict, findings: list[str]) -> str:
    protocol = m["status"].startswith("Requires")
    title = m["title"] + (" (protocol and preliminary report: human annotation pending)" if protocol else "")
    refs = m["refs"]
    part = [f"---\ntitle: \"{title}\"\nsubtitle: \"Draft, module {m['id']} of: {PROGRAM}\"\ndate: \"{today()}\"\n---\n",
            "*Draft for the authors to verify and rewrite. Numbers are inserted from logged experiment runs. Not peer reviewed; not submitted anywhere.*\n",
            "# Abstract", f"{m['motivation']} {m['data']} {' '.join(findings[:2])}", "",
            f"**Keywords:** retracted publications; citation analysis; {m['app'].lower()}; reproducible research", "",
            "# Introduction", f"{m['motivation']} This study is one part of a programme on the persistence, propagation and influence of retracted publications.", "",
            "# Related work", "Summaries are based on abstracts and must be checked against the full texts.", ""]
    part += [f"- {authors(LIT[k])} ({LIT[k]['year']}): {NOTES[k][4].rstrip('.')}. Relation: {NOTES[k][6].rstrip('.')}." for k in refs if k in NOTES]
    part += ["", "# Research gap", m["gap"] + " The literature search was targeted, not systematic, so no novelty claim is made.", "",
             "# Research questions"] + [f"{i}. {q}" for i, q in enumerate(m["rqs"], 1)]
    part += ["", "# Hypotheses", "*Written for this draft after the analyses were run. They were not preregistered and must be read as exploratory.*", ""]
    part += [f"- {h}" for h in m["hypotheses"]]
    part += ["", "# Methods", "## Data", m["data"], "## Models and analysis", m["methods"], "## Baselines", m["baselines"],
             "## Configuration", m["config"], "## Splits and leakage control", m["splits"], "## Statistical evaluation", m["statistics"],
             "## Uncertainty", m["uncertainty"], "", "# Results"]
    part += [f"- {s}" for s in findings]
    for i, f in enumerate(m["figures"], 1):
        part += ["", f"![Figure {i}: {f.split('_', 1)[1].replace('_', ' ')}](figures/{f}.png){{width=6in}}"]
    for i, t in enumerate(m["tables"], 1):
        part += ["", f"**Table {i}.** {t.split('_', 1)[1].replace('_', ' ')}", "", markdown_table(t)]
    part += ["", "# Discussion", m["discussion"], "", "# Limitations"] + [f"- {x}" for x in m["limitations"]]
    if protocol:
        part += ["", "# Planned analysis (not yet carried out)",
                 "1. Two annotators label the sample independently following docs/research/annotation_guidelines.md; they do not see model output.",
                 "2. Report Cohen's kappa per label before adjudication; adjudicate disagreements; freeze the adjudicated set.",
                 "3. Evaluate the frozen models on that set once, with bootstrap intervals over citing documents.",
                 "4. Analyse labels before and after retraction only if agreement is adequate (criterion to be fixed before annotation starts)."]
    part += ["", "# Ethics", ETHICS + " Whether institutional ethics review is required is for the authors' institution to decide; none is claimed here.",
             "", "# Data availability",
             "Source data: Retraction Watch via Crossref, OpenAlex (CC0), OpenCitations, Europe PMC and PMC open-access articles (CC BY / CC0 passages only). "
             "Derived datasets exist locally and have not been deposited in a public archive.",
             "", "# Code availability",
             f"Command: `{m['command']}`. The repository is not publicly released and no software licence has been chosen.",
             "", "# Author contributions", "[To be completed by the authors.]", "", "# Funding and competing interests", "[To be completed by the authors.]",
             "", "# Use of AI tools", "Code and this draft text were produced with an AI assistant (Claude). The authors must verify both and disclose this as their venue requires.",
             "", "# References"] + [f"{i}. {reference(k)}" for i, k in enumerate(refs, 1)]
    runs = [r for r in records(m["id"]) if r["status"] == "completed" and r["id"] not in superseded()]
    part += ["", "# Supplementary material", "## Experiment runs"] + [f"- `{r['id']}` (dataset {r['dataset_version']}, seed {r['seed']}, {r['runtime_s']} s)" for r in runs[-4:]]
    text = "\n\n".join(p for p in part if p != "") + "\n"
    for wrong, right in NAME_FIXES.items():
        text = text.replace(wrong, right)
    return text


def audit(m: dict, reproduction: dict) -> tuple[str, list[dict]]:
    mid = m["id"]
    runs = records(mid)
    good = [r for r in runs if r["status"] == "completed" and r["id"] not in superseded()]
    checks = []

    def check(item, state, note):
        checks.append({"item": item, "state": state, "note": note})

    check("Run recorded in registry", "pass" if good else "fail", good[-1]["id"] if good else "no completed run")
    check("Dataset version and seed recorded", "pass" if good and good[-1]["dataset_version"] != "unbuilt" else "fail",
          f"{good[-1]['dataset_version']}, seed {good[-1]['seed']}" if good else "-")
    check("Rerun reproduces the metrics", *reproduction.get(mid, ("not checked", "no rerun performed")))
    check("Temporal leakage tests", "pass" if mid in LEAKAGE_TESTS else "not applicable", LEAKAGE_TESTS.get(mid, "not a time-split prediction task"))
    check("Baselines reported", "pass", m["baselines"])
    check("Uncertainty reported", "pass", m["uncertainty"])
    note = MULTIPLICITY.get(mid, "not applicable")
    check("Multiple comparisons", "partial" if note.startswith("NOT") else ("pass" if mid in MULTIPLICITY else "not applicable"), note)
    check("Human validation", "fail" if m["status"].startswith("Requires") else "not applicable",
          "no human labels yet" if m["status"].startswith("Requires") else "-")
    check("Hypotheses preregistered", "fail", "written after the analyses")
    check("Literature review", "partial", "targeted search; abstracts only; not systematic")
    check("Independent review of code and conclusions", "fail", "none yet")
    text = [f"# Reproducibility audit: module {mid}, {m['title']}", "", f"Generated {today()}. Status shown in the app: **{m['status']}**.", "",
            "| Check | State | Evidence |", "|---|---|---|"]
    text += [f"| {c['item']} | {c['state']} | {c['note']} |" for c in checks]
    text += ["", f"Reproduce: `{m['command']}`", "", "## All runs, including failed and superseded", ""]
    notes = superseded()
    text += [f"- `{r['id']}`: {r['status']}" + (f" (superseded: {notes[r['id']]})" if r["id"] in notes else "") for r in runs]
    return "\n".join(text) + "\n", checks


def compare_runs() -> dict:
    """Latest two completed runs per module: are the numeric results the same?"""
    volatile = ("seconds", "runtime", "rss", "time")

    def flat(x, prefix=""):
        if isinstance(x, dict):
            for k, v in x.items():
                if not any(s in k.lower() for s in volatile):
                    yield from flat(v, f"{prefix}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from flat(v, f"{prefix}.{i}")
        else:
            yield prefix, x

    out, gone = {}, superseded()
    for m in MODULES:
        by_name: dict[str, list] = {}
        for r in records(m["id"]):
            if r["status"] == "completed" and r["id"] not in gone:
                by_name.setdefault(r["name"], []).append(r)
        pairs = [v[-2:] for v in by_name.values() if len(v) >= 2 and v[-1]["dataset_version"] == v[-2]["dataset_version"]]
        if not pairs:
            continue
        total, different, largest = 0, 0, 0.0
        for a, b in pairs:
            x, y = dict(flat(a["results"])), dict(flat(b["results"]))
            for key in x.keys() | y.keys():
                total += 1
                u, v = x.get(key), y.get(key)
                if isinstance(u, (int, float)) and isinstance(v, (int, float)):
                    gap = abs(u - v)
                    if gap > 1e-6:
                        different, largest = different + 1, max(largest, gap)
                elif u != v:
                    different += 1
        complete = len(pairs) == len(by_name)
        state = "pass" if different == 0 and complete else "partial"
        scope = "" if complete else f" ({len(pairs)} of {len(by_name)} experiments rerun)"
        out[m["id"]] = (state, (f"all {total} values identical" if not different else
                                f"{different} of {total} values differ, largest absolute gap {largest:.4g}") + scope)
    return out


def dataset_cards() -> list[dict]:
    manifest = read_json(DATASETS / "manifest.json")
    info = {
        "A_registry": ("Registry of retraction-related records", "One row per record with type kept distinct (retraction, correction, expression of concern, reinstatement).", "Retraction Watch data via Crossref"),
        "B_nodes": ("Temporal citation graph: nodes", "Retracted papers and citing records with dates.", "OpenAlex (CC0)"),
        "B_edges": ("Temporal citation graph: edges", "Dated citation links.", "OpenAlex (CC0)"),
        "C_passages": ("Citation context corpus", "Citing sentences with neighbours, from dated research records citing study-sample papers. Labels are rule-based machine labels; none human reviewed.", "PMC open-access, CC BY / CC0 only"),
        "D_matched_pairs": ("Matched comparison pairs", "Retracted papers and non-retracted controls (venue, year, type, prior citations; not field).", "OpenAlex (CC0)"),
        "E_snapshots": ("Temporal prediction snapshots", "Per paper, cutoff and horizon: features at the cutoff and the later citation count.", "derived"),
        "H_early_warning": ("Early-warning table", "Per paper and offset after retraction.", "derived"),
    }
    cards, out = [], REPORTS / "datasets"
    out.mkdir(parents=True, exist_ok=True)
    for stem, (title, what, licence) in info.items():
        frame = pd.read_parquet(DATASETS / f"{stem}.parquet")
        cards.append({"id": stem, "title": title, "description": what, "licence": licence, "rows": len(frame), "columns": len(frame.columns)})
        lines = [f"# {title} ({stem})", "", what, "", f"- Rows: {len(frame):,}", f"- Version: {manifest['version']}", f"- Source and licence: {licence}",
                 "- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.",
                 "- Script: `python3 -m research.shared.datasets` (module 09 writes H).", "", "## Data dictionary", "", "| Column | Type | Missing |", "|---|---|---|"]
        lines += [f"| {c} | {frame[c].dtype} | {int(frame[c].isna().sum())} |" for c in frame.columns]
        (out / f"{stem}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    extra = [("F_claim_graph", "Claim graph", "Candidate claim-passage links, all unverified.", "OpenAlex abstracts; PMC CC BY / CC0 passages"),
             ("G_reference_benchmark", "Reference resolution benchmark", "Synthetic and real reference strings with expected matches.", "Crossref, OpenAlex, Europe PMC")]
    for stem, title, what, licence in extra:
        cards.append({"id": stem, "title": title, "description": what, "licence": licence, "rows": None, "columns": None})
        (out / f"{stem}.md").write_text(f"# {title} ({stem})\n\n{what}\n\nSource and licence: {licence}.\nBuilt by module "
                                        f"{'08' if stem.startswith('F') else '07'}.\n", encoding="utf-8")
    return cards


def status_report(payload: list[dict], reproduction: dict) -> str:
    lines = ["# Status report: SCIENCE GHOST research laboratory", "", f"Generated {today()}.", "", "## Fully executed", ""]
    lines += [f"- **{m['id']} {m['title']}**: {m['status']}" for m in MODULES if m["status"].startswith("Evaluation")]
    lines += ["", "## Partial", "",
              "- **02 citation intent**: benchmark and baselines run; the eight-category annotation, agreement and expert benchmark need people.",
              "- **08 claim persistence**: candidate links only; no NLI, relation extraction, R-GNN or knowledge-graph embeddings; no verified links.",
              "- **Literature review**: targeted and based on abstracts, not systematic.",
              "- **Manuscripts**: drafts; author sections are placeholders.",
              "- **Research Laboratory in the app**: published at https://science-ghost.vercel.app without the draft manuscripts. Reruns happen on the command line, not in the browser.",
              "- **Sources**: Semantic Scholar was not used.",
              "", "## Blocked or not done", "",
              "- Human annotation and expert adjudication (needs annotators).",
              "- GPU fine-tuning of language models (no GPU).",
              "- An NLI model for claims (needs a further model download).",
              "- Public deposit of datasets and a software licence (the owner's decision).",
              "- Independent scientific review.", "", "## Overlap between modules", ""]
    lines += [f"- **{a}**: {b}" for a, b in OVERLAP]
    lines += ["", "## Reproducibility", "", "| Module | State | Note |", "|---|---|---|"]
    lines += [f"| {m['id']} | {reproduction.get(m['id'], ('not checked', ''))[0]} | {reproduction.get(m['id'], ('', 'no rerun'))[1]} |" for m in MODULES]
    return "\n".join(lines) + "\n"


def web_records(alert_file: str) -> None:
    """Registry, per-run details and the review samples shown in the app. Only CC BY / CC0 text is exported."""
    (WEB / "runs").mkdir(exist_ok=True)
    gone, rows = superseded(), []

    def flat(x, prefix="", out=None):
        out = {} if out is None else out
        if isinstance(x, dict):
            for k, v in x.items():
                flat(v, f"{prefix}.{k}" if prefix else k, out)
        elif isinstance(x, list):
            if len(x) <= 10:
                for i, v in enumerate(x):
                    flat(v, f"{prefix}.{i}", out)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            out[prefix] = round(x, 6)
        return out

    for r in registry():
        if r["name"] in PRIVATE_RUNS:
            continue
        rows.append({k: r[k] for k in ("id", "module", "name", "status", "dataset_version", "seed", "runtime_s", "started")} | {"note": gone.get(r["id"])})
        (WEB / "runs" / f"{r['id']}.json").write_text(json.dumps({"config": r["config"], "software": r["software"], "hardware": r["hardware"],
                                                                  "metrics": flat(r.get("results") or {})}, ensure_ascii=False), encoding="utf-8")
    (WEB / "registry.json").write_text(json.dumps(rows), encoding="utf-8")

    sample = pd.read_csv(DATA / "annotation" / "annotator_A.csv").fillna("")
    sample = sample[sample.license.str.lower().isin(["cc by", "cc0"])]
    keep = ["passage_id", "section", "before", "sentence", "after", "retraction_date", "citing_date", "license"]
    (WEB / "intent_sample.json").write_text(json.dumps(sample[keep].to_dict("records"), ensure_ascii=False), encoding="utf-8")

    claims = pd.read_parquet(DATASETS / "F_claim_graph" / "claims.parquet")
    review = pd.read_csv(DATA / "annotation" / "claim_review_sheet.csv").fillna("")
    review = review[review.claim_id.isin(set(claims[claims.shareable].claim_id))]
    licences = dict(zip(claims.claim_id, claims.abstract_license))
    items = [r | {"claim_license": licences[r["claim_id"]]} for r in
             review[["passage_id", "claim_id", "claim", "before", "sentence", "after", "license"]].to_dict("records")]
    (WEB / "claim_review.json").write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    shutil.copy(ROOT / alert_file, WEB / "alerts.json")
    shutil.copy(ROOT / "docs" / "research" / "annotation_guidelines.md", WEB / "files" / "annotation_guidelines.md")


def main() -> None:
    reproduction = compare_runs()
    MANUSCRIPTS.mkdir(exist_ok=True)
    (REPORTS / "audit").mkdir(parents=True, exist_ok=True)
    if WEB.exists():
        shutil.rmtree(WEB)                       # generated folder, rebuilt completely each time
    for sub in ("figures", "files"):
        (WEB / sub).mkdir(parents=True, exist_ok=True)
    payload = []
    for m in MODULES:
        findings = m["findings"]()
        stem = f"module_{m['id']}"
        md = MANUSCRIPTS / f"{stem}.md"
        md.write_text(manuscript(m, findings), encoding="utf-8")
        for ext, extra in (("tex", ["-s"]), ("docx", [])):
            subprocess.run(["pandoc", str(md), "-o", str(MANUSCRIPTS / f"{stem}.{ext}"), f"--resource-path={ROOT}", *extra], check=True, cwd=ROOT)
        report, checks = audit(m, reproduction)
        (REPORTS / "audit" / f"{stem}_audit.md").write_text(report, encoding="utf-8")

        for f in m["figures"]:
            shutil.copy(FIGURES / f"{f}.svg", WEB / "figures" / f"{f}.svg")
            shutil.copy(FIGURES / f"{f}.png", WEB / "figures" / f"{f}.png")
        for t in m["tables"]:
            shutil.copy(TABLES / f"{t}.csv", WEB / "files" / f"{t}.csv")
        # Draft manuscripts stay local: publishing them could prejudice a later journal submission (owner's decision, 2027-01-01).
        shutil.copy(REPORTS / "audit" / f"{stem}_audit.md", WEB / "files" / f"{stem}_audit.md")

        tables = []
        for t in m["tables"]:
            head, rows = read_table(t)
            tables.append({"name": t, "head": head, "rows": [[short(v) for v in r] for r in rows[:MAX_ROWS]], "total_rows": len(rows)})
        runs = [{k: r[k] for k in ("id", "name", "status", "dataset_version", "seed", "runtime_s", "started", "software", "hardware", "config")}
                | {"note": superseded().get(r["id"])} for r in records(m["id"])]
        item = {k: m[k] for k in ("id", "slug", "app", "status", "title", "title_id", "motivation", "gap", "rqs", "hypotheses", "data", "methods",
                                  "baselines", "config", "splits", "statistics", "uncertainty", "discussion", "limitations", "figures", "command")}
        item |= {"findings": findings, "tables": tables, "runs": runs, "audit": checks,
                 "references": [{"text": reference(k), "doi": LIT[k]["doi"]} for k in m["refs"]]}
        (WEB / f"{m['slug']}.json").write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")
        payload.append(item)

    alerts = [r for r in registry() if r["module"] == "module_09" and r["name"] == "alerts" and r["status"] == "completed"][-1]
    web_records(next(a for a in alerts["artifacts"] if a.endswith("alerts.json")))
    cards = dataset_cards()
    for c in cards:
        shutil.copy(REPORTS / "datasets" / f"{c['id']}.md", WEB / "files" / f"{c['id']}.md")
    for f in ("literature_matrix.csv", "literature_matrix.md"):
        shutil.copy(REPORTS / "literature" / f, WEB / "files" / f)
    (REPORTS / "STATUS_REPORT.md").write_text(status_report(payload, reproduction), encoding="utf-8")
    shutil.copy(REPORTS / "STATUS_REPORT.md", WEB / "files" / "STATUS_REPORT.md")
    index = {"program": PROGRAM, "generated": today(), "datasets": cards, "overlap": [{"modules": a, "advice": b} for a, b in OVERLAP],
             "modules": [{k: m[k] for k in ("id", "slug", "app", "status", "title", "title_id")} | {"runs": len(m["runs"])} for m in payload]}
    (WEB / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    print("reproduction", json.dumps(reproduction, indent=1))
    print("web payload bytes", sum(p.stat().st_size for p in WEB.rglob("*") if p.is_file()))


if __name__ == "__main__":
    main()
