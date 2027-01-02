import numpy as np
import pytest
import numpy as np

from research.module_06.graph import measures, time_respecting

LEVELS = {"1": [["a", "2010-01-01", "X", "article"], ["b", "2012-01-01", "Y", "article"], ["old", "1999-01-01", "X", "article"]],
          "2": [["c", "2011-01-01", "X", "article"], ["d", "2011-06-01", "Y", "article"], ["e", "2013-01-01", "X", "article"]],
          "3": [["f", "2014-01-01", "Z", "article"]]}
EDGES = [["a", "root"], ["b", "root"], ["old", "root"], ["c", "a"], ["d", "b"], ["e", "a"], ["e", "b"], ["e", "a"], ["f", "e"]]


def test_backward_in_time_steps_are_dropped():
    nodes = time_respecting(LEVELS, EDGES, "2009-01-01")
    assert "old" not in nodes          # dated before the root
    assert "d" not in nodes            # dated before the only record it cites
    assert nodes["e"]["parents"] == ["a", "b"] and nodes["e"]["paths"] == 2
    assert nodes["f"]["paths"] == 2    # both routes into e carry on to f


def test_measures_count_unique_records():
    m = measures(LEVELS, EDGES, "2009-01-01", "2011-06-30", "X", 3)
    assert (m["n1"], m["n2"], m["n3"]) == (2, 2, 1)
    assert m["path_multiplicity_2"] == 1.5
    assert m["cross_field_share_1"] == 0.5 and m["cross_field_share_3"] == 1.0
    assert m["n2_post_event"] == 1 and m["share_post2_via_post_citer"] == 1.0


def test_third_hop_is_missing_not_zero_when_not_collected():
    m = measures({k: v for k, v in LEVELS.items() if k != "3"}, EDGES, "2009-01-01", "2011-06-30", "X", 2)
    assert m["n3"] is None and m["expansion_3_over_2"] is None and m["cross_field_share_3"] is None


def test_link_features_use_only_strictly_earlier_citations():
    from research.module_10.link import History
    from research.module_10.data import day

    citer = lambda i, date: {"id": i, "date": date, "field": "F", "venue": "V"}
    paper = {"citers": [citer("a", "2015-01-01"), citer("b", "2016-01-01"), citer("c", "2016-01-02")],
             "published": "2014-01-01", "retraction": "2017-01-01", "field": "F", "venue": "V"}
    at = History(paper).features(day("2016-01-01"), "F", "V")
    assert at[0] == pytest.approx(np.log1p(1))          # the same-day and later citations are invisible
    assert at[5] == 0 and at[6] == 0                    # the future retraction is not revealed
    changed = paper | {"citers": paper["citers"][:1]}
    assert History(changed).features(day("2016-01-01"), "F", "V") == at


def test_temporal_snapshots_contain_nothing_after_the_cutoff():
    from research.module_10.data import Data

    d = Data()
    for i in range(0, len(d.rows), 97):
        row = d.rows.iloc[i]
        paper = d.papers[row.doi]
        x, src, dst, when = d.snapshot(i)
        visible = sum(c["date"] <= row.cutoff for c in paper["citers"])
        assert len(x) == 1 + min(visible, 150)
        assert (when >= 0).all()                        # edge ages are never negative, i.e. never from the future
        assert x[0, 2] == float(paper["retraction"] <= row.cutoff)
