#!/usr/bin/env python3
"""Render a reviewed transcript as an idempotent Obsidian Markdown note."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def get_default_output_dir() -> Path:
    configured = os.environ.get("WECHAT_VIDEO_COPY_OUTPUT_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    return (
        Path.home()
        / "Documents"
        / "Obsidian Vault"
        / "视频号带货-历史书单"
        / "02_爆款文案库"
    )


DEFAULT_OUTPUT_DIR = get_default_output_dir()
REQUIRED_MANIFEST_FIELDS = ("video_id", "source_url", "title", "collected_at")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--clean-text-file", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--title")
    parser.add_argument("--fact-check-status", default="未核查")
    parser.add_argument("--update-existing", action="store_true")
    return parser.parse_args()


def yaml_quote(value: object) -> str:
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def sanitize_filename(value: str) -> str:
    clean = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "", value).strip(" .")
    clean = re.sub(r"\s+", " ", clean)
    return (clean[:120].rstrip(" .") or "未命名视频号文案") + ".md"


def find_duplicate(output_dir: Path, video_id: str, source_url: str) -> Path | None:
    video_patterns = (f'video_id: "{video_id}"', f"video_id: {video_id}")
    source_patterns = (f'source_url: "{source_url}"', f"source_url: {source_url}")
    for path in output_dir.glob("*.md"):
        try:
            prefix = path.read_text(encoding="utf-8")[:12000]
        except (OSError, UnicodeError):
            continue
        if any(pattern in prefix for pattern in video_patterns + source_patterns):
            return path
    return None


def render_template(template: str, values: dict[str, str]) -> str:
    result = template
    for key, value in values.items():
        result = result.replace("{{" + key + "}}", value)
    leftovers = re.findall(r"{{[a-zA-Z0-9_]+}}", result)
    if leftovers:
        raise ValueError(f"Unresolved template fields: {', '.join(sorted(set(leftovers)))}")
    return result


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, prefix=".video-copy-", suffix=".tmp", delete=False
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(content)
        os.replace(temporary, path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main() -> int:
    args = parse_args()
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        missing = [field for field in REQUIRED_MANIFEST_FIELDS if not manifest.get(field)]
        if missing:
            raise ValueError(f"Manifest is missing required fields: {', '.join(missing)}")
        clean_text = args.clean_text_file.read_text(encoding="utf-8").strip()
        if len(clean_text) < 80:
            raise ValueError("Reviewed transcript is too short (minimum 80 characters)")
        if "\x00" in clean_text:
            raise ValueError("Reviewed transcript contains a null character")

        args.output_dir.mkdir(parents=True, exist_ok=True)
        duplicate = find_duplicate(args.output_dir, str(manifest["video_id"]), str(manifest["source_url"]))
        if duplicate and not args.update_existing:
            print(json.dumps({"status": "duplicate", "path": str(duplicate.resolve())}, ensure_ascii=False))
            return 0

        title = (args.title or str(manifest["title"])).strip()
        target = duplicate if duplicate else args.output_dir / sanitize_filename(title)
        if target.exists() and not duplicate:
            target = args.output_dir / sanitize_filename(f"{title}-{manifest['video_id']}")

        template_path = Path(__file__).resolve().parent.parent / "assets" / "note-template.md"
        template = template_path.read_text(encoding="utf-8")
        duration = manifest.get("duration_seconds")
        values = {
            "schema_version": str(manifest.get("schema_version", 1)),
            "video_id_yaml": yaml_quote(manifest["video_id"]),
            "account_yaml": yaml_quote(manifest.get("account", "")),
            "source_url_yaml": yaml_quote(manifest["source_url"]),
            "published_at_yaml": yaml_quote(manifest.get("published_at", "")),
            "duration_seconds": "null" if duration in (None, "") else str(round(float(duration), 3)),
            "collected_at_yaml": yaml_quote(manifest["collected_at"]),
            "transcription_method_yaml": yaml_quote(manifest.get("transcription_method") or "faster-whisper"),
            "transcription_model_yaml": yaml_quote(manifest.get("transcription_model") or "small"),
            "fact_check_status_yaml": yaml_quote(args.fact_check_status),
            "title": title.replace("\n", " ").strip(),
            "clean_text": clean_text,
        }
        content = render_template(template, values).rstrip() + "\n"
        atomic_write(target, content)
        print(json.dumps({"status": "written", "path": str(target.resolve())}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
