"""Acceptance checks for the offline-evaluation site readiness checklist."""

from __future__ import annotations

import re
import shlex
import tomllib
from pathlib import Path

import pytest
import yaml

from openmed.cli.main import build_parser
from openmed.core.offline import HF_OFFLINE_ENV_VARS, OFFLINE_ENV_VAR

ROOT = Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs"
PAGE = DOCS / "training" / "site-readiness-checklist.md"
_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
_BASH_RE = re.compile(r"```bash\n(.*?)```", re.DOTALL)
_INLINE_COMMAND_RE = re.compile(r"`(openmed [^`]+)`")


def _text() -> str:
    return PAGE.read_text(encoding="utf-8")


def _openmed_commands() -> list[str]:
    text = _text()
    commands = [
        line.strip()
        for block in _BASH_RE.findall(text)
        for line in block.splitlines()
        if line.strip().startswith("openmed ")
    ]
    return commands + _INLINE_COMMAND_RE.findall(text)


def test_page_lists_every_offline_variable() -> None:
    text = _text()

    for name in (OFFLINE_ENV_VAR, *HF_OFFLINE_ENV_VARS):
        assert f"`{name}`" in text, name


def test_page_states_the_current_python_floor() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    floor = project["project"]["requires-python"].removeprefix(">=")

    assert f"CPython {floor} or newer" in _text()


def test_every_openmed_command_parses() -> None:
    commands = _openmed_commands()

    assert any(command.startswith("openmed doctor") for command in commands)
    for command in commands:
        argv = shlex.split(command)[1:]
        try:
            build_parser().parse_args(argv)
        except SystemExit as exc:  # pragma: no cover - failure path
            pytest.fail(f"{command!r} does not parse (exit {exc.code})")


def test_parser_rejects_an_unknown_flag() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["doctor", "--no-such-flag"])


def test_local_links_resolve_to_published_pages() -> None:
    publication = yaml.safe_load(
        (DOCS / "brand" / "system" / "publication.yml").read_text(encoding="utf-8")
    )
    published = set(publication["classification"]["navigated"]) | set(
        publication["classification"]["link_only"]
    )
    links = [
        link
        for link in _LINK_RE.findall(_text())
        if not link.startswith(("http://", "https://", "#"))
    ]

    assert "../evaluation/holdout-commitments.md" in links
    assert "federated-update-metadata.md" in links
    for link in links:
        target = (PAGE.parent / link.split("#", 1)[0]).resolve()
        relative = target.relative_to(DOCS.resolve()).as_posix()
        assert target.is_file(), link
        assert relative in published, link


def test_page_is_in_the_training_navigation() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    publication = yaml.safe_load(
        (DOCS / "brand" / "system" / "publication.yml").read_text(encoding="utf-8")
    )

    assert "Site Readiness Checklist: training/site-readiness-checklist.md" in nav
    assert (
        "training/site-readiness-checklist.md"
        in publication["classification"]["navigated"]
    )
