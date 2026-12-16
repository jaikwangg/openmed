"""Offline checks for the wearable data sources page.

The page has one table per platform. Every row must cite the platform's
developer documentation, each platform must say which raw signals it does not
offer, and the timing claims about OpenMed's waveform contracts must hold.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from openmed.multimodal.ecg import waveform as ecg_waveform
from openmed.multimodal.ecg.waveform import EcgLead, EcgProvenance, EcgWaveform
from openmed.multimodal.physiological_waveforms import WaveformChannel

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"
PAGE = DOCS / "multimodal" / "wearable-data-sources.md"
ROUTE = "multimodal/wearable-data-sources.md"
PLATFORMS = {
    "## Android: Health Connect and SensorManager": "https://developer.android.com/",
    "## Apple platforms: HealthKit and Core Motion": "https://developer.apple.com/",
}
_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


def _text() -> str:
    return PAGE.read_text(encoding="utf-8")


def _section(heading: str) -> str:
    text = _text()
    assert heading in text, heading
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def _rows(section: str) -> list[str]:
    return [
        line
        for line in section.splitlines()
        if line.startswith("| ") and not line.startswith(("| Data ", "| ---"))
    ]


def _ecg(start_offset_seconds: float) -> EcgWaveform:
    return EcgWaveform(
        leads=(EcgLead.from_samples("II", (0, 1000, 0), unit="uV"),),
        sample_rate_hz=250,
        start_offset_seconds=start_offset_seconds,
        provenance=EcgProvenance("array", "a" * 64),
    )


@pytest.mark.parametrize("heading", PLATFORMS)
def test_every_row_cites_the_platform_developer_documentation(heading: str) -> None:
    rows = _rows(_section(heading))

    assert len(rows) >= 6
    for row in rows:
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        assert len(cells) == 4, row
        assert cells[3].split(" ", 1)[0] in {"Raw", "Derived"}, row
        links = _LINK_RE.findall(cells[1])
        assert links and all(link.startswith(PLATFORMS[heading]) for link in links), row


@pytest.mark.parametrize("heading", PLATFORMS)
def test_each_platform_states_the_raw_signals_it_does_not_offer(heading: str) -> None:
    section = " ".join(_section(heading).split())
    statement = section.split("**Not available on ", 1)[1]

    for signal in ("PPG", "accelerometer"):
        assert signal in statement, (heading, signal)
    if heading.startswith("## Android"):
        assert "no record type for ECG" in statement


def test_raw_rows_are_only_ecg_and_accelerometer() -> None:
    raw = [
        row.split("|")[1].strip()
        for heading in PLATFORMS
        for row in _rows(_section(heading))
        if row.rstrip("| ").split("|")[-1].strip().startswith("Raw")
    ]

    assert raw == [
        "Accelerometer",
        "ECG voltages recorded by Apple Watch",
        "Accelerometer",
    ]


def test_page_is_in_the_navigation_and_publication_order() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    publication = yaml.safe_load(
        (DOCS / "brand" / "system" / "publication.yml").read_text(encoding="utf-8")
    )
    navigated = publication["classification"]["navigated"]

    assert f": {ROUTE}\n" in nav
    assert ROUTE in navigated
    assert (
        navigated.index(ROUTE)
        == navigated.index("multimodal/physiological-waveforms.md") + 1
    )


def test_relative_links_resolve() -> None:
    relative = [
        link for link in _LINK_RE.findall(_text()) if not link.startswith("https://")
    ]

    assert relative
    for link in relative:
        assert (PAGE.parent / link.split("#", 1)[0]).resolve().is_file(), link


def test_waveform_contracts_take_relative_offsets_not_dates() -> None:
    text = " ".join(_text().split())

    assert "offsets_seconds" in WaveformChannel.__dataclass_fields__
    assert f"{ecg_waveform._MAX_DURATION_SECONDS:,} seconds" in text
    assert _ecg(0).sample_offsets_seconds == (0.0, 0.004, 0.008)
    # 2026-12-16T00:00:00Z as an epoch offset: a date must not pass as an offset.
    with pytest.raises(ecg_waveform.WaveformValidationError, match="timing_limit"):
        _ecg(1_797_379_200)
