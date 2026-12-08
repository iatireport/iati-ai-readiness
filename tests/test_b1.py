"""Test of the Part B sampling rules on made-up URLs. Run: .venv/bin/python -m pytest"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "part_b_document_review")]
import b1_sample_retrieve as b1  # noqa: E402
import config  # noqa: E402


def made_up_urls() -> pd.DataFrame:
    """One big publisher (1,000 URLs) and 30 small ones (20 URLs each) in Government; 5 URLs in Other;
    and one URL that is not a web address."""
    rows = [("big", "Government", f"https://big.example/{i}") for i in range(1000)]
    rows += [(f"p{j}", "Government", f"https://p{j}.example/{i}") for j in range(30) for i in range(20)]
    rows += [("o", "Other", f"https://o.example/{i}") for i in range(5)]
    d = pd.DataFrame(rows, columns=["main_publisher", "publisher_group", "url"])
    d.loc[len(d)] = ["o", "Other", "ftp://o.example/file"]
    return d.assign(is_web_url=d["url"].str.startswith("https"), n_activities=1, n_publishers=1,
                    declared_format=None, widely_reused=False)


def test_sample_rules():
    s = b1.draw_sample(made_up_urls())
    assert s["main_publisher"].value_counts().max() <= config.MAX_PER_PUBLISHER  # the cap
    assert s["stratum"].value_counts().to_dict() == {"Government": config.SAMPLE_PER_STRATUM, "Other": 5}
    assert s["url"].str.startswith("https").all()  # only web addresses
    assert s["pilot"].sum() == min(config.PILOT_SIZE, len(s))
    assert s.equals(b1.draw_sample(made_up_urls().sample(frac=1, random_state=1)))  # same draw in any order
