"""Tests of Part A on the hand-made files in tests/fixtures/. Run: .venv/bin/python -m pytest"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "part_a_metadata")]
import a1_extract as a1  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "datasets" / "pub"


def links() -> pd.DataFrame:
    rows = a1.parse_file(FIX / "pub-activities.xml")[0] + a1.parse_file(FIX / "pub-org.xml")[0]
    return a1.add_checks(pd.DataFrame(rows), "2026-10-30")


def test_reads_every_link_with_position_and_parent():
    d = links()
    assert len(d) == 5
    act = d[d["kind"] == "activity"]
    assert act["position_in_file"].tolist() == [0, 0, 0, 2]  # activity 2 has no link
    assert act["parent"].tolist() == ["iati-activity", "iati-activity", "result", "iati-activity"]
    assert d.loc[d["kind"] == "organisation", "identifier"].item() == "XM-TEST"


def test_fields_v1_and_v2():
    d = links()
    assert d["url"].iloc[0] == "https://example.org/a.pdf"  # spaces trimmed
    assert d["title"].iloc[0] == "Appraisal"
    assert pd.isna(d["title"].iloc[1])  # empty narrative = no title
    assert d["title"].iloc[3] == "Version 1 title"  # v1 title as plain text
    assert d["categories"].iloc[1] == "B01;Z99"


def test_metadata_checks():
    d = links()
    assert d["has_all_four"].tolist() == [True, False, False, True, False]
    assert d["category_valid"].tolist() == [True, False, False, True, True]
    assert d["category_wrong_level"].tolist() == [False, True, False, False, True]  # B on activity, A on org
    assert d["format_valid"].tolist() == [True, False, True, True, True]
    assert d["date_plausible"].tolist() == [True, False, False, True, False]  # 2099 is in the future
    assert d["date_recent"].tolist() == [True, False, False, True, False]  # 2024-11-15 is within 24 months
    assert d["is_web_url"].tolist() == [True, True, True, False, True]


def test_url_table_counts_activities_and_reuse():
    d = links()
    act = d[d["kind"] == "activity"].assign(copy_id=lambda x: x["position_in_file"], publisher_group="Government")
    act = pd.concat([act, act.iloc[[0]].assign(copy_id=99, publisher_folder="other")])
    u = a1.url_table(act).set_index("url")
    assert u.loc["https://example.org/a.pdf", ["n_links", "n_activities", "n_publishers"]].tolist() == [2, 2, 2]
    assert u.loc["https://example.org/a.pdf", "main_publisher"] == "other"  # tie: first by name
    assert not u["widely_reused"].any()


def test_indicator_shares_and_weights():
    a = pd.DataFrame({"publisher_group": ["G", "G", "H"], "has_link": [True, False, True],
                      "has_spending": [True, True, False], "usd_2025": [30.0, 70.0, None]})
    ind = a1.indicator_rows(a, "activity links", "activity", a1.ACTIVITY_MEASURES[:2]).set_index(["indicator", "publisher_group"])
    assert ind.loc[("A0.1", "All"), ["numerator", "denominator"]].tolist() == [2, 3]
    assert ind.loc[("A0.2", "All"), "share"] == 0.3
