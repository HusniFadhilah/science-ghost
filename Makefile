PY ?= python3

.PHONY: setup data build models site all test serve api notebook research research-report

setup:
	$(PY) -m pip install -r requirements.txt
	cd web && npm ci && npx playwright install chromium

# Sources -> corpus. Uses data/raw/cache when present; otherwise calls the public APIs (slow).
data:
	cd pipeline && $(PY) -m sg.rw && $(PY) -m sg.sample && $(PY) -m sg.collect && $(PY) -m sg.contexts && $(PY) -m sg.controls

# Database, research exports, web data. This empties web/public/data, so run "models" afterwards.
build:
	cd pipeline && $(PY) -m sg.rw && $(PY) -m sg.build && $(PY) -m sg.compare
	@echo "Now run: make models site"

models:
	cd pipeline && $(PY) -m sg.train && $(PY) -m sg.gnn

site:
	cd web && npm run build

all: data build models site

test:
	$(PY) -m pytest -q
	cd web && npx vitest run && npx tsc --noEmit && npm run build && npx playwright test

research:
	$(PY) -m research.shared.acquire
	$(PY) -m research.shared.datasets
	$(PY) -m research.module_02.annotation sample
	for m in 01 02 03 04 05 06 07 08 09 10; do $(PY) -m research.module_$$m.run || exit 1; done
	$(PY) -m research.module_10.link
	$(PY) -m research.module_09.alerts
	$(PY) -m research.literature.fetch
	$(PY) -m research.literature.matrix
	$(MAKE) research-report

research-report:
	$(PY) -m research.publish
	$(PY) -m research.make_notebooks

serve:
	$(PY) scripts/serve.py

api:
	$(PY) -m uvicorn backend.app.main:app --port 8000

notebook:
	$(PY) -m nbclient.cli --inplace notebooks/reproduce_forecast.ipynb
