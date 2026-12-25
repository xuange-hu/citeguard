"""citeguard tests: grounding score, numeric mismatch, dual-format consistency."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from citeguard import audit, passes, render_json, render_text, split_sentences, support_score  # noqa: E402


def setup(tmp_path: Path, answer: str, sources: dict) -> tuple[str, str]:
    a = tmp_path / "answer.txt"
    s = tmp_path / "sources.json"
    a.write_text(answer, encoding="utf-8")
    s.write_text(json.dumps(sources), encoding="utf-8")
    return str(a), str(s)


SOURCES = {"S1": "AES-128-GCM uses a 96-bit nonce and a 16-byte authentication tag."}


def test_supported_claim_clean(tmp_path):
    a, s = setup(tmp_path, "AES-128-GCM uses a 96-bit nonce [S1].", SOURCES)
    report = audit(a, s)
    assert "CG001" not in {f.rule for f in report.findings}
    assert report.citations == 1


def test_unsupported_claim(tmp_path):
    a, s = setup(tmp_path, "The protocol uses watermelon encryption [S1].", SOURCES)
    report = audit(a, s)
    assert "CG001" in {f.rule for f in report.findings}


def test_missing_citation_target(tmp_path):
    a, s = setup(tmp_path, "Encryption is strong [S9].", SOURCES)
    report = audit(a, s)
    assert "CG002" in {f.rule for f in report.findings}


def test_uncited_numeric_claim(tmp_path):
    a, s = setup(tmp_path, "The nonce is 96 bits long.", SOURCES)
    report = audit(a, s)
    assert "CG003" in {f.rule for f in report.findings}


def test_numeric_mismatch(tmp_path):
    a, s = setup(tmp_path, "AES-128-GCM uses a 64-bit nonce [S1].", SOURCES)
    report = audit(a, s)
    assert "CG004" in {f.rule for f in report.findings}


def test_unused_source(tmp_path):
    a, s = setup(tmp_path, "Something happened.", {**SOURCES, "S2": "Extra evidence."})
    report = audit(a, s)
    assert "CG005" in {f.rule for f in report.findings}


def test_support_score_bounds():
    assert support_score("", "anything") == 1.0
    assert 0.0 <= support_score("alpha beta", "alpha beta gamma") <= 1.0
    assert support_score("alpha beta", "alpha beta") == 1.0


def test_split_sentences():
    assert len(split_sentences("One. Two! Three?")) == 3


def test_text_and_json_same_finding_ids(tmp_path):
    a, s = setup(tmp_path, "Watermelon cipher [S1]. Missing [S9].", SOURCES)
    report = audit(a, s)
    payload = json.loads(render_json(report))
    assert [f["rule"] for f in payload["findings"]] == [f.rule for f in report.sorted()]
    assert all(f.rule in render_text(report) for f in report.findings)
    assert not passes(report, "high")

def test_missing_input_exits_two(tmp_path):
    import importlib
    cli = importlib.import_module("citeguard.__main__")
    assert cli.main(['--answer', str(tmp_path / "missing-input"), '--sources', str(tmp_path / "missing-input")]) == 2
