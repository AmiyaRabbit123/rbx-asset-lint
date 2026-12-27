"""Loads rbx-asset-lint.json and rejects anything it does not understand, so a typo never disables a check."""

from __future__ import annotations

import json
from pathlib import Path

from .rules import RULES, SEVERITIES, Settings

DEFAULT_NAME = "rbx-asset-lint.json"


class ConfigError(Exception):
    pass


def load(path: Path) -> Settings:
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError("%s: %s" % (path, error)) from error
    if not isinstance(content, dict):
        raise ConfigError("%s: expected a JSON object" % path)
    unknown = sorted(set(content) - {"max_triangles", "rules", "exclude"})
    if unknown:
        raise ConfigError("%s: unknown key %r" % (path, unknown[0]))

    settings = Settings()
    limit = content.get("max_triangles", settings.max_triangles)
    if type(limit) is not int or limit < 1:
        raise ConfigError("%s: max_triangles must be a positive whole number" % path)
    rules, exclude = content.get("rules", {}), content.get("exclude", [])
    if not isinstance(rules, dict):
        raise ConfigError("%s: rules must be an object such as {\"RBX102\": \"off\"}" % path)
    for rule, severity in rules.items():
        if rule not in RULES:
            raise ConfigError("%s: unknown rule %r" % (path, rule))
        if severity not in SEVERITIES:
            raise ConfigError("%s: %s cannot be %r, use one of: %s" % (path, rule, severity, ", ".join(SEVERITIES)))
    if not isinstance(exclude, list) or not all(isinstance(pattern, str) for pattern in exclude):
        raise ConfigError("%s: exclude must be a list of patterns" % path)
    return Settings(limit, rules, exclude)
