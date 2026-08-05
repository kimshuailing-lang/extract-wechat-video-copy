#!/usr/bin/env python3
"""Resolve a WeChat Channels share link and transcribe it locally."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


DEFAULT_RESOLVER_URL = "https://sph.litao.workers.dev/api/fetch_video_profile"
SHARE_URL_RE = re.compile(r"^https://weixin\.qq\.com/sph/([A-Za-z0-9]+)(?:[/?#].*)?$")
MAX_MEDIA_BYTES = 2 * 1024 * 1024 * 1024
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) extract-wechat-video-copy/1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("share_url", help="A https://weixin.qq.com/sph/... share URL")
    parser.add_argument("--output", type=Path, help="Manifest JSON path; defaults to the system temp directory")
    parser.add_argument("--resolver-url", default=os.getenv("WECHAT_VIDEO_RESOLVER_URL", DEFAULT_RESOLVER_URL))
    parser.add_argument("--model", default="small")
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--cpu-threads", type=int, default=max(1, min(12, os.cpu_count() or 4)))
    parser.add_argument("--network-timeout", type=float, default=60.0)
    parser.add_argument("--metadata-only", action="store_true", help="Resolve metadata without downloading or transcribing")
    return parser.parse_args()


def validate_share_url(value: str) -> tuple[str, str]:
    url = value.strip()
    match = SHARE_URL_RE.fullmatch(url)
    if not match:
        raise ValueError("Only https://weixin.qq.com/sph/<id> URLs are supported")
    return url, match.group(1)


def request_json(url: str, payload: dict, timeout: float) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Resolver request failed: {exc}") from exc


def select_video_url(feed: dict) -> str:
    candidates = (
        (feed.get("h264VideoInfo") or {}).get("videoUrl"),
        feed.get("videoUrl"),
        (feed.get("h265VideoInfo") or {}).get("videoUrl"),
    )
    for candidate in candidates:
        if isinstance(candidate, str) and candidate.startswith("https://"):
            return candidate
    raise RuntimeError("Resolver response did not contain a downloadable video URL")


def download_media(url: str, destination: Path, timeout: float) -> int:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response, destination.open("wb") as output:
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_MEDIA_BYTES:
                raise RuntimeError("Media exceeds the 2 GiB safety limit")
            total = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_MEDIA_BYTES:
                    raise RuntimeError("Media exceeds the 2 GiB safety limit")
                output.write(chunk)
            return total
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Media download failed: {exc}") from exc


def format_published_at(timestamp: object) -> str:
    try:
        value = int(timestamp)
    except (TypeError, ValueError):
        return ""
    return datetime.fromtimestamp(value, tz=timezone.utc).astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat()


def derive_title(description: str, video_id: str) -> str:
    title = re.split(r"#", description, maxsplit=1)[0].strip().rstrip("。！! ")
    return title or f"视频号-{video_id}"


def transcribe_media(path: Path, model_name: str, device: str, compute_type: str, cpu_threads: int) -> dict:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "faster-whisper is missing; run through "
            "`uv run --with faster-whisper==1.2.1 --with tzdata --python 3.12`"
        ) from exc

    model = WhisperModel(
        model_name,
        device=device,
        compute_type=compute_type,
        cpu_threads=cpu_threads,
        num_workers=1,
    )
    segments_iter, info = model.transcribe(
        str(path),
        language="zh",
        vad_filter=True,
        beam_size=5,
        condition_on_previous_text=True,
    )
    segments = []
    low_confidence = []
    for segment in segments_iter:
        text = segment.text.strip()
        if not text:
            continue
        item = {
            "start": round(float(segment.start), 2),
            "end": round(float(segment.end), 2),
            "text": text,
            "avg_logprob": round(float(segment.avg_logprob), 4),
            "no_speech_prob": round(float(segment.no_speech_prob), 4),
        }
        segments.append(item)
        if item["avg_logprob"] < -0.85 or item["no_speech_prob"] > 0.60:
            low_confidence.append(item)
    return {
        "language": info.language,
        "duration_seconds": round(float(info.duration), 3),
        "segments": segments,
        "low_confidence_segments": low_confidence,
        "raw_transcript": "\n".join(item["text"] for item in segments),
    }


def atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def main() -> int:
    args = parse_args()
    try:
        share_url, video_id = validate_share_url(args.share_url)
        resolved = request_json(args.resolver_url, {"url": share_url}, args.network_timeout)
        if resolved.get("errCode") not in (None, 0):
            raise RuntimeError(resolved.get("errMsg") or f"Resolver error {resolved.get('errCode')}")
        data = resolved.get("data") or {}
        feed = data.get("feedInfo") or {}
        author = data.get("authorInfo") or {}
        description = str(feed.get("description") or "").strip()
        now = datetime.now().astimezone()
        output_path = args.output or Path(tempfile.gettempdir()) / f"wechat-video-{video_id}.json"
        manifest = {
            "schema_version": 1,
            "video_id": video_id,
            "source_url": share_url,
            "account": str(author.get("nickname") or "").strip(),
            "title": derive_title(description, video_id),
            "description": description,
            "published_at": format_published_at(feed.get("createtime")),
            "collected_at": now.date().isoformat(),
            "collected_at_iso": now.isoformat(timespec="seconds"),
            "resolver_host": urllib.parse.urlparse(args.resolver_url).netloc,
            "transcription_method": None if args.metadata_only else "faster-whisper",
            "transcription_model": None if args.metadata_only else args.model,
            "metadata_only": bool(args.metadata_only),
        }
        if not args.metadata_only:
            video_url = select_video_url(feed)
            with tempfile.TemporaryDirectory(prefix=f"wechat-video-{video_id}-") as temp_dir:
                media_path = Path(temp_dir) / f"{video_id}.mp4"
                manifest["media_bytes"] = download_media(video_url, media_path, args.network_timeout)
                manifest.update(
                    transcribe_media(media_path, args.model, args.device, args.compute_type, args.cpu_threads)
                )
        atomic_write_json(output_path, manifest)
        print(
            json.dumps(
                {
                    "status": "metadata_only" if args.metadata_only else "transcribed",
                    "video_id": video_id,
                    "manifest": str(output_path.resolve()),
                    "segments": len(manifest.get("segments", [])),
                    "low_confidence_segments": len(manifest.get("low_confidence_segments", [])),
                },
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
