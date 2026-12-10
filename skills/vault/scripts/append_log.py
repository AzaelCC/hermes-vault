#!/usr/bin/env python3
"""Append one entry to the vault's log.md.

Usage:
    append_log.py --timezone ZONE VAULT WHO 'SUMMARY'
    printf '%s' 'SUMMARY' | append_log.py VAULT WHO

Appends exactly one line, ``[YYYY-MM-DD] WHO: SUMMARY``, to VAULT/log.md. The date uses the
provided IANA time zone, or UTC if omitted.

The script only appends: it never rewrites existing lines. It refuses an empty or multi-line
summary, a WHO that spans lines, and a VAULT without log.md (so a wrong path fails instead of
creating a stray log). Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime, timezone
from typing import NoReturn
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

LOG_NAME = "log.md"


def fail(message: str) -> NoReturn:
    print(f"append_log: {message}", file=sys.stderr)
    sys.exit(2)


def one_line(value: str, what: str) -> str:
    value = value.strip()
    if not value:
        fail(f"{what} is empty")
    if "\n" in value or "\r" in value:
        fail(f"{what} must be a single line; summarize the whole change in one line")
    return value


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Append one entry to the vault's log.md.")
    parser.add_argument("--timezone", default="UTC", help="IANA time zone for the entry date")
    parser.add_argument("vault", help="path to the vault folder")
    parser.add_argument("who", help="the person whose message caused the change")
    parser.add_argument("summary", nargs="?", help="one-line summary; read from stdin when omitted")
    args = parser.parse_args(argv)

    summary = args.summary
    if summary is None:
        if sys.stdin.isatty():
            fail("no summary given (pass it as an argument or on standard input)")
        summary = sys.stdin.read()
    who = one_line(args.who, "who")
    summary = one_line(summary, "summary")
    if re.match(r"\[\d{4}-\d{2}-\d{2}\]", summary):
        fail("give only the summary; the script adds the date and the name")
    try:
        clock = timezone.utc if args.timezone == "UTC" else ZoneInfo(args.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        fail(f"unknown time zone: {args.timezone}")

    log_path = os.path.join(args.vault, LOG_NAME)
    if not os.path.isfile(log_path):
        fail(f"{log_path} not found; check the vault path")

    line = f"[{datetime.now(clock).date().isoformat()}] {who}: {summary}"
    with open(log_path, "rb+") as fh:
        try:
            import fcntl

            fcntl.flock(fh, fcntl.LOCK_EX)  # serialize with any other appender
        except ImportError:
            pass
        fh.seek(0, os.SEEK_END)
        needs_newline = False
        if fh.tell() > 0:
            fh.seek(-1, os.SEEK_END)
            needs_newline = fh.read(1) != b"\n"
        fh.seek(0, os.SEEK_END)
        fh.write((("\n" if needs_newline else "") + line + "\n").encode("utf-8"))
    sys.stdout.buffer.write((line + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
