"""Command line."""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from fnmatch import fnmatch
from functools import partial
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from . import __version__, config
from .readers import EXTENSIONS, ReadError, read
from .report import FORMATS
from .rules import RULES, Finding, Settings, check, severity_of

_PARALLEL_FROM = 32  # below this many files, starting processes costs more than it saves


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rbx-asset-lint",
        description="Check meshes (.fbx, .glb) and textures against the limits documented by Roblox.")
    parser.add_argument("paths", nargs="*", type=Path, metavar="PATH", help="files, or folders to search")
    parser.add_argument("--config", type=Path,
                        help="configuration file (default: ./%s if present)" % config.DEFAULT_NAME)
    parser.add_argument("--format", choices=sorted(FORMATS), default="text", help="output format (default: text)")
    parser.add_argument("--strict", action="store_true", help="exit with 1 on warnings too")
    parser.add_argument("--jobs", type=int, help="number of processes (default: chosen from the number of files)")
    parser.add_argument("--list-rules", action="store_true", help="list the rules and exit")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser


def _files(paths: Sequence[Path], excluded: Callable[[Path], bool]) -> List[Path]:
    found: Dict[Path, Path] = {}
    for path in paths:
        candidates = sorted(path.rglob("*")) if path.is_dir() else [path]
        for file in candidates:
            if file.suffix.lower() in EXTENSIONS and file.is_file() and not excluded(file):
                found.setdefault(file.resolve(), file)
    return list(found.values())


def lint(path: Path, settings: Settings) -> List[Finding]:
    try:
        return check(read(path), settings)
    except ReadError as error:
        severity = severity_of(RULES["RBX001"], settings)
        return [] if severity == "off" else [Finding("RBX001", severity, path.name, str(error))]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _parser()
    options = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")  # a mesh name may not exist in the console's code page
    if options.list_rules:
        for rule in RULES.values():
            print("%s  %-7s  %-20s  %s" % (rule.id, rule.severity, rule.name, rule.summary))
        return 0
    if not options.paths:
        parser.error("give at least one file or folder")
    if options.jobs is not None and options.jobs < 1:
        parser.error("--jobs must be at least 1")
    for path in options.paths:
        if not path.exists():
            parser.error("no such file or folder: %s" % path)

    config_path = options.config or Path(config.DEFAULT_NAME)
    try:
        settings = config.load(config_path) if options.config or config_path.is_file() else Settings()
    except config.ConfigError as error:
        parser.error(str(error))
    base = config_path.resolve().parent

    def excluded(file: Path) -> bool:
        try:
            relative = file.resolve().relative_to(base).as_posix()
        except ValueError:
            return False
        return any(fnmatch(relative, pattern) for pattern in settings.exclude)

    files = _files(options.paths, excluded)
    jobs = options.jobs or (min(4, os.cpu_count() or 1) if len(files) >= _PARALLEL_FROM else 1)
    work = partial(lint, settings=settings)
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            results = list(zip(files, pool.map(work, files, chunksize=4)))
    else:
        results = [(file, work(file)) for file in files]

    print(FORMATS[options.format](results))
    failing = {"error", "warning"} if options.strict else {"error"}
    return int(any(finding.severity in failing for _, findings in results for finding in findings))
