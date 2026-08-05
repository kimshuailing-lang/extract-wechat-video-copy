---
name: extract-wechat-video-copy
description: Extract spoken copy from WeChat Channels (视频号) share links, especially weixin.qq.com/sph URLs, using a controlled resolver, temporary local download, local faster-whisper transcription, Agent review, idempotent Markdown rendering, and Obsidian archiving. Use when the user sends a 视频号 link and asks to 提取文案、字幕、口播稿、转写、校对、保存到爆款文案库 or batch-process similar links.
---

# Extract WeChat Video Copy

Run the fixed production path: resolve, download temporarily, transcribe locally, review text, render atomically, validate, and clean up. Keep semantic review with the Agent; keep media handling and file writes in the bundled scripts.

## Production workflow

1. Read [references/error-policy.md](references/error-policy.md) before handling failures or considering a fallback. Read [references/output-schema.md](references/output-schema.md) when changing fields or note structure.
2. Derive the short video ID from the user-provided `https://weixin.qq.com/sph/...` URL. Reject unrelated or malformed URLs.
3. Run `scripts/extract_video.py` through the pinned local environment:

   ```powershell
   uv run --with faster-whisper==1.2.1 --with tzdata --python 3.12 python scripts/extract_video.py "<share-url>" --model small --device cpu --compute-type int8 --output "<temporary-manifest.json>"
   ```

4. Read the manifest. Review `raw_transcript` and `low_confidence_segments`. Correct obvious ASR errors in names, homophones, punctuation, and sentence boundaries while preserving the speaker's wording, order, claims, tone, and calls to action. Do not silently fact-check, embellish, shorten, or rewrite the copy.
5. Put only the reviewed copy in a temporary UTF-8 text file, then render the final note:

   ```powershell
   python scripts/render_note.py "<manifest.json>" --clean-text-file "<reviewed.txt>"
   ```

   Set `WECHAT_VIDEO_COPY_OUTPUT_DIR` to override the destination, or pass `--output-dir "<output-dir>"`. When neither is set, use `Path.home()/Documents/Obsidian Vault/视频号带货-历史书单/02_爆款文案库`.

6. Run `scripts/validate_note.py "<note.md>"`. Report success only when it returns `valid: true` and the final file exists.
7. Delete task-specific video, audio, manifest, and reviewed-text files from temporary storage after successful validation. Never delete files outside the exact task-specific temporary paths.

## Guardrails

- Use `faster-whisper small`, CPU `int8`, and cached models by default. Change the model only when the user requests it or a measured quality test justifies it.
- Never run full-video OCR in the default path. For unresolved low-confidence phrases, inspect only the corresponding timestamps. Limit any visual fallback to 10 frames and 60 seconds total; otherwise mark the phrase `[待核]`.
- Do not introduce experimental downloaders, proxy certificates, system-wide packages, or new transcription methods during a production item.
- Keep the downloaded media in a task-specific temporary directory. Do not copy media into the Obsidian vault.
- Never persist signed media URLs, cookies, tokens, or resolver credentials in the manifest or note.
- Treat `source_url` and `video_id` as idempotency keys. Do not create a duplicate note. Use `--update-existing` only when the user explicitly asks to replace an existing note.
- Prefer a controlled/self-hosted resolver through `--resolver-url` or `WECHAT_VIDEO_RESOLVER_URL` in production. The bundled public default is a bootstrap fallback, not an availability guarantee.
- Stop on a time budget or explicit user interruption. Do not keep background OCR or transcription processes running after cancellation.

## Completion contract

Complete only when the note has consistent frontmatter, `status: "已校对"`, a non-empty `## 完整文案`, the original source URL, and a successful validation result. Report duplicates, low-confidence `[待核]` markers, or resolver dependence explicitly.
