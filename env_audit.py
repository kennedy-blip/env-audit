"""Zero-dependency CLI tool to audit .env files against .env.example."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

PLACEHOLDER_PATTERNS = (
    re.compile(r"^your[_-].+", re.IGNORECASE),
    re.compile(r"^(changeme|replace[_-]?me|todo|example|placeholder|xxx+)$", re.IGNORECASE),
    re.compile(r"^<[^>]+>$"),
)


@dataclass
class AuditReport:
    """Structured result of comparing a .env file with a template."""

    missing_keys: list[str]
    extra_keys: list[str]
    empty_keys: list[str]
    duplicate_keys: list[str]
    placeholder_keys: list[str]

    @property
    def has_errors(self) -> bool:
        return bool(self.missing_keys or self.duplicate_keys)

    @property
    def has_warnings(self) -> bool:
        return bool(self.extra_keys or self.empty_keys or self.placeholder_keys)


def _strip_inline_comment(raw_value: str) -> str:
    """Strip unquoted inline comments while keeping quoted values intact."""
    value = raw_value.strip()
    if not value:
        return ""
    if value[0] in ("'", '"'):
        quote = value[0]
        escaped = False
        for idx in range(1, len(value)):
            ch = value[idx]
            if ch == "\\" and not escaped and quote == '"':
                escaped = True
                continue
            if ch == quote and not escaped:
                return value[1:idx]
            escaped = False
        return value[1:]
    if " #" in value:
        value = value.split(" #", 1)[0].rstrip()
    return value


def parse_env_file(path: Path) -> tuple[dict[str, str], list[str]]:
    """Parse key/value pairs and duplicate keys from a dotenv file."""
    entries: dict[str, str] = {}
    duplicates: list[str] = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue

        if key in entries and key not in duplicates:
            duplicates.append(key)
        entries[key] = _strip_inline_comment(raw_value)

    return entries, duplicates


def is_placeholder(value: str) -> bool:
    """Return True if a value looks like an unreplaced template placeholder."""
    stripped = value.strip()
    if not stripped:
        return False
    return any(pattern.match(stripped) for pattern in PLACEHOLDER_PATTERNS)


def audit_env(env_path: Path, example_path: Path | None = None) -> AuditReport:
    """Audit an env file and optionally compare its keys against an example file."""
    env_entries, duplicate_keys = parse_env_file(env_path)
    example_entries: dict[str, str] = {}
    if example_path is not None and example_path.exists():
        example_entries, _ = parse_env_file(example_path)

    missing_keys = sorted(k for k in example_entries if k not in env_entries)
    extra_keys = sorted(k for k in env_entries if example_entries and k not in example_entries)
    empty_keys = sorted(k for k, v in env_entries.items() if v == "")
    placeholder_keys = sorted(k for k, v in env_entries.items() if is_placeholder(v))

    return AuditReport(
        missing_keys=missing_keys,
        extra_keys=extra_keys,
        empty_keys=empty_keys,
        duplicate_keys=sorted(duplicate_keys),
        placeholder_keys=placeholder_keys,
    )


def format_report(report: AuditReport) -> str:
    """Render a human-readable summary of an AuditReport."""
    sections = [
        ("Missing keys", report.missing_keys),
        ("Duplicate keys", report.duplicate_keys),
        ("Extra keys", report.extra_keys),
        ("Empty values", report.empty_keys),
        ("Placeholder values", report.placeholder_keys),
    ]
    lines: list[str] = []
    for title, items in sections:
        if items:
            lines.append(f"{title} ({len(items)}): {', '.join(items)}")
    if not lines:
        return "OK: No issues found."
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="env-audit",
        description="Audit .env files against .env.example for missing, duplicate, or placeholder values.",
    )
    parser.add_argument("--env", default=".env", help="Path to the .env file (default: .env)")
    parser.add_argument(
        "--example",
        default=".env.example",
        help="Path to the template .env.example file (default: .env.example)",
    )
    parser.add_argument("--json", action="store_true", help="Output report as JSON")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on warnings (extra, empty, or placeholder values) as well as errors",
    )

    args = parser.parse_args(argv)
    env_path = Path(args.env)
    example_path = Path(args.example)

    if not env_path.exists():
        print(f"Error: env file not found: {env_path}", file=sys.stderr)
        return 2

    report = audit_env(env_path, example_path if example_path.exists() else None)

    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        print(format_report(report))

    if report.has_errors:
        return 1
    if args.strict and report.has_warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
