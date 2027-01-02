"""Identity, status, chronology, counting, statistics and leakage."""
import json
from pathlib import Path

import numpy as np
import pytest

from sg import analytics as an
from sg import features as ft
from sg import intent
from sg.common import normalize_doi, normalize_title, parse_rw_date
from sg.rw import status_from_events

SHARED = Path(__file__).resolve().parents[1] / "shared"
FIX = json.loads((SHARED / "normalization_fixtures.json").read_text())


@pytest.mark.parametrize("raw,expected", FIX["doi"])
def test_doi(raw, expected):
    assert normalize_doi(raw) == expected


@pytest.mark.parametrize("raw,expected", FIX["title"])
def test_title(raw, expected):
    assert normalize_title(raw) == expected


@pytest.mark.parametrize("sentence,label", json.loads((SHARED / "intent_fixtures.json").read_text()))
def test_intent_rules(sentence, label):
    assert label in intent.classify(sentence)["labels"]


def test_intent_abstains():
    assert intent.classify("")["labels"] == ["unclear"]


def ev(type_, date, reasons=()):
    return {"type": type_, "date": date, "reasons": list(reasons)}


def test_status_chronology():
    assert status_from_events([ev("correction", "2004-03-06")]) == "corrected"
    assert status_from_events([ev("expression_of_concern", "2019-01-01")]) == "expression_of_concern"
    assert status_from_events([ev("retraction", "2010-02-06"), ev("correction", "2004-03-06")]) == "retracted"
    assert status_from_events([ev("retraction", "2010-01-01"), ev("reinstatement", "2011-01-01")]) == "reinstated"
    assert status_from_events([ev("retraction", "2012-01-01"), ev("reinstatement", "2011-01-01")]) == "retracted"
    assert status_from_events([ev("retraction", "2018-06-13", ["Retract and Replace"])]) == "retracted_republished"


def test_date_parsing():
    assert parse_rw_date("2/6/2010 0:00") == "2010-02-06"
    assert parse_rw_date("") is None and parse_rw_date("soon") is None


@pytest.mark.parametrize("citing,event,expected", [
    ("2011-05-01", "2010-02-06", "post"), ("2009-05-01", "2010-02-06", "pre"),
    ("2010-02-06", "2010-02-06", "ambiguous"), ("2010-01-01", "2010-02-06", "ambiguous"),
    ("2011-01-01", "2010-02-06", "post"), (None, "2010-02-06", "undated"), ("2010-02", "2010-02-06", "undated"),
])
def test_temporal_cutoff_and_precision(citing, event, expected):
    assert an.relation(citing, event) == expected


def work(i, date, title=None, doi=None, type_="article"):
    return {"id": i, "date": date, "title": title or f"A sufficiently long and distinct title number {i}", "doi": doi, "type": type_}


def test_notices_self_duplicates_and_future_records_are_flagged_not_dropped():
    citers = [work("S", "2011-01-02"), work("N", "2011-02-02", doi="10.1/notice"), work("R", "2011-03-02", "Retraction: earlier work"),
              work("A", "2011-04-02", "The same long title published twice in two places"),
              work("B", "2011-05-02", "The same long title published twice in two places"), work("F", "2099-01-02")]
    out = {c["id"]: c["flag"] for c in an.flag_citers("S", {"10.1/notice"}, citers, "2026-12-31")}
    assert out == {"S": "self", "N": "notice", "R": "notice", "A": None, "B": "duplicate_version", "F": "future_dated"}


def test_metrics_counts_zero_denominators_and_censoring():
    m = an.metrics("2009-01-01", "2024-01-15", [work("a", "2023-01-01"), work("b", "2024-03-01"), work("c", None)], "2026-12-31")
    assert (m["counted"], m["pre"], m["post"], m["undated"]) == (3, 1, 1, 1)
    assert m["post_share"] == 0.5
    assert m["windows"]["1y"] == 1 and m["windows"]["5y"] is None and m["windows"]["10y"] is None
    assert m["days_to_first_post"] == 46
    empty = an.metrics(None, "2020-01-01", [], "2026-12-31")
    assert empty["post_share"] is None and empty["pre_rate"] is None and empty["days_to_first_post"] is None
    none = an.metrics("2009-01-01", None, [work("a", "2023-01-01")], "2026-12-31")
    assert none["post_rate"] is None and none["post"] == 0 and none["undated"] == 1


def test_edge_direction_and_unique_downstream_counting():
    # a and b cite the seed s; c cites both; d cites c; s cites x (upstream, never downstream)
    edges = [["a", "s"], ["b", "s"], ["c", "a"], ["c", "b"], ["d", "c"], ["s", "x"], ["a", "d"]]
    assert an.reachable("s", edges, 1) == {"a": 1, "b": 1}
    assert an.reachable("s", edges, 3) == {"a": 1, "b": 1, "c": 2, "d": 3}


def test_kaplan_meier_respects_censoring():
    km = an.kaplan_meier([1, 2, 3, 4], [True, False, True, False])
    assert [round(x["survival"], 3) for x in km] == [0.75, 0.375]


def test_bootstrap_is_deterministic_and_abstains_when_tiny():
    v = list(range(30))
    assert an.bootstrap_ci(v) == an.bootstrap_ci(v)
    assert an.bootstrap_ci([1, 2]) is None


def view(extra=()):
    citers = [{"id": i, "date": d, "field": "Medicine", "venue": "J"} for i, d in
              [("a", "2012-03-01"), ("b", "2013-05-01"), ("c", "2014-07-01"), *extra]]
    return {"published": "2008-01-10", "retraction": "2011-01-10", "domain": "HSC", "field": "Medicine", "citers": citers, "intra": [["b", "a"]]}


def test_features_never_read_after_the_cutoff():
    later = view([("z", "2015-02-01"), ("y", "2016-02-01")])
    later["intra"] = [["b", "a"], ["z", "a"], ["y", "b"]]
    assert ft.features(view(), 2014) == ft.features(later, 2014)
    assert ft.target(later, 2014) == 1
    assert ft.next_citation(later, 2014, "2025-12-31") == (32, True)
    assert ft.next_citation(view(), 2014, "2025-12-31")[1] is False


def test_model_split_is_chronological():
    cfg = json.loads((SHARED.parent / "configs" / "forecast_v1.json").read_text())
    assert cfg["train_cutoffs"][1] < cfg["validation_cutoffs"][0]
    assert cfg["validation_cutoffs"][1] < cfg["test_cutoffs"][0]
    assert cfg["test_cutoffs"][1] < cfg["apply_cutoff"]


def test_prediction_intervals_are_ordered_and_non_negative():
    from sg.train import conformal_q, interval
    pred = np.array([0.1, 1.0, 9.0])
    lo, hi = interval(pred, conformal_q(np.array([0, 2, 7]), pred, 0.9))
    assert (lo >= 0).all() and (lo <= pred).all() and (hi >= pred).all()


def test_conflicting_retraction_dates_are_disclosed():
    from sg.build import merge_events

    def record(publisher_date):
        rw_event = {"type": "retraction", "date": "2015-08-01", "source": "retraction-watch", "reasons": [], "notice_doi": None}
        return {"rw": {"events": [rw_event], "status": "retracted"}, "seed": {"retracted": True},
                "crossref": {"found": True, "updates": [{"type": "retraction", "date": publisher_date, "notice_doi": None, "source": "crossref:publisher"}]}}

    assert any("Retraction Watch date" in n for n in merge_events(record("2007-02-15"))[2])
    assert not any("Retraction Watch date" in n for n in merge_events(record("2015-07-20"))[2])
