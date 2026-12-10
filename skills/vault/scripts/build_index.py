#!/usr/bin/env python3
"""Regenerate the vault's index.md from page frontmatter.

Usage:
    build_index.py VAULT           write VAULT/index.md if it changed
    build_index.py VAULT --check   exit 1 if index.md is out of date, write nothing
    build_index.py VAULT --stdout  print the index instead of writing it

Pages are the Markdown files under the page folders (projects/, topics/, sources/, entities/,
inbox/, and the legacy workflows/). Everything else is skipped: other folders such as views/,
records/ or artifacts/, files whose name starts with "_" (like _template.md), and anything under a
folder whose name starts with ".".

Each page becomes one line, ``- [[path|Title]]``, in the section for its frontmatter ``type``.
The title is the frontmatter ``title``, else the first "# " heading, else the file name. A page
with a single-line ``description`` in its frontmatter gets `` — description`` after the link; no
other summary is ever made up. Lines are sorted by path.

Output is deterministic: the ``updated`` date is the latest ``updated`` among the pages, not
today's date, so unchanged pages give a byte-identical index.md. Standard library only.

Meant to run outside the agent's turn (the vault commit plugin runs it before each commit). The
agent never runs it and never edits index.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

PAGE_DIRS = ("projects", "topics", "sources", "entities", "inbox", "workflows")

# (type, section heading). The first five sections always appear, as in the original index;
# the others appear only when they have pages.
SECTIONS = (
    ("project", "Projects"),
    ("topic", "Topics"),
    ("source", "Sources"),
    ("inbox", "Inbox"),
    ("entity", "Entities"),
)
OPTIONAL_SECTIONS = (
    ("workflow", "Workflows"),
    ("comparison", "Comparisons"),
    ("synthesis", "Syntheses"),
    (None, "Other"),  # missing or unknown type
)
KNOWN_TYPES = {t for t, _ in SECTIONS + OPTIONAL_SECTIONS if t}

FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---(?:\n|$)", re.DOTALL)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def read_page(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    return text.removeprefix("﻿").replace("\r\n", "\n")


def frontmatter(content: str) -> str | None:
    match = FRONTMATTER_RE.match(content)
    return match.group(1) if match else None


def simple_field(fm: str | None, key: str) -> str | None:
    """A top-level ``key: value`` on one line, with surrounding quotes removed."""
    if fm is None:
        return None
    for line in fm.splitlines():
        name, sep, value = line.partition(":")
        if sep and name.strip() == key and not line[:1].isspace():
            return value.strip().strip("'\"") or None
    return None


def title_of(path: Path, content: str, fm: str | None) -> str:
    title = simple_field(fm, "title")
    if title:
        return title
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return path.stem.replace("-", " ").replace("_", " ").title()


def description_of(fm: str | None) -> str | None:
    """A single-line YAML scalar ``description``; anything fancier is ignored."""
    if fm is None:
        return None
    values = re.findall(r"^description:[ \t]*(.*)$", fm, re.MULTILINE)
    if len(values) != 1:
        return None
    raw = values[0].strip()
    if not raw:
        return None
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except ValueError:
            return None
    elif raw.startswith("'"):
        if not re.fullmatch(r"'(?:[^']|'')*'", raw):
            return None
        value = raw[1:-1].replace("''", "'")
    else:
        # Block scalars, collections, tags and aliases are outside this format.
        if raw[0] in "|>[]{},&*!%@`" or re.search(r":(?:\s|$)", raw):
            return None
        value = re.split(r"\s+#", raw, maxsplit=1)[0].strip()
        if value.startswith(("#", "- ", "? ")) or value.lower() in {"null", "~", "true", "false"}:
            return None
    if not isinstance(value, str) or not value.strip() or any(c in value for c in "\r\n"):
        return None
    return " ".join(value.split())


def page_paths(vault: Path):
    for top in PAGE_DIRS:
        base = vault / top
        if not base.is_dir():
            continue
        for directory, dirnames, filenames in os.walk(base, followlinks=False):
            dirnames[:] = [d for d in dirnames if not d.startswith((".", "_"))]
            for name in filenames:
                if name.endswith(".md") and not name.startswith((".", "_")):
                    yield Path(directory) / name


def build_index(vault: Path) -> str:
    entries: dict[str, list[tuple[str, str]]] = {}
    latest = ""
    for path in page_paths(vault):
        content = read_page(path)
        fm = frontmatter(content)
        rel = path.relative_to(vault).as_posix()
        page_type = (simple_field(fm, "type") or "").lower()
        if page_type not in KNOWN_TYPES:
            page_type = None
        line = f"- [[{rel}|{title_of(path, content, fm)}]]"
        description = description_of(fm)
        if description:
            line += f" — {description}"
        entries.setdefault(page_type, []).append((rel, line))
        updated = simple_field(fm, "updated") or ""
        if DATE_RE.fullmatch(updated) and updated > latest:
            latest = updated

    lines = ["---", "title: Index"]
    if latest:
        lines.append(f"updated: {latest}")
    lines += [
        "generated: true",
        "---",
        "",
        "# Wiki Index",
        "",
        "> Generated automatically from vault files. Do not edit by hand.",
        "",
    ]
    for page_type, heading in SECTIONS + OPTIONAL_SECTIONS:
        section = sorted(entries.get(page_type, []))
        if not section and (page_type, heading) in OPTIONAL_SECTIONS:
            continue
        lines.append(f"## {heading}")
        lines.extend([line for _, line in section] or ["_No pages yet._"])
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Regenerate the vault's index.md.")
    parser.add_argument("vault", type=Path, help="path to the vault folder")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="exit 1 if index.md is out of date")
    mode.add_argument("--stdout", action="store_true", help="print the index, write nothing")
    args = parser.parse_args(argv)

    vault = args.vault
    if not vault.is_dir():
        print(f"build_index: {vault} is not a folder", file=sys.stderr)
        return 2
    content = build_index(vault)
    if args.stdout:
        sys.stdout.buffer.write(content.encode("utf-8"))
        return 0

    index_path = vault / "index.md"
    current = index_path.read_bytes() if index_path.exists() else None
    if current == content.encode("utf-8"):
        print("index.md unchanged")
        return 0
    if args.check:
        print("index.md is out of date")
        return 1
    tmp = index_path.with_name(".index.md.tmp")
    tmp.write_text(content, encoding="utf-8", newline="\n")
    os.replace(tmp, index_path)
    print("index.md updated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
