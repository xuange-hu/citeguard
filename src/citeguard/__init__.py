"""citeguard - RAG citation grounding verifier.

Zero dependency. Given an answer with [S1]-style markers and a JSON map of
source snippets, checks whether each cited claim is actually supported by the
snippet it cites. Every finding carries the sentence index, source id and the
raw claim text as evidence.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

SEVERITIES = ("critical", "high", "medium", "low", "info")
SEV_ORDER = {s: i for i, s in enumerate(SEVERITIES)}
STOPWORDS = frozenset(
    "the a an and or of to in for on with is are was were be been it this that these those "
    "as by from at into their our your its can could should would may might will just not no "
    "than then also which who whom what when where why how all any some more most".split()
)
CITE_RE = re.compile(r"\[(S[0-9]+)\]", re.I)
WORD_RE = re.compile(r"[a-z0-9]+")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    why: str


RULES: tuple[Rule, ...] = (
    Rule("CG001", "unsupported claim", "high", "cited snippet does not lexically support the claim"),
    Rule("CG002", "missing citation target", "high", "answer cites a source id absent from the source map"),
    Rule("CG003", "uncited claim", "medium", "factual sentence carries no citation marker"),
    Rule("CG004", "numeric mismatch", "high", "number in claim does not appear in cited snippet"),
    Rule("CG005", "unused source", "info", "source snippet was provided but never cited"),
)
RULE_BY_ID = {r.id: r for r in RULES}


@dataclass(frozen=True)
class Finding:
    source: str
    line: int
    rule: str
    title: str
    severity: str
    why: str
    evidence: str

    def as_dict(self) -> dict:
        return {
            "source": self.source, "line": self.line, "rule": self.rule,
            "title": self.title, "severity": self.severity, "why": self.why,
            "evidence": self.evidence,
        }


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    sentences: int = 0
    citations: int = 0
    scores: dict[str, float] = field(default_factory=dict)

    def sorted(self) -> list[Finding]:
        return sorted(self.findings, key=lambda f: (SEV_ORDER[f.severity], f.source, f.line, f.rule))

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for f in self.findings:
            out[f.severity] = out.get(f.severity, 0) + 1
        return out

    def as_dict(self) -> dict:
        return {
            "findings": [f.as_dict() for f in self.sorted()],
            "finding_count": len(self.findings),
            "counts": self.counts(),
            "sentences": self.sentences,
            "citations": self.citations,
            "scores": self.scores,
            "notes": self.notes,
            "errors": self.errors,
        }


def split_sentences(text: str) -> list[str]:
    """Split answer into sentences while preserving [Sx] markers."""
    parts = re.split(r"(?<=[.!?。！？])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def tokens(text: str) -> set[str]:
    return {w for w in WORD_RE.findall(text.lower()) if w not in STOPWORDS and len(w) > 1}


def support_score(claim: str, snippet: str) -> float:
    """Lexical grounding score in [0,1]; 1.0 when there is nothing to compare."""
    ct = tokens(claim)
    if not ct:
        return 1.0
    st = tokens(snippet)
    return round(len(ct & st) / len(ct), 4)


def audit(answer_path: str, sources_path: str, threshold: float = 0.3) -> Report:
    report = Report()
    try:
        with open(answer_path, encoding="utf-8") as fh:
            answer = fh.read()
    except OSError as exc:
        report.errors.append(f"{answer_path}: {exc}")
        return report
    try:
        with open(sources_path, encoding="utf-8") as fh:
            sources = json.load(fh)
    except (OSError, ValueError) as exc:
        report.errors.append(f"{sources_path}: {exc}")
        return report
    if not isinstance(sources, dict):
        report.errors.append(f"{sources_path}: expected JSON object of id -> snippet")
        return report

    used: set[str] = set()
    sentences = split_sentences(answer)
    report.sentences = len(sentences)

    def add(rule_id: str, line: int, evidence: str) -> None:
        rule = RULE_BY_ID[rule_id]
        report.findings.append(Finding("answer", line, rule.id, rule.title,
                                       rule.severity, rule.why, evidence[:200]))

    for idx, sentence in enumerate(sentences, 1):
        markers = [m.upper() for m in CITE_RE.findall(sentence)]
        if not markers:
            if tokens(sentence) and NUM_RE.search(sentence):
                add("CG003", idx, sentence)
            continue
        report.citations += len(markers)
        claim_clean = CITE_RE.sub("", sentence)
        claim_numbers = set(NUM_RE.findall(claim_clean))
        for marker in markers:
            if marker not in sources:
                add("CG002", idx, f"{marker} in `{sentence}`")
                continue
            used.add(marker)
            snippet = str(sources[marker])
            score = support_score(claim_clean, snippet)
            key = f"S{idx}:{marker}"
            report.scores[key] = score
            if score < threshold:
                add("CG001", idx, f"{marker} score={score} claim=`{claim_clean}`")
            if claim_numbers:
                source_numbers = set(NUM_RE.findall(snippet))
                missing = sorted(claim_numbers - source_numbers)
                if missing:
                    add("CG004", idx, f"{marker} missing numbers {','.join(missing)} in `{claim_clean}`")

    for marker in sorted(set(sources) - used):
        add("CG005", 0, f"{marker} provided but never cited")

    if not report.findings:
        report.notes.append("all cited claims passed lexical grounding; this is not proof of factual truth")
    report.notes.append("lexical overlap is a cheap triage signal; semantic entailment requires a model review")
    if report.errors:
        report.notes.append(f"{len(report.errors)} input error(s); see errors")
    return report


def render_text(report: Report) -> str:
    lines = [
        "citeguard report",
        f"  sentences   : {report.sentences}",
        f"  citations   : {report.citations}",
        f"  findings    : {len(report.findings)}",
    ]
    for f in report.sorted():
        lines.append(f"  [{f.severity:<8}] {f.rule} {f.source}:{f.line} {f.title}")
        lines.append(f"             evidence: {f.evidence}")
    for n in report.notes:
        lines.append(f"  note: {n}")
    for e in report.errors:
        lines.append(f"  error: {e}")
    return "\n".join(lines)


def render_json(report: Report) -> str:
    return json.dumps(report.as_dict(), indent=2, ensure_ascii=False)


def passes(report: Report, fail_on: str | None) -> bool:
    if not fail_on or fail_on == "none":
        return True
    order = {s: i for i, s in enumerate(SEVERITIES)}
    limit = order.get(fail_on, len(SEVERITIES))
    return all(order[f.severity] > limit for f in report.findings)
