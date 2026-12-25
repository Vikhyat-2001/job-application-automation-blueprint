"""Paths, config loading, and the check for fields nobody has filled in yet."""

from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

PLACEHOLDER = re.compile(r"\[FILL IN[^\]]*\]")
CONFIG_NAMES = ("profile", "answers", "filters")
TEMPLATE_NAMES = ("master-resume", "cover-letter", "voice-guide")


def root() -> Path:
    return Path(os.environ.get("JOBAGENT_ROOT") or Path(__file__).resolve().parents[1])


def data_dir() -> Path:
    path = root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def load(name: str) -> dict:
    path = root() / "config" / f"{name}.yaml"
    if not path.exists():
        raise SystemExit(f"config/{name}.yaml is missing. Copy config/{name}.example.yaml "
                         f"to config/{name}.yaml and fill it in.")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def is_placeholder(value) -> bool:
    return isinstance(value, str) and bool(PLACEHOLDER.search(value))


def placeholders(value, path: str = "") -> list[str]:
    """Dotted paths of every value that still says [FILL IN: ...]."""
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in placeholders(v, f"{path}.{k}".lstrip("."))]
    if isinstance(value, list):
        out = []
        for i, item in enumerate(value):
            label = item.get("key", i) if isinstance(item, dict) else i
            out += placeholders(item, f"{path}[{label}]")
        return out
    return [path] if is_placeholder(value) else []


def setup_problems() -> list[str]:
    """Everything still to do before the workflow can run, in plain words."""
    problems = []
    for name in CONFIG_NAMES:
        path = root() / "config" / f"{name}.yaml"
        if not path.exists():
            problems.append(f"config/{name}.yaml: missing (copy config/{name}.example.yaml)")
            continue
        problems += [f"config/{name}.yaml: fill in {p}" for p in placeholders(load(name))]
    for name in TEMPLATE_NAMES:
        path = root() / "templates" / f"{name}.md"
        if not path.exists():
            problems.append(f"templates/{name}.md: missing (copy templates/{name}.example.md)")
        elif PLACEHOLDER.search(path.read_text(encoding="utf-8")):
            problems.append(f"templates/{name}.md: still contains [FILL IN: ...]")
    if not (root() / "assets" / "resume.pdf").exists():
        problems.append("assets/resume.pdf: missing (the file the extension attaches)")
    return problems
