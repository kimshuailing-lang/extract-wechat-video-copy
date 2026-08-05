# Output schema

Use the bundled `assets/note-template.md` as the canonical output. Do not add fields ad hoc without updating the template, renderer, validator, and this reference together.

## Frontmatter fields

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer contract version. Start at `1`. |
| `video_id` | Short ID from the `weixin.qq.com/sph/` URL; primary idempotency key. |
| `platform` | Always `视频号`. |
| `account` | Publisher nickname returned by the resolver. |
| `source_url` | Original share URL; secondary idempotency key. |
| `published_at` | Publication date in Asia/Shanghai when available. |
| `duration_seconds` | Media duration reported by faster-whisper. |
| `collected_at` | Local collection date. |
| `transcription_method` | Normally `faster-whisper`. |
| `transcription_model` | Normally `small`. |
| `status` | Set to `已校对` only after Agent review. |
| `fact_check_status` | Default `未核查`; extraction is not historical fact-checking. |

## Editing contract

- Preserve the speaker's sequence, intent, colloquial tone, examples, and calls to action.
- Correct ASR homophones, entity names, punctuation, and broken sentence boundaries.
- Do not introduce facts absent from the audio. Do not turn historical storytelling into verified history.
- Mark genuinely unresolved phrases as `[待核]` rather than guessing.
- Put only the reviewed copy under `## 完整文案`. Keep operational logs and signed media URLs out of the vault.
