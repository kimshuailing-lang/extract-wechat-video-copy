#!/usr/bin/env python3
"""Validate the production contract of a rendered video-copy note."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


REQUIRED_FIELDS = (
    "schema_version",
    "video_id",
    "platform",
    "account",
    "source_url",
    "collected_at",
    "transcription_method",
    "transcription_model",
    "status",
    "fact_check_status",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", type=Path)
    args = parser.parse_args()
    errors: list[str] = []
    try:
        text = args.note.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(json.dumps({"valid": False, "path": str(args.note), "errors": [str(exc)]}, ensure_ascii=False))
        return 1

    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        errors.append("missing or malformed YAML frontmatter")
    frontmatter = text.split("\n---\n", 1)[0]
    for field in REQUIRED_FIELDS:
        if not re.search(rf"(?m)^{re.escape(field)}:\s*.+$", frontmatter):
            errors.append(f"missing frontmatter field: {field}")
    if not re.search(r'(?m)^source_url:\s*"?https://weixin\.qq\.com/sph/[A-Za-z0-9]+', frontmatter):
        errors.append("source_url is not a supported WeChat Channels share URL")
    if not re.search(r'(?m)^status:\s*"已校对"\s*$', frontmatter):
        errors.append("status must be 已校对")
    match = re.search(r"(?s)\n## 完整文案\n+(.+)$", text)
    if not match or len(match.group(1).strip()) < 80:
        errors.append("完整文案 is missing or shorter than 80 characters")
    if re.search(r"{{[a-zA-Z0-9_]+}}", text):
        errors.append("unresolved template placeholder")

    result = {"valid": not errors, "path": str(args.note.resolve()), "errors": errors}
    print(json.dumps(result, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
