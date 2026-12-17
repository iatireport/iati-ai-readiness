"""Tests of b3_ai_review.py on made-up data. No AI model is called. Run: .venv/bin/python -m pytest"""

import json
import sys
from pathlib import Path

import pandas as pd
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "part_b_document_review")]
import b3_ai_review as b3  # noqa: E402


def test_cut():
    assert b3.cut("short  text", 100, "Text") == "[Text: complete]\n\nshort text\n"
    y = b3.cut("word " * 10_000, 30_000, "Text")
    assert y.startswith("[Text: cut. These are the first 30,000 of 49,999 characters]")
    assert max(map(len, y.splitlines())) < 600
    assert "\n  indented" in b3.cut("a\n  indented", 100, "Text")


def test_record_text():
    y = b3.record_text(etree.parse(str(b3.MADE_UP / "04_record.xml")).getroot())
    assert "title: Santé maternelle à Boulona" in y and "actual (value=95)" in y and "type 3, 2023: 600,000 EUR" in y
    assert "@" not in y and "contact-info" not in y and "document-link" not in y


def test_draw(monkeypatch):
    monkeypatch.setattr(b3.config, "REVIEW_PER_STRATUM", 15)
    d = pd.DataFrame({"url": [f"u{i}" for i in range(60)], "stratum": ["A"] * 40 + ["B"] * 20, "type": "pdf",
                      "level1": True, "level2": True, "n_emails": 0.0, "n_phones": 0.0})
    d.loc[0, "type"], d.loc[1, "n_emails"], d.loc[2, "n_phones"], d.loc[3, "level2"] = "html", 1, None, False
    y = b3.draw(d)
    assert len(y) == 30 and not y["url"].isin(["u0", "u1", "u2", "u3"]).any()
    assert y.equals(b3.draw(d.sample(frac=1, random_state=1)))  # does not depend on the order of the rows
    assert y["reviewed_twice"].sum() == 10 and y["checked_by_person"].sum() == 10
    assert not (y["reviewed_twice"] & y["checked_by_person"]).any()
    monkeypatch.setattr(b3.config, "REVIEW_PER_STRATUM", 18)
    larger = b3.draw(d)
    assert len(larger) == 36 and larger[: len(y)].equals(y)  # a larger sample keeps the numbers already given


def test_was_cut(tmp_path):
    (tmp_path / "a.txt").write_text(b3.cut("word " * 100, 100, "Text of the document"))
    assert b3.was_cut(str(tmp_path / "a.txt"), "Text of the document")
    assert not b3.was_cut(str(tmp_path / "a.txt"), "IATI record of one activity")
    assert b3.was_cut(str(tmp_path / "gone.txt"), "Text of the document") is None


def helper_record(path: Path, files: list[str]) -> Path:
    """A made-up session record in which the helper opens the files given."""
    say = lambda kind, content: {"type": kind, "version": "1", "timestamp": "t", "message": {"model": "m", "content": content}}  # noqa: E731
    read = lambda f: say("assistant", [{"type": "tool_use", "name": "Read", "input": {"file_path": f}}])  # noqa: E731
    hand_in = lambda t: say("assistant", [{"type": "tool_use", "name": "SubagentHandback", "input": {"message": t}}])  # noqa: E731
    two = {"stage": 2, "same_activity": "yes", "comparison": {"budget": {"result": "conflict"}}, "problems": []}
    entries = [say("user", "Review 01, stage 1. The document is in this file: /d.txt"), *map(read, files),
               hand_in('```json\n{"stage": 1, "problems": [{"type": "other"}]}\n```'),
               say("user", [{"type": "text", "text": "Review 01, stage 2. The IATI record is in this file: /r.txt"}]), read("/r.txt"),
               hand_in(json.dumps(two))]
    path.write_text("\n".join(map(json.dumps, entries)))
    return path


def test_collect(tmp_path):
    y = b3.as_row(b3.read_helper(helper_record(tmp_path / "agent-1.jsonl", ["/d.txt"])))
    assert y["one_answer_per_stage"] and y["answers_valid"] and y["only_told_files"] and y["read_both_files"]
    assert y["compare_budget"] == "conflict" and y["problems"] == "other"
    assert "document-reviewer" in b3.INSTRUCTIONS.read_text() and "tools: Read\n" in b3.INSTRUCTIONS.read_text()
    early = b3.as_row(b3.read_helper(helper_record(tmp_path / "agent-2.jsonl", ["/d.txt", "/r.txt"])))
    assert not early["only_told_files"]  # the record was opened before stage 2
    assert b3.parse_answer("APPROVED. All fine.") is None
