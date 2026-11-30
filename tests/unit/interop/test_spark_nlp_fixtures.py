"""Self-check for the synthetic Spark NLP annotation offset fixtures.

Spark NLP annotations carry a UTF-16 ``begin`` and an inclusive ``end``.
OpenMed spans are half-open code point ranges. These tests recompute the
Spark offsets of every fixture row from its text, without Spark.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from openmed.eval.annotation import (
    CoordinateConvention,
    convert_record_offsets,
    import_annotation_tsv,
)

FIXTURE_DIR = Path(__file__).parents[2] / "fixtures" / "spark_nlp"
FIXTURE_PATH = FIXTURE_DIR / "annotations.jsonl"
INTERCHANGE_TSV = (
    Path(__file__).parents[2] / "fixtures" / "annotation" / "interchange.tsv"
)

REQUIRED_CASES = {
    "ascii",
    "accented_latin",
    "cjk",
    "emoji_before",
    "emoji_after",
    "combining_mark",
}
ROW_KEYS = {
    "case_id",
    "case",
    "synthetic",
    "text",
    "entity",
    "label",
    "start",
    "end",
    "spark_begin",
    "spark_end",
}


def _rows() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in FIXTURE_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _utf16(text: str, index: int) -> int:
    return len(text[:index].encode("utf-16-le")) // 2


def _spark_mismatches(row: dict[str, Any]) -> list[str]:
    """Return the names of fields that disagree with offsets recomputed from text."""

    text, start, end = row["text"], row["start"], row["end"]
    mismatches = []
    if not 0 <= start < end <= len(text) or text[start:end] != row["entity"]:
        mismatches.append("span")
    if row["spark_begin"] != _utf16(text, start):
        mismatches.append("spark_begin")
    if row["spark_end"] != _utf16(text, end) - 1:
        mismatches.append("spark_end")
    return mismatches


ROWS = _rows()


def test_fixture_covers_required_cases() -> None:
    assert len(ROWS) >= 8
    assert REQUIRED_CASES <= {row["case"] for row in ROWS}
    case_ids = [row["case_id"] for row in ROWS]
    assert len(case_ids) == len(set(case_ids))
    for row in ROWS:
        assert set(row) == ROW_KEYS, row["case_id"]
        assert row["synthetic"] is True, row["case_id"]


def test_fixture_is_synthetic_and_identifier_free() -> None:
    for row in ROWS:
        # No years, record numbers, phone numbers or e-mail addresses.
        assert not re.search(r"\d{4,}|@", row["text"]), row["case_id"]


@pytest.mark.parametrize("row", ROWS, ids=[row["case_id"] for row in ROWS])
def test_spark_offsets_match_recomputed_utf16(row: dict[str, Any]) -> None:
    assert _spark_mismatches(row) == []

    utf16 = row["text"].encode("utf-16-le")
    spark_slice = utf16[2 * row["spark_begin"] : 2 * (row["spark_end"] + 1)]
    assert spark_slice.decode("utf-16-le") == row["entity"]


@pytest.mark.parametrize("row", ROWS, ids=[row["case_id"] for row in ROWS])
def test_spark_offsets_agree_with_interchange_conversion(
    row: dict[str, Any],
) -> None:
    template = import_annotation_tsv(INTERCHANGE_TSV.read_text(encoding="utf-8"))
    record = replace(template.records[0], start=row["start"], end=row["end"])

    converted, _ = convert_record_offsets(
        record,
        source_text=row["text"],
        target=CoordinateConvention.UTF16_CODE_UNIT,
    )

    assert (converted.start, converted.end - 1) == (
        row["spark_begin"],
        row["spark_end"],
    )


def test_fixture_exercises_surrogate_pairs_and_combining_marks() -> None:
    shifted = [row for row in ROWS if row["spark_begin"] != row["start"]]
    assert {row["case"] for row in shifted} >= {"cjk", "emoji_before"}
    assert any(
        unicodedata.combining(character)
        for row in ROWS
        if row["case"] == "combining_mark"
        for character in row["entity"]
    )
    assert any(
        unicodedata.combining(character)
        for row in ROWS
        if row["case"] == "combining_mark"
        for character in row["text"][: row["start"]]
    )


def test_negative_controls_are_reported() -> None:
    astral = next(row for row in ROWS if row["case_id"] == "emoji-before")

    code_point_begin = {**astral, "spark_begin": astral["start"]}
    exclusive_end = {**astral, "spark_end": astral["spark_end"] + 1}
    code_point_end = {**astral, "spark_end": astral["end"] - 1}
    shifted_span = {**astral, "start": astral["start"] + 1}

    assert _spark_mismatches(code_point_begin) == ["spark_begin"]
    assert _spark_mismatches(exclusive_end) == ["spark_end"]
    assert _spark_mismatches(code_point_end) == ["spark_end"]
    assert "span" in _spark_mismatches(shifted_span)


def test_readme_documents_every_field() -> None:
    readme = (FIXTURE_DIR / "README.md").read_text(encoding="utf-8")

    for key in sorted(ROW_KEYS):
        assert f"`{key}`" in readme, key
