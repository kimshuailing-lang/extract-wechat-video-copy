# Error and fallback policy

## Time budgets

- Resolve metadata: 60 seconds.
- Download media: 60 seconds per network operation; stop at 2 GiB.
- Local transcription: allow up to 1.5 times the media duration on the default CPU path. Report progress at least once per minute.
- Visual fallback: at most 10 timestamp-targeted frames or 60 seconds total.

## Failure classes

| Failure | Action |
| --- | --- |
| Invalid share URL | Stop and request a `https://weixin.qq.com/sph/...` link. |
| Resolver unavailable | Retry once after obtaining a fresh signed response; then use the configured controlled resolver or report the dependency failure. |
| Signed media URL expired | Resolve once again and redownload; never persist the expired URL. |
| Download interrupted | Remove the task-specific partial media and retry once. |
| faster-whisper unavailable | Run with the pinned `uv` command from `SKILL.md`; do not install system-wide packages. |
| Low-confidence phrases | Use context and entity consistency first. Inspect only matching timestamps if still unresolved. Mark `[待核]` after the visual budget. |
| Duplicate source | Return the existing file path. Do not create another note. |
| User interruption | Stop task-specific child processes and remove only task-specific temporary files. Preserve completed manifests unless the user requests deletion. |

## Prohibited production fallbacks

- Full-video or fixed-interval OCR.
- Installing a root certificate or MITM proxy during a production item.
- Switching models or download tools without a measured test and explicit reason.
- Leaving background media-processing jobs running after cancellation.
