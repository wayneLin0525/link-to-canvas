# Link to Canvas

Link to Canvas 是一个给 AI Agent 用的开源工具。给它一条长视频、播客或博客链接，就能得到一份离线阅读画布。先读分点简介，再展开脑图。点击一个主题，就能回到视频或录音的对应时刻，也能定位到文章中的原段落。

每份素材单独保存为一个文件夹，内含 HTML 画布、可编辑的 XMind 脑图和 Markdown 全文。音视频保留原媒体，英文口播逐段附简体中文翻译。

## 快速开始

**首次使用**，把这句话发给能运行本地命令的 Agent：

> 请安装 https://github.com/wayneLin0525/link-to-canvas 的命令行工具和配套 Skill，运行环境检查，再用仓库里的 `examples/mint.html` 跑一次，把生成的画布路径发给我。

**安装后**，直接发素材即可，例如：

> 用 link-to-canvas 处理这期访谈：〈粘贴视频或播客链接〉

成品默认在主目录的 `LinkToCanvas/` 下。打开对应文件夹里的 HTML 即可阅读。复制到其他设备时，请一起复制媒体文件，以便在画布中回放。

<details>
<summary>手动安装与命令行用法</summary>

准备 Git 和 uv，在终端运行：

```sh
uv tool install --python 3.13 'git+https://github.com/wayneLin0525/link-to-canvas.git'
link-to-canvas doctor
```

按使用的客户端选择一条命令：

```sh
# Codex
link-to-canvas install-skill --dir ~/.agents/skills

# Claude Code
link-to-canvas install-skill --dir ~/.claude/skills
```

若终端找不到命令，运行 `uv tool update-shell` 并重新打开终端。也可以在 Python 3.11+ 虚拟环境中用 `python -m pip install 'git+https://github.com/wayneLin0525/link-to-canvas.git'` 安装。

直接调用命令行时，`run` 生成底稿并返回 `job` 路径。Agent 按编辑规则校对、翻译并补全简介和大纲后，再运行 `finish` 生成成品。[Skill 说明](skills/link-to-canvas/SKILL.md) · [编辑规则](skills/link-to-canvas/references/editorial.md)

```sh
link-to-canvas run './interview.mp3' --language en
link-to-canvas finish '<run 返回的 job 路径>'
```

</details>

## 哪些 Agent 和系统可以用？

| 使用环境 | 接入方式 |
| --- | --- |
| 能加载 Skill 的本地 Agent，如 Codex、Claude Code | 安装配套 Skill，允许执行命令和读写文件，即可用自然语言发起任务。 |
| 有终端和文件权限的其他 Agent | 让它读取 [SKILL.md](skills/link-to-canvas/SKILL.md)，按其中的编辑规则调用命令行工具。 |
| 只能聊天的助手 | 可以协助校对已有文本。下载、转写和生成文件需要有终端和文件权限的运行环境。 |

完整流程已在 Apple Silicon Mac、Python 3.13 和 Chromium 上验证。项目要求 Python 3.11+，Windows 和 Linux 目前待端到端验证。

## 可以处理哪些素材？

| 素材 | 可以提供什么 |
| --- | --- |
| 视频 | YouTube、B 站链接，或本地 MP4、MOV、WebM 等文件。B 站分 P 请保留链接中的 `?p=2` 等参数。 |
| 播客与录音 | 带公开音频地址的单集页、音频直链、RSS，或本地 MP3、M4A、WAV 等文件。RSS 有多集时，同时提供单集标题。 |
| 博客与文章 | 带正文的公开网页或本地 HTML 文件。画布按原文段落定位。[示例文章](https://raw.githubusercontent.com/wayneLin0525/link-to-canvas/main/examples/mint.html) |

## 使用注意

- **长音视频**默认用本机 CPU 转写，首次需要联网下载 Whisper 模型。处理中断后，用相同素材和参数重跑即可续接已完成的分段。校对、翻译和提炼由当前 Agent 完成。
- **在线素材**受平台登录、地区和下载权限影响。YouTube 下载建议安装 Node.js 22+ 或 Deno 2.3+。已有本地媒体时，可以直接提供文件路径。
- **分享成品**前请确认原素材的授权范围。项目代码、模板和自制样例使用 [MIT 许可证](LICENSE)。
