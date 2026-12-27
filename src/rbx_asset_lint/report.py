"""Output formats. Names come from the checked files, so they are escaped before they are printed."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple

from . import __version__
from .rules import RULES, Finding

Results = List[Tuple[Path, List[Finding]]]


def _plural(count: int, word: str) -> str:
    return "%d %s%s" % (count, word, "" if count == 1 else "s")


def _summary(results: Results) -> str:
    severities = [finding.severity for _, findings in results for finding in findings]
    return "%s checked: %s, %s" % (_plural(len(results), "file"), _plural(severities.count("error"), "error"),
                                   _plural(severities.count("warning"), "warning"))


def _printable(text: str) -> str:
    return "".join(c if c.isprintable() else c.encode("unicode_escape").decode() for c in text)


def text(results: Results) -> str:
    lines = [
        _printable("%s: %s %s [%s] %s" % (path, f.severity, f.rule, f.subject, f.message))
        for path, findings in results for f in findings
    ]
    return "\n".join(lines + [_summary(results)])


def as_json(results: Results) -> str:
    return json.dumps({
        "version": __version__,
        "files_checked": len(results),
        "findings": [
            {"file": path.as_posix(), "rule": f.rule, "severity": f.severity, "subject": f.subject,
             "message": f.message, "url": RULES[f.rule].url}
            for path, findings in results for f in findings
        ],
    }, indent=2)


def github(results: Results) -> str:
    """Workflow commands, shown by GitHub Actions as annotations."""
    def escape(value: str) -> str:
        return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    def escape_property(value: str) -> str:
        return escape(value).replace(":", "%3A").replace(",", "%2C")

    lines = [
        "::%s file=%s,title=%s::%s" % (
            f.severity, escape_property(path.as_posix()), escape_property("%s %s" % (f.rule, RULES[f.rule].name)),
            escape("%s: %s" % (f.subject, f.message)))
        for path, findings in results for f in findings
    ]
    return "\n".join(lines + [_summary(results)])


def sarif(results: Results) -> str:
    def uri(path: Path) -> str:
        try:
            return path.resolve().relative_to(Path.cwd()).as_posix()
        except ValueError:
            return path.resolve().as_uri()

    return json.dumps({
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "rbx-asset-lint",
                "version": __version__,
                "rules": [{"id": rule.id, "name": rule.name, "shortDescription": {"text": rule.summary},
                           "helpUri": rule.url} for rule in RULES.values()],
            }},
            "results": [
                {"ruleId": f.rule, "level": f.severity, "message": {"text": "%s: %s" % (f.subject, f.message)},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": uri(path)}}}]}
                for path, findings in results for f in findings
            ],
        }],
    }, indent=2)


FORMATS = {"text": text, "json": as_json, "github": github, "sarif": sarif}
