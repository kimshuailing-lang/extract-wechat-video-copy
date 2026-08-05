# extract-wechat-video-copy

一个用于提取微信视频号口播文案的 Codex Skill。

输入 `https://weixin.qq.com/sph/...` 分享链接后，它会解析视频信息、临时下载媒体、使用本地 `faster-whisper` 转写、校对明显的识别错误，并将结果保存为适合 Obsidian 使用的 Markdown 笔记。

## 功能

- 解析微信视频号 `weixin.qq.com/sph` 分享链接
- 使用本地 `faster-whisper small` 模型转写音频
- 校正明显的同音字、人名、断句和标点错误
- 保留原口播的顺序、语气、观点和行动号召
- 生成带 YAML frontmatter 的 Markdown 笔记
- 按来源链接和视频 ID 防止重复归档
- 完成后清理临时视频、音频和转写文件
- 支持自定义 Obsidian 输出目录和视频解析服务

## 工作流程

```text
视频号分享链接
  → 解析视频元数据
  → 临时下载视频
  → 本地语音转写
  → Agent 校对
  → 生成并验证 Markdown
  → 保存到 Obsidian
  → 清理临时文件
```

默认不会对整段视频执行 OCR。只有在少量低置信度片段无法通过上下文确定时，才允许检查对应时间点的画面。

## 环境要求

- Codex 或其他支持 Agent Skills 的客户端
- Python 3.12
- [`uv`](https://docs.astral.sh/uv/)
- Node.js 与 `npx`（用于安装 Skill）
- Windows、macOS 或 Linux

首次转写时需要下载 `faster-whisper` 的 `small` 模型，之后会使用本地缓存。默认使用 CPU `int8`，不要求独立显卡。

## 安装

为 Codex 全局安装：

```powershell
npx skills add kimshuailing-lang/extract-wechat-video-copy -g -a codex -y
```

也可以先查看仓库中可安装的 Skill：

```powershell
npx skills add kimshuailing-lang/extract-wechat-video-copy --list
```

## 使用

在 Codex 新任务中发送：

```text
请使用 extract-wechat-video-copy 提取这个视频号文案：
https://weixin.qq.com/sph/xxxxxx
```

也可以直接表达需求并附上链接，例如：

```text
提取这个视频号的完整口播文案，校对后保存到 Obsidian：
https://weixin.qq.com/sph/xxxxxx
```

## 输出目录

默认输出到：

```text
Path.home()/Documents/Obsidian Vault/视频号带货-历史书单/02_爆款文案库
```

推荐通过环境变量指定自己的目录。

当前 PowerShell 会话：

```powershell
$env:WECHAT_VIDEO_COPY_OUTPUT_DIR="D:\Obsidian Vault\视频号文案库"
```

永久写入 Windows 当前用户环境变量：

```powershell
[Environment]::SetEnvironmentVariable(
  "WECHAT_VIDEO_COPY_OUTPUT_DIR",
  "D:\Obsidian Vault\视频号文案库",
  "User"
)
```

重新打开 Codex 后生效。执行脚本时也可以通过 `--output-dir` 临时指定目录。

## 自定义解析服务

Skill 内置的公共解析服务仅用于启动和测试，不保证长期可用。生产使用建议配置受控或自托管的解析服务：

```powershell
$env:WECHAT_VIDEO_RESOLVER_URL="https://your-resolver.example.com/api/fetch_video_profile"
```

也可以在执行提取脚本时传入 `--resolver-url`。

## 输出内容

生成的 Markdown 包含：

- 视频 ID、账号、原始链接和发布时间
- 视频时长及转写方式
- 校对状态和事实核查状态
- 完整口播文案

本 Skill 只校对转写文本，不会把视频中的历史观点自动当作已验证事实。默认 `fact_check_status` 为 `未核查`。

## 隐私与安全

- 视频媒体只保存在任务专用临时目录中
- 转写在本机通过 `faster-whisper` 完成
- 不在 Markdown 或清单中保存 Cookie、Token、解析凭证或带签名的视频地址
- 验证成功后删除任务产生的临时媒体和转写文件
- `.gitignore` 排除了视频、音频、转写清单、缓存和本地环境文件

请注意：分享链接需要提交给配置的解析服务；使用公共解析服务前，应自行评估其隐私性和可用性。

## 已知限制

- 目前主要支持 `https://weixin.qq.com/sph/...` 格式的分享链接
- 公共解析服务不可用时，需要配置自己的解析服务
- 自动转写质量会受到口音、背景音乐、多人说话和录音质量影响
- 无法可靠确认的内容会标记为 `[待核]`，而不是猜测
- 视频下载和模型首次加载时间取决于网络、视频长度和电脑性能

## 项目结构

```text
extract-wechat-video-copy/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── assets/
│   └── note-template.md
├── references/
│   ├── error-policy.md
│   └── output-schema.md
└── scripts/
    ├── extract_video.py
    ├── render_note.py
    └── validate_note.py
```

核心执行规范请查看 [`SKILL.md`](../SKILL.md)。

## 更新

```powershell
npx skills update extract-wechat-video-copy -g -y
```

如果客户端没有检测到更新，可以重新执行安装命令。

## License

当前仓库尚未添加开源许可证。在许可证添加之前，默认保留全部权利。
