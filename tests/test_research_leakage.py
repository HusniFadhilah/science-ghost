"""Temporal leakage, censoring and split audits for the research laboratory."""
import pytest

from research.shared import common, datasets, features, splits

PAPER = {"doi": "10.1/x", "published": "2010-03-01", "retraction": "2013-05-10", "domain": "HSC", "field": "Medicine",
         "oa": True, "citers": [
             {"id": "A", "date": "2011-01-01", "field": "Medicine", "venue": "J1", "type": "article"},
             {"id": "B", "date": "2014-02-01", "field": "Medicine", "venue": "J2", "type": "review"},
             {"id": "C", "date": "2015-12-31", "field": "Biology", "venue": "J1", "type": "article"}],
         "intra": [("B", "A"), ("C", "B")]}


def test_month_arithmetic():
    assert common.add_months("2015-12-31", 6) == "2016-06-30"
    assert common.add_months("2016-06-30", -6) == "2015-12-31"
    assert common.add_months("2023-06-30", 24) == "2025-06-30"
    assert common.add_months("2016-02-29", 12) == "2017-02-28"


@pytest.mark.parametrize("cutoff", ["2012-12-31", "2014-06-30", "2015-12-31"])
def test_features_ignore_everything_after_the_cutoff(cutoff):
    future = {"id": "F", "date": "2024-04-04", "field": "Physics", "venue": "J9", "type": "review"}
    later = {**PAPER, "citers": PAPER["citers"] + [future], "intra": PAPER["intra"] + [("F", "A"), ("F", "C")]}
    assert features.features(PAPER, cutoff) == features.features(later, cutoff)


def test_features_before_retraction_do_not_use_the_retraction_date_as_history():
    f = features.features(PAPER, "2012-12-31")
    assert f["post_total"] == 0 and f["pre_total"] == 1 and f["n_total"] == 1


def test_outcome_window_excludes_the_cutoff_day():
    assert datasets.outcome(PAPER, "2015-12-31", 6) == 0
    assert datasets.outcome(PAPER, "2015-06-30", 6) == 1


def test_no_snapshot_window_runs_past_the_censoring_date():
    for h in common.HORIZONS:
        cuts = datasets.cutoffs("2015-03-01", h)
        assert cuts and cuts[0] == "2015-06-30"
        assert all(common.add_months(c, h) <= common.CENSOR for c in cuts)


@pytest.mark.parametrize("horizon", common.HORIZONS)
def test_purged_splits_never_overlap(horizon):
    starts = {"train": common.START_VAL, "val": common.START_CAL, "cal": common.START_TEST}
    cuts = datasets.cutoffs("2008-01-01", horizon)
    by = {}
    for c in cuts:
        by.setdefault(splits.assign(c, horizon), []).append(c)
    assert all(by.get(n) for n in splits.NAMES), f"empty split at horizon {horizon}: {list(by)}"
    for name, next_start in starts.items():
        assert max(common.add_months(c, horizon) for c in by[name]) <= next_start


@pytest.mark.skipif(not (common.DATASETS / "E_snapshots.parquet").exists(), reason="datasets not built")
def test_built_snapshots():
    import pandas as pd
    frame = pd.read_parquet(common.DATASETS / "E_snapshots.parquet")
    assert not frame.duplicated(["doi", "cutoff", "horizon"]).any()
    assert all(common.add_months(c, h) <= common.CENSOR for c, h in zip(frame.cutoff, frame.horizon))
    assert set(frame.doi) <= set(datasets.study_papers())
    sample = frame.sample(200, random_state=1)
    papers = datasets.papers()
    for r in sample.itertuples():
        assert r.y == datasets.outcome(papers[r.doi], r.cutoff, r.horizon)
        assert r.n_total == sum(c["date"] <= r.cutoff for c in papers[r.doi]["citers"])


def test_passages_come_only_from_dated_research_citers_of_study_papers():
    from research.shared.datasets import passage_table, study_papers

    papers = study_papers()
    citers = {d: {c["id"]: c["date"] for c in p["citers"]} for d, p in papers.items()}
    table = passage_table()
    assert len(table) > 1000
    for row in table.itertuples():
        assert row.citing_id in citers[row.cited_doi]          # no notices, no showcase papers
        assert row.citing_date == citers[row.cited_doi][row.citing_id] and row.citing_date
