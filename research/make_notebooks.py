"""Write and execute the research notebooks. They read the logged results; set RERUN = True to recompute.

  python3 -m research.make_notebooks
"""
from __future__ import annotations

import nbformat as nbf
from nbclient import NotebookClient

from research.modules import MODULES
from research.shared.common import ROOT

OUT = ROOT / "notebooks"
HEAD = """import json, subprocess, sys
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
import pandas as pd
from pipeline.sg.common import PROCESSED, read_json
from research.shared.common import DATASETS, TABLES, FIGURES, registry

RERUN = False
def run(module):
    "Recompute with the same command line a terminal would use; does nothing unless RERUN is True."
    if RERUN:
        subprocess.run([sys.executable, "-m", *module.split()], cwd=ROOT, check=True)"""


def parquet(name):
    return f"frame = pd.read_parquet(DATASETS / '{name}.parquet')\nprint(frame.shape)\nframe.head()"


STAGES = [
    ("00_environment_setup", "Software and hardware used. CPU is enough for every baseline; no paid service is needed.",
     ["from research.shared.common import software, hardware\nprint(json.dumps(software(), indent=1)); print(hardware())"]),
    ("01_data_collection", "Collection calls public APIs and caches responses (`make data`; slow). This notebook only reports what was collected.",
     ["for name in ('collected', 'controls', 'contexts'):\n    d = read_json(PROCESSED / f'{name}.json')\n    print(name, type(d).__name__, len(d))",
      "run('research.shared.acquire')"]),
    ("02_data_cleaning", "Normalised identifiers and the versioned source manifest.",
     ["run('research.shared.datasets')\nprint(json.dumps(read_json(DATASETS / 'manifest.json'), indent=1)[:3000])"]),
    ("03_retraction_registry", "Dataset A keeps retraction, correction, expression of concern and reinstatement apart.", [parquet("A_registry")]),
    ("04_temporal_graph_construction", "Dataset B: dated nodes and edges.", [parquet("B_nodes"), parquet("B_edges")]),
    ("05_citation_context_processing", "Dataset C: passages from CC BY / CC0 articles. Labels are rules, not human review.",
     [parquet("C_passages"), "frame.human_reviewed.value_counts()"]),
    ("06_exploratory_analysis", "Counts by domain in the study sample.",
     ["from research.shared.datasets import study_papers\np = pd.DataFrame(study_papers().values())\np.assign(citers=p.citers.str.len()).groupby('domain').citers.describe()"]),
    ("07_prediction_dataset_generation", "Dataset E: features at a cutoff, outcome afterwards.",
     [parquet("E_snapshots"), "frame.groupby(['horizon']).y.agg(['size', 'mean'])"]),
]
NAMES = ["temporal_prediction", "citation_intent", "survival_analysis", "disciplinary_bibliometrics", "conformal_prediction", "indirect_networks",
         "reference_detection", "semantic_claim_graph", "early_warning", "temporal_graph_benchmark"]


def module_cells(m):
    runs = "\n".join(f"run('{c.replace('python3 -m ', '')}')" for c in m["command"].split(" && "))
    cells = [runs, f"from research.modules import MODULES\nfor line in MODULES[{int(m['id']) - 1}]['findings']():\n    print('-', line)"]
    cells += [f"pd.read_csv(TABLES / '{t}.csv')" for t in m["tables"]]
    cells += [f"from IPython.display import Image\nImage(filename=str(FIGURES / '{f}.png'), width=700)" for f in m["figures"]]
    cells += [f"[(r['id'], r['status']) for r in registry() if r['module'] == 'module_{m['id']}']"]
    return cells


def main() -> None:
    specs = [(name, name.split("_", 1)[1].replace("_", " "), text, cells) for name, text, cells in STAGES]
    specs += [(f"research_{m['id']}_{n}", m["title"], f"{m['motivation']} Status: **{m['status']}**.", module_cells(m)) for m, n in zip(MODULES, NAMES)]
    OUT.mkdir(exist_ok=True)
    for name, title, text, cells in specs:
        nb = nbf.v4.new_notebook()
        nb.cells = [nbf.v4.new_markdown_cell(f"# {title[0].upper() + title[1:]}\n\n{text}"), nbf.v4.new_code_cell(HEAD)] + [nbf.v4.new_code_cell(c) for c in cells]
        NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(OUT)}}).execute()
        nbf.write(nb, OUT / f"{name}.ipynb")
        print("executed", name, flush=True)


if __name__ == "__main__":
    main()
